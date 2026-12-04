import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
from unittest.mock import Mock, patch

import pandas as pd
import requests

from models.optimizasyon import AYRILAN_SU, su_dagitimini_hesapla
from services import karar_gecmisi, tarla_deposu
from services.hava_durumu import HavaTahmini, yarinin_tahminini_getir
from services.tarla_verisi import (
    ALAN, BEKLENEN_YAGIS, BIRIM_MALIYET, BOYLAM, ENLEM, GECEN_GUN,
    GUNCELLENME, HASSASIYET, HAVA_VERISI, HEDEF_NEM, MEVCUT_NEM, OLUSTURULMA,
    SICAKLIK, SU_IHTIYACI, TARLA_ADI, TARLA_ID, URUN_TURU,
    hava_tahminlerini_uygula, ornek_tarlalari_yukle,
)
from tests.destek import GeciciVeritabaniTesti, tarla_bilgileri


class TarlaDeposuTesti(GeciciVeritabaniTesti):
    def test_ilk_kurulum_ve_yeniden_acilis(self):
        ilk = tarla_deposu.tarlalari_yukle()
        self.assertEqual(len(ilk), 5)
        self.assertTrue(ilk[TARLA_ID].is_unique)
        self.assertTrue(ilk[ENLEM].isna().all())
        self.assertTrue(ilk[BOYLAM].isna().all())
        self.assertTrue(ilk[HAVA_VERISI].eq("Sentetik CSV örneği").all())
        ornek = ornek_tarlalari_yukle()
        pd.testing.assert_frame_equal(ilk[ornek.columns], ornek, check_dtype=False)
        with patch.object(tarla_deposu, "ornek_tarlalari_yukle", side_effect=AssertionError):
            pd.testing.assert_frame_equal(tarla_deposu.tarlalari_yukle(), ilk)

    def test_es_zamanli_ilk_kurulum(self):
        with ThreadPoolExecutor(max_workers=4) as islemciler:
            adetler = list(islemciler.map(lambda _: len(tarla_deposu.tarlalari_yukle()), range(4)))
        self.assertEqual(adetler, [5, 5, 5, 5])

    def test_basarisiz_aktarim_geri_alinir(self):
        ornek = ornek_tarlalari_yukle().assign(**{TARLA_ADI: "Yinelenen tarla"})
        with patch.object(tarla_deposu, "ornek_tarlalari_yukle", return_value=ornek):
            with self.assertRaises(sqlite3.IntegrityError):
                tarla_deposu.tarlalari_yukle()
        self.assertEqual(len(tarla_deposu.tarlalari_yukle()), 5)

    def test_ekleme_guncelleme_ve_kalici_koordinatlar(self):
        bilgiler = tarla_bilgileri()
        tarla_id = tarla_deposu.tarla_ekle(bilgiler)
        onceki = tarla_deposu.tarlalari_yukle().set_index(TARLA_ID).loc[tarla_id]
        bilgiler.update({TARLA_ADI: "Yeni Ad", SU_IHTIYACI: 50, ENLEM: 38.125})
        tarla_deposu.tarla_guncelle(tarla_id, bilgiler, onceki[GUNCELLENME])
        guncel = tarla_deposu.tarlalari_yukle().set_index(TARLA_ID).loc[tarla_id]
        self.assertEqual(guncel[TARLA_ADI], "Yeni Ad")
        self.assertEqual(guncel[SU_IHTIYACI], 50)
        self.assertEqual((guncel[ENLEM], guncel[BOYLAM]), (38.125, 32.48))
        self.assertEqual(guncel[OLUSTURULMA], onceki[OLUSTURULMA])
        self.assertGreater(guncel[GUNCELLENME], onceki[GUNCELLENME])
        with self.assertRaisesRegex(ValueError, "değişti"):
            tarla_deposu.tarla_guncelle(tarla_id, bilgiler, onceki[GUNCELLENME])

    def test_silinen_tarlalar_geri_gelmez_ve_kimlik_yeniden_verilmez(self):
        tarlalar = tarla_deposu.tarlalari_yukle()
        for _, tarla in tarlalar.iterrows():
            tarla_deposu.tarla_sil(int(tarla[TARLA_ID]), tarla[GUNCELLENME])
        self.assertTrue(tarla_deposu.tarlalari_yukle().empty)
        self.assertGreater(tarla_deposu.tarla_ekle(tarla_bilgileri()), tarlalar[TARLA_ID].max())
        self.assertEqual(len(tarla_deposu.tarlalari_yukle()), 1)

    def test_yinelenen_ad_duzenleme_dahil_reddedilir(self):
        kayit = tarla_deposu.tarlalari_yukle().iloc[1]
        bilgiler = tarla_bilgileri("  ÇINAR  TARLASI ")
        with self.assertRaisesRegex(ValueError, "zaten"):
            tarla_deposu.tarla_ekle(bilgiler)
        with self.assertRaisesRegex(ValueError, "zaten"):
            tarla_deposu.tarla_guncelle(int(kayit[TARLA_ID]), bilgiler, kayit[GUNCELLENME])
        self.assertEqual(len(tarla_deposu.tarlalari_yukle()), 5)

    def test_eksik_ve_gecersiz_tarla_girdileri(self):
        hatali = (
            (TARLA_ADI, " "), (URUN_TURU, None), (ALAN, 0), (ALAN, "sayı"),
            (MEVCUT_NEM, 101), (HEDEF_NEM, -1), (SICAKLIK, float("inf")),
            (SU_IHTIYACI, -1), (BEKLENEN_YAGIS, -1), (BIRIM_MALIYET, -1),
            (GECEN_GUN, -1), (GECEN_GUN, 2.5), (HASSASIYET, "?"),
            (ENLEM, 91), (ENLEM, None), (BOYLAM, -181),
        )
        for alan, deger in hatali:
            bilgiler = tarla_bilgileri()
            bilgiler[alan] = deger
            with self.subTest(alan=alan, deger=deger), self.assertRaises(ValueError):
                tarla_deposu.tarla_ekle(bilgiler)
        self.assertFalse(self.tarla_db.exists())

    def test_tahmin_tarihe_kimlige_ve_koordinata_baglidir(self):
        tarla_id = tarla_deposu.tarla_ekle(tarla_bilgileri())
        tarih = date(2026, 12, 4)
        tahminler = {tarla_id: HavaTahmini(tarih, 5, 20, 37.87, 32.48)}
        tarlalar = tarla_deposu.tarlalari_yukle()
        bugun = hava_tahminlerini_uygula(tarlalar, tahminler, date(2026, 12, 3))
        pd.testing.assert_frame_equal(bugun, tarlalar)

        tarla = tarlalar.set_index(TARLA_ID).loc[tarla_id]
        tarla_deposu.tarla_guncelle(tarla_id, tarla_bilgileri("Adı Değişti"), tarla[GUNCELLENME])
        tarlalar = tarla_deposu.tarlalari_yukle()
        sonuc = hava_tahminlerini_uygula(tarlalar, tahminler, tarih).set_index(TARLA_ID)
        self.assertEqual(sonuc.loc[tarla_id, BEKLENEN_YAGIS], 20)
        self.assertIn("04.12.2026", sonuc.loc[tarla_id, HAVA_VERISI])
        tarlalar.loc[tarlalar[TARLA_ID].eq(tarla_id), ENLEM] = 38
        pd.testing.assert_frame_equal(hava_tahminlerini_uygula(tarlalar, tahminler, tarih), tarlalar)


