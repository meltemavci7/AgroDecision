import math
import sqlite3
import unittest
from contextlib import closing

import numpy as np
import pandas as pd

from models.optimizasyon import (
    AYRILAN_SU, BIRIM_MALIYET, GUNLUK_IHTIYAC, KARSILAMA_ORANI,
    KARSILANMAYAN_IHTIYAC, SULAMA_MALIYETI, TAHSIS_DURUMU, su_dagitimini_hesapla,
)
from models.senaryo import senaryo_planlarini_hesapla
from models.topsis import (
    NEM_ACIGI, OLCUTLER, agirliklari_normalize_et, sulama_onceligini_hesapla,
    topsis_detaylarini_hesapla,
)
from services import karar_gecmisi
from services.tarla_verisi import BEKLENEN_YAGIS, PLAN_TARIHI, TARLA_ADI, ornek_tarlalari_yukle
from tests.destek import GeciciVeritabaniTesti

PUAN = "TOPSIS puanı"


class DinamikTopsisTesti(unittest.TestCase):
    def setUp(self):
        self.tarlalar = ornek_tarlalari_yukle()

    def test_varsayilan_agirliklarla_ayni_siralama(self):
        agirliklar = agirliklari_normalize_et()
        self.assertEqual(list(agirliklar.values()), [0.45, 0.25, 0.20, 0.10])
        pd.testing.assert_frame_equal(
            sulama_onceligini_hesapla(self.tarlalar),
            sulama_onceligini_hesapla(self.tarlalar, dict(zip(OLCUTLER, (45, 25, 20, 10)))),
        )

    def test_ozel_agirlik_siralamayi_degistirir(self):
        agirliklar = {ad: int(ad == BEKLENEN_YAGIS) for ad in OLCUTLER}
        sonuc = sulama_onceligini_hesapla(self.tarlalar, agirliklar)
        self.assertEqual(sonuc[BEKLENEN_YAGIS].tolist(), [0, 0, 1.5, 2, 3])
        self.assertEqual(sonuc["Sıra"].tolist(), [1, 1, 3, 4, 5])

    def test_agirliklari_normalize_eder(self):
        for sayilar in ((2, 1, 0, 1), (1e308, 1e308, 0, 0)):
            with self.subTest(sayilar=sayilar):
                normalize = agirliklari_normalize_et(dict(zip(OLCUTLER, sayilar)))
                self.assertAlmostEqual(sum(normalize.values()), 1)
                self.assertEqual(normalize[NEM_ACIGI], 0.5)

    def test_gecersiz_agirliklari_reddeder(self):
        for sayilar in ((0, 0, 0, 0), (1, -1, 1, 1), (math.inf, 1, 1, 1), (math.nan, 1, 1, 1),
                        ("geçersiz", 1, 1, 1), (1, 1, 1)):
            with self.subTest(sayilar=sayilar), self.assertRaises(ValueError):
                agirliklari_normalize_et(dict(zip(OLCUTLER, sayilar)))

    def test_ara_hesaplar_ve_sifir_norm(self):
        tarlalar = self.tarlalar.assign(**{BEKLENEN_YAGIS: 0})
        detay = topsis_detaylarini_hesapla(tarlalar)
        self.assertTrue(detay.normalize[BEKLENEN_YAGIS].eq(0).all())
        self.assertEqual(detay.ham[NEM_ACIGI].tolist(), [9, 7, 3, 7, 1])
        np.testing.assert_allclose(detay.agirlikli, detay.normalize * pd.Series(detay.agirliklar))
        for tarla, degerler in detay.agirlikli.iterrows():
            pozitif = math.dist(degerler, detay.idealler.iloc[0])
            negatif = math.dist(degerler, detay.idealler.iloc[1])
            self.assertAlmostEqual(detay.uzakliklar.loc[tarla, "Pozitif ideale uzaklık"], pozitif)
            self.assertAlmostEqual(detay.uzakliklar.loc[tarla, "Negatif ideale uzaklık"], negatif)
            self.assertAlmostEqual(detay.siralama.set_index(TARLA_ADI).loc[tarla, PUAN],
                                   negatif / (negatif + pozitif))


