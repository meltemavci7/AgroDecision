import math
import sqlite3
import unicodedata
from contextlib import closing, contextmanager
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from services.tarla_verisi import (
    ALAN, BEKLENEN_YAGIS, BIRIM_MALIYET, BOYLAM, CSV_DOSYASI, ENLEM, GECEN_GUN,
    GUNCELLENME, HASSASIYET, HAVA_VERISI, HEDEF_NEM, MEVCUT_NEM, OLUSTURULMA,
    SICAKLIK, SU_IHTIYACI, TARLA_ADI, TARLA_ID, URUN_TURU, ornek_tarlalari_yukle,
)

TARLA_VERITABANI = CSV_DOSYASI.with_name("tarlalar.sqlite3")
TARLA_ALANLARI = {
    "ad": TARLA_ADI,
    "urun_turu": URUN_TURU,
    "alan": ALAN,
    "mevcut_nem": MEVCUT_NEM,
    "hedef_nem": HEDEF_NEM,
    "sicaklik": SICAKLIK,
    "beklenen_yagis": BEKLENEN_YAGIS,
    "gunluk_su_ihtiyaci": SU_IHTIYACI,
    "son_sulamadan_gecen_gun": GECEN_GUN,
    "birim_sulama_maliyeti": BIRIM_MALIYET,
    "urun_hassasiyeti": HASSASIYET,
    "enlem": ENLEM,
    "boylam": BOYLAM,
}
EKLEME_SUTUNLARI = [
    *TARLA_ALANLARI, "ad_anahtari", "hava_kaynagi", "olusturulma_tarihi", "guncellenme_tarihi"
]
EKLEME_SQL = (
    f"INSERT INTO tarlalar ({', '.join(EKLEME_SUTUNLARI)}) "
    f"VALUES ({', '.join('?' for _ in EKLEME_SUTUNLARI)})"
)
OKUMA_ALANLARI = {
    "id": TARLA_ID,
    **TARLA_ALANLARI,
    "olusturulma_tarihi": OLUSTURULMA,
    "guncellenme_tarihi": GUNCELLENME,
    "hava_kaynagi": HAVA_VERISI,
}


def arama_metni(metin):
    # Türkçedeki I/İ farkını koruyarak büyük-küçük harfleri eşitleriz.
    temiz = " ".join(unicodedata.normalize("NFKC", metin).split())
    return temiz.replace("I", "ı").replace("İ", "i").casefold()


def _sayisal_deger(bilgiler, alan):
    try:
        deger = float(bilgiler[alan])
    except (KeyError, OverflowError, TypeError, ValueError) as hata:
        raise ValueError(f"{alan} için geçerli bir sayı girin.") from hata
    if not math.isfinite(deger):
        raise ValueError(f"{alan} için sonlu bir sayı girin.")
    return deger