class KararGecmisiTesti(GeciciVeritabaniTesti):
    def test_sqlite_yazma_okuma_ve_plan_kopyasi(self):
        self.assertEqual(karar_gecmisi.kararlari_listele(), [])
        self.assertFalse(self.karar_db.exists())
        plan = su_dagitimini_hesapla(tarla_deposu.tarlalari_yukle(), 900)
        karar_id = karar_gecmisi.karari_kaydet("Su Optimizasyonu", plan, 900)
        plan.loc[:, AYRILAN_SU] = 0
        kayit = karar_gecmisi.kararlari_listele()[0]
        self.assertEqual(kayit["id"], karar_id)
        self.assertEqual(kayit["maliyet"], 2054.75)
        self.assertTrue(kayit["tarih"].endswith("+03:00"))
        kayitli = karar_gecmisi.karar_planini_getir(karar_id)
        self.assertEqual(sum(tarla[AYRILAN_SU] for tarla in kayitli), 900)
        self.assertTrue(all(TARLA_ID in tarla for tarla in kayitli))

    def test_eski_karar_bilgisi_korunur(self):
        plan = su_dagitimini_hesapla(ornek_tarlalari_yukle(), 900)
        karar_id = karar_gecmisi.karari_kaydet("Su Optimizasyonu", plan, 900)
        with closing(sqlite3.connect(self.karar_db)) as baglanti, baglanti:
            baglanti.execute("UPDATE kararlar SET plan_json = ? WHERE id = ?", ('[{"Sıra":1}]', karar_id))
        self.assertEqual(karar_gecmisi.karar_planini_getir(karar_id), [{"Sıra": 1}])


class HavaServisiTesti(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("services.hava_durumu.bugunun_tarihi", return_value=date(2026, 12, 3)))
        self.istek = self.enterContext(patch("services.hava_durumu.requests.get"))

    def test_yarinin_tahminini_okur(self):
        self.istek.return_value.json.return_value = {"daily": {
            "time": ["2026-12-03", "2026-12-04"],
            "temperature_2m_max": [30, 15],
            "precipitation_sum": [0, 6.5],
        }}
        self.assertEqual(yarinin_tahminini_getir(37.87, 32.48), HavaTahmini(
            date(2026, 12, 4), 15, 6.5, 37.87, 32.48
        ))
        parametreler = self.istek.call_args.kwargs["params"]
        self.assertEqual(parametreler["start_date"], "2026-12-04")
        self.assertEqual(parametreler["end_date"], "2026-12-04")

    def test_baglanti_hatasi_ve_zaman_asimi(self):
        for hata in (requests.ConnectionError, requests.Timeout):
            self.istek.side_effect = hata
            with self.subTest(hata=hata), self.assertRaisesRegex(RuntimeError, "ulaşılamadı"):
                yarinin_tahminini_getir(37.87, 32.48)

    def test_http_hatasi_ve_bozuk_yanit(self):
        self.istek.return_value = Mock(raise_for_status=Mock(side_effect=requests.HTTPError))
        with self.assertRaisesRegex(RuntimeError, "ulaşılamadı"):
            yarinin_tahminini_getir(37.87, 32.48)
        self.istek.return_value = Mock(json=Mock(return_value={"daily": {}}))
        with self.assertRaisesRegex(RuntimeError, "geçerli tahmin"):
            yarinin_tahminini_getir(37.87, 32.48)

    def test_gecersiz_koordinat_istek_gondermez(self):
        with self.assertRaises(ValueError):
            yarinin_tahminini_getir(91, 32.48)
        self.istek.assert_not_called()

    def test_sayisal_tasma_gecersiz_tahmin_olarak_bildirilir(self):
        self.istek.return_value.json.return_value = {
            "daily": {
                "time": ["2026-12-04"],
                "temperature_2m_max": [10**400],
                "precipitation_sum": [0],
            }
        }
        with self.assertRaisesRegex(RuntimeError, "geçerli tahmin"):
            yarinin_tahminini_getir(39.0, 35.0)