class ButceliTahsisTesti(unittest.TestCase):
    def setUp(self):
        self.tarlalar = ornek_tarlalari_yukle()

    def test_sifir_butce_pozitif_maliyet(self):
        plan = su_dagitimini_hesapla(self.tarlalar, 900, butce=0)
        self.assertTrue(plan[AYRILAN_SU].eq(0).all())
        self.assertTrue(plan[TAHSIS_DURUMU].eq("Su ayrılamadı").all())
        self.assertEqual(plan[SULAMA_MALIYETI].sum(), 0)

    def test_sifir_butce_ve_sifir_maliyetli_tarla(self):
        tarlalar = self.tarlalar.copy()
        tarlalar.loc[0, BIRIM_MALIYET] = 0
        tarlalar.loc[1, GUNLUK_IHTIYAC] = 0
        plan = su_dagitimini_hesapla(tarlalar, 900, butce=0).set_index(TARLA_ADI)
        self.assertEqual(plan[AYRILAN_SU].sum(), 290)
        self.assertEqual(plan.loc["Çınar Tarlası", TAHSIS_DURUMU], "İhtiyacın tamamı karşılandı")
        self.assertEqual(plan.loc["Dereye Bakan Tarla", TAHSIS_DURUMU], "İhtiyaç yok")
        self.assertTrue(math.isnan(plan.loc["Dereye Bakan Tarla", KARSILAMA_ORANI]))

    def test_yetersiz_butce_ve_kisitlar(self):
        for rezerv, butce in ((900, 1000), (150, 355), (0, 1000)):
            with self.subTest(rezerv=rezerv, butce=butce):
                plan = su_dagitimini_hesapla(self.tarlalar, rezerv, butce=butce)
                self.assertLessEqual(plan[AYRILAN_SU].sum(), rezerv + 1e-8)
                self.assertLessEqual(plan[SULAMA_MALIYETI].sum(), butce + 1e-8)
                self.assertTrue(plan[AYRILAN_SU].between(0, plan[GUNLUK_IHTIYAC]).all())
                self.assertAlmostEqual(plan.attrs["amac_degeri"], (plan[AYRILAN_SU] * plan[PUAN]).sum())
        plan = su_dagitimini_hesapla(self.tarlalar, 900, butce=1000)
        self.assertAlmostEqual(plan[AYRILAN_SU].sum(), 290 + 304 / 2.1)
        self.assertAlmostEqual(plan[SULAMA_MALIYETI].sum(), 1000)
        self.assertIn("İhtiyaç kısmen karşılandı", plan[TAHSIS_DURUMU].tolist())

    def test_yeterli_ve_kapali_butce(self):
        eski = su_dagitimini_hesapla(self.tarlalar, 900)
        for butce in (None, 3000):
            with self.subTest(butce=butce):
                plan = su_dagitimini_hesapla(self.tarlalar, 900, butce=butce)
                self.assertEqual(plan[GUNLUK_IHTIYAC].sum(), 1050)
                self.assertAlmostEqual(plan[AYRILAN_SU].sum(), 900)
                self.assertAlmostEqual(plan[KARSILANMAYAN_IHTIYAC].sum(), 150)
                self.assertAlmostEqual(plan[SULAMA_MALIYETI].sum(), 2054.75)
                np.testing.assert_allclose(plan[AYRILAN_SU], eski[AYRILAN_SU], atol=1e-8)

    def test_esit_puanlar_ve_ikincil_amac(self):
        tarlalar = self.tarlalar.iloc[[0, 0]].assign(**{
            TARLA_ADI: ["A", "B"], GUNLUK_IHTIYAC: [80, 50], BIRIM_MALIYET: [1, 2],
        })
        esit = su_dagitimini_hesapla(tarlalar, 100, butce=100)
        self.assertEqual(esit[PUAN].tolist(), [0.5, 0.5])
        self.assertAlmostEqual(esit[AYRILAN_SU].sum(), 90)
        tarlalar[BEKLENEN_YAGIS] = [0, 10]
        sadece_yagis = {ad: int(ad == BEKLENEN_YAGIS) for ad in OLCUTLER}
        plan = su_dagitimini_hesapla(tarlalar, 100, butce=100, agirliklar=sadece_yagis)
        self.assertAlmostEqual(plan.attrs["amac_degeri"], 80)
        self.assertEqual(plan[PUAN].tolist(), [1, 0])
        np.testing.assert_allclose(plan[AYRILAN_SU], [80, 10])
        self.assertIn("İki amaç", plan.attrs["cozum_durumu"])

    def test_gecersiz_butce(self):
        for butce in (-1, math.inf, math.nan):
            with self.subTest(butce=butce), self.assertRaises(ValueError):
                su_dagitimini_hesapla(self.tarlalar, 900, butce=butce)

    def test_senaryo_ortak_agirlik_ve_butceyi_kullanir(self):
        agirliklar = dict(zip(OLCUTLER, [10, 20, 30, 40]))
        temel, senaryo = senaryo_planlarini_hesapla(
            self.tarlalar, 900, 750, 10, agirliklar=agirliklar, butce=1000
        )
        pd.testing.assert_series_equal(temel[PUAN], senaryo[PUAN])
        self.assertAlmostEqual(senaryo[GUNLUK_IHTIYAC].sum(), 1155)
        for plan in (temel, senaryo):
            self.assertLessEqual(plan[SULAMA_MALIYETI].sum(), 1000 + 1e-8)


