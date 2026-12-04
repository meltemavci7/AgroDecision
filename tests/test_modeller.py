import unittest

import numpy as np
import pandas as pd

from models.optimizasyon import (
    AYRILAN_SU, BIRIM_MALIYET, GUNLUK_IHTIYAC, KARSILANMAYAN_IHTIYAC,
    SULAMA_MALIYETI, su_dagitimini_hesapla,
)
from models.senaryo import senaryo_planlarini_hesapla
from models.topsis import sulama_onceligini_hesapla
from services.tarla_verisi import BEKLENEN_YAGIS, HASSASIYET, TARLA_ADI, ornek_tarlalari_yukle

PUAN = "TOPSIS puanı"


class TopsisTesti(unittest.TestCase):
    def setUp(self):
        self.tarlalar = ornek_tarlalari_yukle()

    def test_temel_siralama_ve_puanlar(self):
        sonuc = sulama_onceligini_hesapla(self.tarlalar)
        self.assertEqual(sonuc[TARLA_ADI].tolist(), [
            "Çınar Tarlası", "Kuzey Parseli", "Dereye Bakan Tarla", "Tepe Tarlası", "Kavak Tarlası",
        ])
        np.testing.assert_allclose(
            sonuc[PUAN], [0.8992985941, 0.7693088657, 0.6888558712, 0.2595558976, 0.0765959105]
        )

    def test_esit_oncelikler(self):
        tarlalar = self.tarlalar.iloc[[0, 0]].copy()
        sonuc = sulama_onceligini_hesapla(tarlalar)
        self.assertEqual(sonuc[PUAN].tolist(), [0.5, 0.5])
        self.assertEqual(sonuc["Sıra"].tolist(), [1, 1])

    def test_tek_tarla(self):
        sonuc = sulama_onceligini_hesapla(self.tarlalar.iloc[:1])
        self.assertEqual(sonuc[PUAN].tolist(), [0.5])

    def test_bos_veri(self):
        with self.assertRaisesRegex(ValueError, "en az bir tarla"):
            sulama_onceligini_hesapla(self.tarlalar.iloc[:0])

    def test_sifir_normlu_yagis_sutunu(self):
        tarlalar = self.tarlalar.assign(**{BEKLENEN_YAGIS: 0})
        sonuc = sulama_onceligini_hesapla(tarlalar)
        self.assertTrue(sonuc[PUAN].between(0, 1).all())
        self.assertEqual(sonuc[TARLA_ADI].iat[0], "Çınar Tarlası")

    def test_dusuk_yagis_onceligi_artirir(self):
        tarlalar = self.tarlalar.iloc[[0, 0]].assign(**{BEKLENEN_YAGIS: [2, 0]})
        sonuc = sulama_onceligini_hesapla(tarlalar)
        self.assertEqual(sonuc[PUAN].tolist(), [1, 0])
        self.assertEqual(sonuc[BEKLENEN_YAGIS].tolist(), [0, 2])

    def test_gecersiz_olcutler(self):
        for alan, deger in ((BEKLENEN_YAGIS, float("nan")), (HASSASIYET, "Bilinmiyor")):
            with self.subTest(alan=alan), self.assertRaises(ValueError):
                sulama_onceligini_hesapla(self.tarlalar.assign(**{alan: deger}))


class OptimizasyonTesti(unittest.TestCase):
    def setUp(self):
        self.tarlalar = ornek_tarlalari_yukle()

    def test_900_metrekup_regresyonu(self):
        plan = su_dagitimini_hesapla(self.tarlalar, 900)
        self.assertEqual(plan[GUNLUK_IHTIYAC].sum(), 1050)
        self.assertEqual(plan[AYRILAN_SU].sum(), 900)
        self.assertEqual(plan[KARSILANMAYAN_IHTIYAC].sum(), 150)
        self.assertAlmostEqual(plan[SULAMA_MALIYETI].sum(), 2054.75)
        self.assertEqual(plan[AYRILAN_SU].tolist(), [290, 190, 215, 205, 0])

    def test_sifir_rezerv(self):
        plan = su_dagitimini_hesapla(self.tarlalar, 0)
        self.assertTrue(plan[AYRILAN_SU].eq(0).all())
        self.assertEqual(plan[KARSILANMAYAN_IHTIYAC].sum(), 1050)
        self.assertEqual(plan[SULAMA_MALIYETI].sum(), 0)

    def test_yetersiz_ve_fazla_rezerv_kisitlari(self):
        for rezerv in (0.5, 750, 1050, 1400):
            with self.subTest(rezerv=rezerv):
                plan = su_dagitimini_hesapla(self.tarlalar, rezerv)
                self.assertTrue(plan[AYRILAN_SU].ge(0).all())
                self.assertTrue(plan[AYRILAN_SU].le(plan[GUNLUK_IHTIYAC]).all())
                self.assertLessEqual(plan[AYRILAN_SU].sum(), rezerv)
                self.assertAlmostEqual(plan[AYRILAN_SU].sum(), min(1050, rezerv))
                np.testing.assert_allclose(plan[SULAMA_MALIYETI], plan[AYRILAN_SU] * plan[BIRIM_MALIYET])

    def test_gecersiz_rezerv_ihtiyac_ve_maliyet(self):
        for rezerv in (-1, float("inf"), float("nan")):
            with self.subTest(rezerv=rezerv), self.assertRaises(ValueError):
                su_dagitimini_hesapla(self.tarlalar, rezerv)
        for alan in (GUNLUK_IHTIYAC, BIRIM_MALIYET):
            for deger in (-1, float("nan")):
                with self.subTest(alan=alan, deger=deger), self.assertRaises(ValueError):
                    su_dagitimini_hesapla(self.tarlalar.assign(**{alan: deger}), 900)


class SenaryoTesti(unittest.TestCase):
    def test_temel_plan_ve_ihtiyac_artisi(self):
        tarlalar = ornek_tarlalari_yukle()
        onceki = tarlalar.copy()
        temel, senaryo = senaryo_planlarini_hesapla(tarlalar, 900, 750, 10)
        self.assertEqual(temel[KARSILANMAYAN_IHTIYAC].sum(), 150)
        self.assertAlmostEqual(senaryo[GUNLUK_IHTIYAC].sum(), 1155)
        self.assertAlmostEqual(senaryo[AYRILAN_SU].sum(), 750)
        self.assertAlmostEqual(senaryo[KARSILANMAYAN_IHTIYAC].sum(), 405)
        self.assertAlmostEqual(senaryo[SULAMA_MALIYETI].sum(), 1803.9)
        pd.testing.assert_series_equal(temel[PUAN], senaryo[PUAN])
        pd.testing.assert_frame_equal(tarlalar, onceki)

    def test_ihtiyac_azalisi_ve_sifirlanmasi(self):
        tarlalar = ornek_tarlalari_yukle()
        for degisim, beklenen in ((-10, 945), (-100, 0)):
            with self.subTest(degisim=degisim):
                _, plan = senaryo_planlarini_hesapla(tarlalar, 900, 1200, degisim)
                self.assertEqual(plan[AYRILAN_SU].sum(), beklenen)
                self.assertEqual(plan[KARSILANMAYAN_IHTIYAC].sum(), 0)

    def test_gecersiz_senaryo(self):
        for degisim in (-101, float("nan")):
            with self.subTest(degisim=degisim), self.assertRaises(ValueError):
                senaryo_planlarini_hesapla(ornek_tarlalari_yukle(), 900, 750, degisim)
