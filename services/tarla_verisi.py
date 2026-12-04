from pathlib import Path

import pandas as pd

# Dosya yolunu bu modüle göre kurarak uygulamanın farklı konumlardan açılmasını sağlarız.
CSV_DOSYASI = Path(__file__).resolve().parents[1] / "data" / "tarlalar.csv"
TARLA_ID = "Tarla ID"
TARLA_ADI = "Tarla adı"
URUN_TURU = "Ürün türü"
ALAN = "Alan (da)"
MEVCUT_NEM = "Toprak nemi (%)"
HEDEF_NEM = "Hedef nem (%)"
SICAKLIK = "Sıcaklık (°C)"
BEKLENEN_YAGIS = "Beklenen yağış (mm)"
SU_IHTIYACI = "Günlük su ihtiyacı (m³)"
GECEN_GUN = "Son sulamadan geçen gün"
BIRIM_MALIYET = "Birim sulama maliyeti (TL/m³)"
HASSASIYET = "Ürün hassasiyeti"
ENLEM = "Enlem"
BOYLAM = "Boylam"
OLUSTURULMA = "Oluşturulma tarihi"
GUNCELLENME = "Son güncellenme tarihi"
HAVA_VERISI = "Hava verisi kaynağı"
PLAN_TARIHI = "Plan tarihi"


def ornek_tarlalari_yukle():
    return pd.read_csv(CSV_DOSYASI, encoding="utf-8")


def gecerli_tahminler(tarlalar, tahminler, tarih):
    # Koordinatlar değiştiğinde eski konumun tahmini kullanılmaz.
    guncel = {}
    for tarla_id, enlem, boylam in tarlalar[[TARLA_ID, ENLEM, BOYLAM]].itertuples(index=False):
        tahmin = tahminler.get(tarla_id)
        if tahmin and tahmin.tarih == tarih and (tahmin.enlem, tahmin.boylam) == (enlem, boylam):
            guncel[tarla_id] = tahmin
    return guncel


def hava_tahminlerini_uygula(tarlalar, tahminler, tarih):
    tahminler = gecerli_tahminler(tarlalar, tahminler, tarih)
    if not tahminler:
        return tarlalar

    # Tahminleri yalnızca seçilen tarlalara ve tablonun kopyasına uygularız.
    sonuc = tarlalar.astype({SICAKLIK: float, BEKLENEN_YAGIS: float})
    for tarla_id, tahmin in tahminler.items():
        secilen_tarla = sonuc[TARLA_ID].eq(tarla_id)
        sonuc.loc[secilen_tarla, SICAKLIK] = tahmin.sicaklik
        sonuc.loc[secilen_tarla, BEKLENEN_YAGIS] = tahmin.yagis
        sonuc.loc[secilen_tarla, HAVA_VERISI] = f"Open-Meteo ({tahmin.tarih:%d.%m.%Y})"
    return sonuc