def tarla_bilgilerini_dogrula(bilgiler, *, koordinat_zorunlu=True):
    sonuc = {}
    for alan in (TARLA_ADI, URUN_TURU):
        metin = bilgiler.get(alan)
        if not isinstance(metin, str) or not metin.strip():
            raise ValueError(f"{alan.capitalize()} boş bırakılamaz.")
        sonuc[alan] = " ".join(metin.split())

    for alan in (ALAN, MEVCUT_NEM, HEDEF_NEM, SICAKLIK, BEKLENEN_YAGIS,
                 SU_IHTIYACI, GECEN_GUN, BIRIM_MALIYET):
        sonuc[alan] = _sayisal_deger(bilgiler, alan)

    if sonuc[ALAN] <= 0:
        raise ValueError("Tarla alanı sıfırdan büyük olmalıdır.")
    for alan in (MEVCUT_NEM, HEDEF_NEM):
        if not 0 <= sonuc[alan] <= 100:
            raise ValueError(f"{alan} 0 ile 100 arasında olmalıdır.")
    for alan in (BEKLENEN_YAGIS, SU_IHTIYACI, GECEN_GUN, BIRIM_MALIYET):
        if sonuc[alan] < 0:
            raise ValueError(f"{alan} negatif olamaz.")
    gun = sonuc[GECEN_GUN]
    if not gun.is_integer() or gun >= 2**63:
        raise ValueError("Son sulamadan geçen gün geçerli bir tam sayı olmalıdır.")
    sonuc[GECEN_GUN] = int(gun)

    hassasiyet = bilgiler.get(HASSASIYET)
    if hassasiyet not in ("Düşük", "Orta", "Yüksek"):
        raise ValueError("Ürün hassasiyeti Düşük, Orta veya Yüksek olmalıdır.")
    sonuc[HASSASIYET] = hassasiyet

    enlem, boylam = bilgiler.get(ENLEM), bilgiler.get(BOYLAM)
    if not koordinat_zorunlu and enlem is None and boylam is None:
        sonuc[ENLEM], sonuc[BOYLAM] = None, None
    else:
        sonuc[ENLEM] = _sayisal_deger(bilgiler, ENLEM)
        sonuc[BOYLAM] = _sayisal_deger(bilgiler, BOYLAM)
        if not -90 <= sonuc[ENLEM] <= 90 or not -180 <= sonuc[BOYLAM] <= 180:
            raise ValueError("Enlem -90 ile 90, boylam -180 ile 180 arasında olmalıdır.")
    return sonuc


def _kayit_zamani():
    return datetime.now(ZoneInfo("Europe/Istanbul")).isoformat(timespec="microseconds")


def _ekleme_degerleri(bilgiler, kaynak, tarih):
    return (
        *(bilgiler[alan] for alan in TARLA_ALANLARI.values()),
        arama_metni(bilgiler[TARLA_ADI]), kaynak, tarih, tarih,
    )


def _veritabanini_hazirla(baglanti):
    surum = baglanti.execute("PRAGMA user_version").fetchone()[0]
    if surum == 1:
        return
    if surum != 0:
        raise RuntimeError("Tarla veri tabanının sürümü uygulamayla uyumlu değil.")

    # İlk aktarım tek işlemdir. Eşzamanlı açılışlar sürümü yazma kilidiyle yeniden kontrol eder.
    with baglanti:
        baglanti.execute("BEGIN IMMEDIATE")
        surum = baglanti.execute("PRAGMA user_version").fetchone()[0]
        if surum == 1:
            return
        if surum != 0:
            raise RuntimeError("Tarla veri tabanının sürümü uygulamayla uyumlu değil.")
        baglanti.execute("""
            CREATE TABLE tarlalar (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ad TEXT NOT NULL,
                urun_turu TEXT NOT NULL,
                alan REAL NOT NULL CHECK (alan > 0),
                mevcut_nem REAL NOT NULL CHECK (mevcut_nem BETWEEN 0 AND 100),
                hedef_nem REAL NOT NULL CHECK (hedef_nem BETWEEN 0 AND 100),
                sicaklik REAL NOT NULL,
                beklenen_yagis REAL NOT NULL CHECK (beklenen_yagis >= 0),
                gunluk_su_ihtiyaci REAL NOT NULL CHECK (gunluk_su_ihtiyaci >= 0),
                son_sulamadan_gecen_gun INTEGER NOT NULL CHECK (son_sulamadan_gecen_gun >= 0),
                birim_sulama_maliyeti REAL NOT NULL CHECK (birim_sulama_maliyeti >= 0),
                urun_hassasiyeti TEXT NOT NULL CHECK (urun_hassasiyeti IN ('Düşük', 'Orta', 'Yüksek')),
                enlem REAL CHECK (enlem BETWEEN -90 AND 90),
                boylam REAL CHECK (boylam BETWEEN -180 AND 180),
                ad_anahtari TEXT NOT NULL UNIQUE,
                hava_kaynagi TEXT NOT NULL,
                olusturulma_tarihi TEXT NOT NULL,
                guncellenme_tarihi TEXT NOT NULL,
                CHECK ((enlem IS NULL) = (boylam IS NULL))
            )
        """)
        ilk_tarlalar = ornek_tarlalari_yukle()
        if ilk_tarlalar.empty:
            raise ValueError("Başlangıç CSV dosyasında tarla kaydı bulunamadı.")
        tarih = _kayit_zamani()
        for satir in ilk_tarlalar.to_dict("records"):
            bilgiler = tarla_bilgilerini_dogrula(satir, koordinat_zorunlu=False)
            baglanti.execute(EKLEME_SQL, _ekleme_degerleri(bilgiler, "Sentetik CSV örneği", tarih))
        baglanti.execute("PRAGMA user_version = 1")