class ParametreKaydiTesti(GeciciVeritabaniTesti):
    def test_eski_semadan_gecis_ve_yeniden_uretilebilir_kayit(self):
        tarlalar = ornek_tarlalari_yukle().assign(**{PLAN_TARIHI: "2026-12-04"})
        agirliklar = agirliklari_normalize_et(dict(zip(OLCUTLER, (25, 15, 15, 45))))
        plan = su_dagitimini_hesapla(tarlalar, 850, agirliklar=agirliklar, butce=1000)
        eski_id = karar_gecmisi.karari_kaydet("Su Optimizasyonu", plan, 850)
        eski_plan = karar_gecmisi.karar_planini_getir(eski_id)
        with closing(sqlite3.connect(self.karar_db)) as db, db:
            db.execute("ALTER TABLE kararlar DROP COLUMN parametreler_json")
        self.assertIsNone(karar_gecmisi.karar_parametrelerini_getir(eski_id))
        yeni_id = karar_gecmisi.karari_kaydet(
            "Su Optimizasyonu", plan, 850,
            parametreler=dict(profil="Yağış odaklı planlama", agirliklar=agirliklar,
                             butce_etkin=True, butce=1000),
        )
        self.assertIsNone(karar_gecmisi.karar_parametrelerini_getir(eski_id))
        self.assertEqual(karar_gecmisi.karar_planini_getir(eski_id), eski_plan)
        kayit = karar_gecmisi.karar_parametrelerini_getir(yeni_id)
        self.assertEqual(kayit["plan_tarihi"], "2026-12-04")
        self.assertEqual(kayit["model_surumu"], "3.0")
        self.assertEqual(kayit["profil"], "Yağış odaklı planlama")
        self.assertTrue(kayit["butce_etkin"])
        self.assertEqual(kayit["agirliklar"], agirliklar)
        tekrar = su_dagitimini_hesapla(
            pd.DataFrame(kayit["girdiler"]), kayit["rezerv"], agirliklar=kayit["agirliklar"],
            butce=kayit["butce"],
        )
        self.assertEqual(tekrar[TARLA_ADI].tolist(), plan[TARLA_ADI].tolist())
        np.testing.assert_allclose(tekrar[[PUAN, AYRILAN_SU]], plan[[PUAN, AYRILAN_SU]])
