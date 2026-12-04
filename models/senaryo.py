import math
from dataclasses import dataclass, replace

from models.optimizasyon import BIRIM_MALIYET, GUNLUK_IHTIYAC, su_dagitimini_hesapla
from services.tarla_verisi import BEKLENEN_YAGIS

NORMAL = "Normal koşullar"
BUTCE_KISINTISI = "Bütçe kısıntısı"
OZEL_SENARYO = "Özel senaryo"
HAZIR_SENARYOLAR = (
    NORMAL, "Kuraklık", "Yağışlı dönem", "Ekonomik kriz", "Su kaynağı artışı", BUTCE_KISINTISI,
)


@dataclass(frozen=True)
class SenaryoAyarlari:
    ad: str
    rezerv: float
    butce: float | None
    agirliklar: dict | None = None
    ihtiyac_yuzdesi: float = 0.0
    maliyet_yuzdesi: float = 0.0
    yagis_degisim_mm: float = 0.0


def hazir_senaryo_olustur(ad, temel):
    # Hazır değişiklikler her seçimde doğrudan temel plana uygulanır.
    if ad not in HAZIR_SENARYOLAR:
        raise ValueError("Geçerli bir hazır senaryo seçin.")
    if ad == BUTCE_KISINTISI and temel.butce is None:
        raise ValueError("Bütçe kısıntısını incelemek için Karar Kriterleri’nde temel bütçeyi etkinleştirin.")
    degisiklikler = {
        "Kuraklık": {"rezerv": temel.rezerv * 0.7, "ihtiyac_yuzdesi": 20.0},
        "Yağışlı dönem": {"ihtiyac_yuzdesi": -20.0},
        "Ekonomik kriz": {"maliyet_yuzdesi": 40.0},
        "Su kaynağı artışı": {"rezerv": temel.rezerv * 1.3},
        BUTCE_KISINTISI: {"butce": temel.butce * 0.7 if temel.butce is not None else None},
    }
    return replace(temel, ad=ad, **degisiklikler.get(ad, {}))


def senaryo_planini_hesapla(tarlalar, ayarlar):
    for etiket, deger in (("Su ihtiyacı", ayarlar.ihtiyac_yuzdesi), ("Birim maliyet", ayarlar.maliyet_yuzdesi)):
        if not math.isfinite(deger) or deger < -100:
            raise ValueError(f"{etiket} değişimi sonlu ve en az %-100 olmalıdır.")
    if not math.isfinite(ayarlar.yagis_degisim_mm):
        raise ValueError("Yağış değişimi sonlu bir sayı olmalıdır.")

    # Yüzde değişimleri temel satırlara uygularız. Yağış, fiziksel alt sınır olan sıfırda durur.
    girdiler = tarlalar.copy()
    girdiler[GUNLUK_IHTIYAC] = girdiler[GUNLUK_IHTIYAC].astype(float) * (1 + ayarlar.ihtiyac_yuzdesi / 100)
    girdiler[BIRIM_MALIYET] = girdiler[BIRIM_MALIYET].astype(float) * (1 + ayarlar.maliyet_yuzdesi / 100)
    girdiler[BEKLENEN_YAGIS] = (girdiler[BEKLENEN_YAGIS].astype(float) + ayarlar.yagis_degisim_mm).clip(lower=0)
    return su_dagitimini_hesapla(girdiler, ayarlar.rezerv, agirliklar=ayarlar.agirliklar, butce=ayarlar.butce)


def senaryo_planlarini_hesapla(
    tarlalar, temel_rezerv, senaryo_rezervi, ihtiyac_degisim_yuzdesi, *, agirliklar=None, butce=None
):
    temel = SenaryoAyarlari(NORMAL, temel_rezerv, butce, agirliklar)
    senaryo = replace(temel, ad=OZEL_SENARYO, rezerv=senaryo_rezervi, ihtiyac_yuzdesi=ihtiyac_degisim_yuzdesi)
    temel_plan = senaryo_planini_hesapla(tarlalar, temel)
    senaryo_plani = senaryo_planini_hesapla(tarlalar, senaryo)
    return temel_plan, senaryo_plani