@contextmanager
def _baglan():
    with closing(sqlite3.connect(TARLA_VERITABANI)) as baglanti:
        _veritabanini_hazirla(baglanti)
        yield baglanti


def tarlalari_yukle():
    with _baglan() as baglanti:
        tablo = pd.read_sql_query(
            f"SELECT {', '.join(OKUMA_ALANLARI)} FROM tarlalar ORDER BY id", baglanti
        )
    return tablo.rename(columns=OKUMA_ALANLARI)


def tarla_ekle(bilgiler):
    bilgiler = tarla_bilgilerini_dogrula(bilgiler)
    try:
        with _baglan() as baglanti, baglanti:
            imlec = baglanti.execute(
                EKLEME_SQL, _ekleme_degerleri(bilgiler, "Kullanıcı girişi", _kayit_zamani())
            )
            return imlec.lastrowid
    except sqlite3.IntegrityError as hata:
        if hata.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
            raise ValueError("Bu tarla adı zaten kullanılıyor.") from hata
        raise


def tarla_guncelle(tarla_id, bilgiler, onceki_guncellenme):
    try:
        with _baglan() as baglanti, baglanti:
            baglanti.execute("BEGIN IMMEDIATE")
            mevcut = baglanti.execute(
                "SELECT enlem, guncellenme_tarihi FROM tarlalar WHERE id = ?", (tarla_id,)
            ).fetchone()
            if mevcut is None or mevcut[1] != onceki_guncellenme:
                raise ValueError("Tarla kaydı değişti. Güncel kaydı açıp tekrar deneyin.")
            bilgiler = tarla_bilgilerini_dogrula(bilgiler, koordinat_zorunlu=mevcut[0] is not None)
            # Hava değerleri değiştiyse kaynağı kullanıcı girişi olarak işaretleriz.
            baglanti.execute(
                f"""UPDATE tarlalar SET
                    {', '.join(f'{alan} = ?' for alan in TARLA_ALANLARI)},
                    ad_anahtari = ?, guncellenme_tarihi = ?,
                    hava_kaynagi = CASE
                        WHEN sicaklik != ? OR beklenen_yagis != ? THEN 'Kullanıcı girişi'
                        ELSE hava_kaynagi END
                    WHERE id = ?""",
                (
                    *(bilgiler[alan] for alan in TARLA_ALANLARI.values()),
                    arama_metni(bilgiler[TARLA_ADI]), _kayit_zamani(),
                    bilgiler[SICAKLIK], bilgiler[BEKLENEN_YAGIS], tarla_id,
                ),
            )
    except sqlite3.IntegrityError as hata:
        if hata.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
            raise ValueError("Bu tarla adı zaten kullanılıyor.") from hata
        raise


def tarla_sil(tarla_id, onceki_guncellenme):
    with _baglan() as baglanti, baglanti:
        imlec = baglanti.execute(
            "DELETE FROM tarlalar WHERE id = ? AND guncellenme_tarihi = ?",
            (tarla_id, onceki_guncellenme),
        )
        if imlec.rowcount == 0:
            raise ValueError("Tarla kaydı değişti veya silindi. Listeyi yeniden kontrol edin.")
