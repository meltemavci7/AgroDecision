import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from models.optimizasyon import (
    AYRILAN_SU,
    BIRIM_MALIYET,
    GUNLUK_IHTIYAC,
    KARSILANMAYAN_IHTIYAC,
    MODEL_SURUMU,
    SULAMA_MALIYETI,
)
from services.tarla_verisi import (
    BEKLENEN_YAGIS, GECEN_GUN, HASSASIYET, HAVA_VERISI, HEDEF_NEM, MEVCUT_NEM,
    PLAN_TARIHI, SICAKLIK, TARLA_ADI, TARLA_ID,
)

VERITABANI_DOSYASI = Path(__file__).resolve().parents[1] / "data" / "karar_gecmisi.sqlite3"
PLAN_SUTUNLARI = [
    "Sıra",
    "Tarla adı",
    "Ürün türü",
    "TOPSIS puanı",
    GUNLUK_IHTIYAC,
    AYRILAN_SU,
    KARSILANMAYAN_IHTIYAC,
    BIRIM_MALIYET,
    SULAMA_MALIYETI,
    SICAKLIK,
    BEKLENEN_YAGIS,
]


def _parametre_sutunu_var(baglanti):
    return any(sutun[1] == "parametreler_json" for sutun in baglanti.execute("PRAGMA table_info(kararlar)"))


def karari_kaydet(kaynak, plan, su_rezervi, ihtiyac_degisim_yuzdesi=0, *, parametreler=None):
    tarih = datetime.now(ZoneInfo("Europe/Istanbul")).isoformat(timespec="seconds")
    # Planın bir kopyasını saklarız. Daha sonraki CSV değişiklikleri geçmişi etkilemez.
    ek_sutunlar = [alan for alan in (TARLA_ID, HAVA_VERISI, PLAN_TARIHI) if alan in plan]
    sutunlar = [*PLAN_SUTUNLARI, *ek_sutunlar]
    plan_json = json.dumps(plan[sutunlar].to_dict("records"), ensure_ascii=False, allow_nan=False)
    parametreler_json = None
    if parametreler is not None:
        girdi_sutunlari = [
            TARLA_ADI, MEVCUT_NEM, HEDEF_NEM, GECEN_GUN, HASSASIYET, BEKLENEN_YAGIS,
            GUNLUK_IHTIYAC, BIRIM_MALIYET, *ek_sutunlar,
        ]
        girdiler = plan[girdi_sutunlari]
        # Kayıt sırasında alternatiflerin kaynak sırasını da koruyoruz.
        if TARLA_ID in girdiler:
            girdiler = girdiler.sort_values(TARLA_ID)
        parametreler_json = json.dumps({
            **parametreler,
            "rezerv": float(su_rezervi),
            "plan_tarihi": plan[PLAN_TARIHI].iat[0] if PLAN_TARIHI in plan else None,
            "model_surumu": MODEL_SURUMU,
            "amac_degeri": plan.attrs.get("amac_degeri"),
            "cozum_durumu": plan.attrs.get("cozum_durumu"),
            "girdiler": girdiler.to_dict("records"),
        }, ensure_ascii=False, allow_nan=False)
    ozet = (
        tarih,
        kaynak,
        float(su_rezervi),
        float(ihtiyac_degisim_yuzdesi),
        float(plan[AYRILAN_SU].sum()),
        float(plan[KARSILANMAYAN_IHTIYAC].sum()),
        float(plan[SULAMA_MALIYETI].sum()),
        plan_json,
        parametreler_json,
    )

    with closing(sqlite3.connect(VERITABANI_DOSYASI)) as baglanti, baglanti:
        # Eski kayıtlarla birlikte şema değişikliğini tek işlemde güvenle tamamlarız.
        baglanti.execute("BEGIN IMMEDIATE")
        baglanti.execute("""
            CREATE TABLE IF NOT EXISTS kararlar (
                id INTEGER PRIMARY KEY,
                tarih TEXT NOT NULL,
                kaynak TEXT NOT NULL,
                su_rezervi REAL NOT NULL,
                ihtiyac_degisim_yuzdesi REAL NOT NULL,
                ayrilan_su REAL NOT NULL,
                karsilanamayan_ihtiyac REAL NOT NULL,
                maliyet REAL NOT NULL,
                plan_json TEXT NOT NULL,
                parametreler_json TEXT
            )
        """)
        if not _parametre_sutunu_var(baglanti):
            baglanti.execute("ALTER TABLE kararlar ADD COLUMN parametreler_json TEXT")
        imlec = baglanti.execute("""
            INSERT INTO kararlar (
                tarih, kaynak, su_rezervi, ihtiyac_degisim_yuzdesi,
                ayrilan_su, karsilanamayan_ihtiyac, maliyet, plan_json, parametreler_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, ozet)
        return imlec.lastrowid


def kararlari_listele():
    if not VERITABANI_DOSYASI.exists():
        return []

    with closing(sqlite3.connect(VERITABANI_DOSYASI)) as baglanti:
        baglanti.row_factory = sqlite3.Row
        tablo_var = baglanti.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'kararlar'"
        ).fetchone()
        if tablo_var is None:
            return []

        return baglanti.execute("""
            SELECT id, tarih, kaynak, su_rezervi, ihtiyac_degisim_yuzdesi,
                   ayrilan_su, karsilanamayan_ihtiyac, maliyet
            FROM kararlar
            ORDER BY id DESC
        """).fetchall()


def karar_planini_getir(karar_id):
    with closing(sqlite3.connect(VERITABANI_DOSYASI)) as baglanti:
        kayit = baglanti.execute(
            "SELECT plan_json FROM kararlar WHERE id = ?", (karar_id,)
        ).fetchone()
    return json.loads(kayit[0]) if kayit else []


def karar_parametrelerini_getir(karar_id):
    with closing(sqlite3.connect(VERITABANI_DOSYASI)) as baglanti:
        if not _parametre_sutunu_var(baglanti):
            return None
        kayit = baglanti.execute(
            "SELECT parametreler_json FROM kararlar WHERE id = ?", (karar_id,)
        ).fetchone()
    return json.loads(kayit[0]) if kayit and kayit[0] else None
