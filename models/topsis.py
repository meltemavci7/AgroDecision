from dataclasses import dataclass

import numpy as np
import pandas as pd

NEM_ACIGI = "Nem açığı (yüzde puan)"
HASSASIYET_PUANI = "Ürün hassasiyeti puanı"
HASSASIYET_PUANLARI = {"Düşük": 1, "Orta": 2, "Yüksek": 3}

# Her ölçüt için ağırlık ve yüksek değerin önceliği artırıp artırmadığı.
OLCUTLER = {
    NEM_ACIGI: (0.45, True),
    "Son sulamadan geçen gün": (0.25, True),
    HASSASIYET_PUANI: (0.20, True),
    "Beklenen yağış (mm)": (0.10, False),
}


@dataclass
class TopsisSonucu:
    siralama: pd.DataFrame
    ham: pd.DataFrame
    normalize: pd.DataFrame
    agirlikli: pd.DataFrame
    idealler: pd.DataFrame
    uzakliklar: pd.DataFrame
    agirliklar: dict


def agirliklari_normalize_et(agirliklar=None):
    if agirliklar is None:
        return {ad: deger for ad, (deger, _) in OLCUTLER.items()}
    if set(agirliklar) != set(OLCUTLER):
        raise ValueError("Her ölçüt için bir ağırlık girin.")
    try:
        degerler = np.array([agirliklar[ad] for ad in OLCUTLER], dtype=float)
    except (TypeError, ValueError, OverflowError) as hata:
        raise ValueError("Ağırlıklar sayı olmalıdır.") from hata
    if not np.isfinite(degerler).all() or (degerler < 0).any() or not (degerler > 0).any():
        raise ValueError("Ağırlıklar sonlu ve negatif olmayan sayılar olmalı. En az biri pozitif olmalı.")
    # Büyük ancak sonlu ağırlıkların toplamı taşmasın diye önce ölçekleriz.
    toplam = degerler.sum() if degerler.max() <= np.finfo(float).max / len(degerler) else np.inf
    if not np.isfinite(toplam):
        degerler = degerler / degerler.max()
        toplam = degerler.sum()
    if toplam != 1:
        degerler /= toplam
    return dict(zip(OLCUTLER, degerler.tolist()))


def sulama_onceligini_hesapla(tarlalar, agirliklar=None):
    return topsis_detaylarini_hesapla(tarlalar, agirliklar).siralama


def topsis_detaylarini_hesapla(tarlalar, agirliklar=None):
    if tarlalar.empty:
        raise ValueError("Öncelik analizi için en az bir tarla kaydı gerekir.")

    # Analiz sütunlarını eklerken kaynak tablonun içeriğini koruruz.
    sonuc = tarlalar.copy()
    sonuc[NEM_ACIGI] = (sonuc["Hedef nem (%)"] - sonuc["Toprak nemi (%)"]).clip(lower=0)
    sonuc[HASSASIYET_PUANI] = sonuc["Ürün hassasiyeti"].map(HASSASIYET_PUANLARI)
    karar_matrisi = sonuc[list(OLCUTLER)].to_numpy(dtype=float)
    if not np.isfinite(karar_matrisi).all():
        raise ValueError("Ölçütlerde eksik değer veya tanımsız ürün hassasiyeti var.")

    # Her sütunu kendi vektör normuna böleriz. Tamamı sıfır olan sütun sıfır kalır.
    normlar = np.linalg.norm(karar_matrisi, axis=0)
    normalize = karar_matrisi / np.where(normlar == 0, 1, normlar)
    etkin_agirliklar = agirliklari_normalize_et(agirliklar)
    yuksek_deger_oncelikli = [yuksek for _, yuksek in OLCUTLER.values()]
    agirlikli = normalize * np.array(list(etkin_agirliklar.values()))

    # Yağışta düşük değer, diğer ölçütlerde yüksek değer önceliği artırır.
    en_yuksek = agirlikli.max(axis=0)
    en_dusuk = agirlikli.min(axis=0)
    ideal = np.where(yuksek_deger_oncelikli, en_yuksek, en_dusuk)
    karsit_ideal = np.where(yuksek_deger_oncelikli, en_dusuk, en_yuksek)
    ideale_uzaklik = np.linalg.norm(agirlikli - ideal, axis=1)
    karsit_ideale_uzaklik = np.linalg.norm(agirlikli - karsit_ideal, axis=1)
    toplam_uzaklik = ideale_uzaklik + karsit_ideale_uzaklik

    # İki referans çakışırsa tarlalar eşittir ve orta puanı alır.
    puanlar = np.divide(
        karsit_ideale_uzaklik,
        toplam_uzaklik,
        out=np.full(len(sonuc), 0.5),
        where=toplam_uzaklik > 0,
    )
    sonuc["TOPSIS puanı"] = puanlar
    sira = sonuc["TOPSIS puanı"].rank(ascending=False, method="min").astype(int)
    sonuc.insert(0, "Sıra", sira)
    tarlalar_indeksi = pd.Index(sonuc["Tarla adı"], name="Tarla adı")
    return TopsisSonucu(
        siralama=sonuc.sort_values("Sıra", kind="stable").reset_index(drop=True),
        ham=pd.DataFrame(karar_matrisi, index=tarlalar_indeksi, columns=list(OLCUTLER)),
        normalize=pd.DataFrame(normalize, index=tarlalar_indeksi, columns=list(OLCUTLER)),
        agirlikli=pd.DataFrame(agirlikli, index=tarlalar_indeksi, columns=list(OLCUTLER)),
        idealler=pd.DataFrame([ideal, karsit_ideal], index=["Pozitif ideal", "Negatif ideal"],
                             columns=list(OLCUTLER)),
        uzakliklar=pd.DataFrame({
            "Pozitif ideale uzaklık": ideale_uzaklik,
            "Negatif ideale uzaklık": karsit_ideale_uzaklik,
            "TOPSIS puanı": puanlar,
        }, index=tarlalar_indeksi),
        agirliklar=etkin_agirliklar,
    )
