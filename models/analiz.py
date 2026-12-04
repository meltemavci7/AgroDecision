from dataclasses import replace
from math import isfinite

import numpy as np
import pandas as pd

from models.optimizasyon import (
    AYRILAN_SU, GUNLUK_IHTIYAC, KARSILAMA_ORANI, KARSILANMAYAN_IHTIYAC, SULAMA_MALIYETI,
)
from models.senaryo import senaryo_planini_hesapla
from models.topsis import OLCUTLER, agirliklari_normalize_et, sulama_onceligini_hesapla
from services.tarla_verisi import TARLA_ADI

REZERV = "Su rezervi (m³)"
KALAN_REZERV = "Kalan rezerv (m³)"
BUTCE = "Etkin bütçe (TL)"
EKSIK_TARLA = "Tam ihtiyacı karşılanamayan tarla sayısı"
AMAC = "Amaç fonksiyonu değeri"
COZUM = "Çözüm durumu"
BIRINCI = "Birinci öncelikli tarla"
PUAN = "TOPSIS puanı"
ADIM = "İncelenen değer"
ESITLIK_TOLERANSI = 1e-8


def birinciler(plan):
    return tuple(plan.loc[plan["Sıra"].eq(1), TARLA_ADI])


def plan_ozeti(plan, ayarlar):
    ihtiyac = float(plan[GUNLUK_IHTIYAC].sum())
    ayrilan = float(plan[AYRILAN_SU].sum())
    return {
        REZERV: ayarlar.rezerv,
        GUNLUK_IHTIYAC: ihtiyac,
        AYRILAN_SU: ayrilan,
        KARSILANMAYAN_IHTIYAC: float(plan[KARSILANMAYAN_IHTIYAC].sum()),
        KALAN_REZERV: max(0.0, ayarlar.rezerv - ayrilan),
        KARSILAMA_ORANI: 100 * ayrilan / ihtiyac if ihtiyac else None,
        EKSIK_TARLA: int(plan[KARSILANMAYAN_IHTIYAC].gt(ESITLIK_TOLERANSI).sum()),
        BUTCE: ayarlar.butce,
        AMAC: plan.attrs["amac_degeri"],
        COZUM: plan.attrs["cozum_durumu"],
        BIRINCI: ", ".join(birinciler(plan)),
        SULAMA_MALIYETI: float(plan[SULAMA_MALIYETI].sum()),
    }


def gosterge_farki(temel, senaryo):
    if not isinstance(temel, (int, float)) or not isinstance(senaryo, (int, float)):
        return None, None
    fark = senaryo - temel
    if abs(fark) < ESITLIK_TOLERANSI:
        fark = 0.0
    return fark, (100 * fark / temel if temel != 0 else None)


def ornekleme_degerleri(en_az, en_cok, adim_sayisi):
    if not (isfinite(en_az) and isfinite(en_cok) and en_az < en_cok):
        raise ValueError("Alt sınır, üst sınırdan küçük olmalı ve iki sınır da sonlu olmalıdır.")
    if not isinstance(adim_sayisi, int) or not 2 <= adim_sayisi <= 31:
        raise ValueError("Örnekleme için 2 ile 31 arasında adım seçin.")
    return np.linspace(en_az, en_cok, adim_sayisi).tolist()


def agirliklari_dagit(agirliklar, olcut, yeni_agirlik):
    if olcut not in OLCUTLER or not 0 <= yeni_agirlik <= 1:
        raise ValueError("Bir ölçüt ve %0 ile %100 arasında bir ağırlık seçin.")
    temel = agirliklari_normalize_et(agirliklar)
    diger_toplam = sum(deger for ad, deger in temel.items() if ad != olcut)
    # Diğer ölçütlerin tamamı sıfırsa kalan payı eşit dağıtırız.
    sonuc = {}
    for ad in temel:
        if ad == olcut:
            sonuc[ad] = yeni_agirlik
        elif diger_toplam > 0:
            sonuc[ad] = (1 - yeni_agirlik) * (temel[ad] / diger_toplam)
        else:
            sonuc[ad] = (1 - yeni_agirlik) / (len(temel) - 1)
    return sonuc


def agirlik_duyarliligi(tarlalar, temel, olcut, degerler):
    satirlar = []
    liderler = []
    for yuzde in degerler:
        agirliklar = agirliklari_dagit(temel.agirliklar, olcut, yuzde / 100)
        plan = sulama_onceligini_hesapla(tarlalar, agirliklar)
        birinci = birinciler(plan)
        liderler.append({ADIM: yuzde, BIRINCI: ", ".join(birinci), "Liderler": birinci})
        for satir in plan[[TARLA_ADI, PUAN, "Sıra"]].to_dict("records"):
            satirlar.append({ADIM: yuzde, **satir, BIRINCI: ", ".join(birinci),
                             **{f"Ağırlık · {ad} (%)": 100 * deger for ad, deger in agirliklar.items()}})
    return pd.DataFrame(satirlar), liderler


def kaynak_duyarliligi(tarlalar, temel, alan, degerler):
    if alan not in ("rezerv", "butce", "maliyet_yuzdesi"):
        raise ValueError("Bu değişken için kaynak duyarlılığı hesaplanamaz.")
    satirlar = []
    for deger in degerler:
        ayarlar = replace(temel, **{alan: deger})
        plan = senaryo_planini_hesapla(tarlalar, ayarlar)
        satirlar.append({ADIM: deger, **plan_ozeti(plan, ayarlar)})
    return pd.DataFrame(satirlar)
