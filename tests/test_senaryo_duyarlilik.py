import codecs
import io
import math
import sqlite3
import unittest
from contextlib import closing
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from models.analiz import (
    ADIM, AMAC, BIRINCI, KALAN_REZERV, PUAN, agirlik_duyarliligi, agirliklari_dagit,
    gosterge_farki, kaynak_duyarliligi, ornekleme_degerleri,
)
from models.optimizasyon import (
    AYRILAN_SU, BIRIM_MALIYET, GUNLUK_IHTIYAC, KARSILANMAYAN_IHTIYAC,
    SULAMA_MALIYETI, su_dagitimini_hesapla,
)
from models.senaryo import (
    BUTCE_KISINTISI, NORMAL, SenaryoAyarlari, hazir_senaryo_olustur, senaryo_planini_hesapla,
)
from models.topsis import NEM_ACIGI, OLCUTLER, agirliklari_normalize_et, sulama_onceligini_hesapla
from services import karar_gecmisi
from services.tarla_verisi import BEKLENEN_YAGIS, PLAN_TARIHI, TARLA_ADI, ornek_tarlalari_yukle
from tests.destek import GeciciVeritabaniTesti, sayfaya_git
from utils.csv_aktarimi import excel_csv


def csv_oku(veri):
    if not veri.startswith(codecs.BOM_UTF8):
        raise AssertionError("UTF-8 BOM eksik")
    return pd.read_csv(io.BytesIO(veri), encoding="utf-8-sig", sep=";", decimal=",")


class SenaryoModeliTesti(unittest.TestCase):
    def setUp(self):
        self.tarlalar = ornek_tarlalari_yukle()
        self.temel = SenaryoAyarlari(NORMAL, 900, None, agirliklari_normalize_et())

    def test_hazir_senaryolar_ve_regresyon_toplamlari(self):
        beklenenler = {
            NORMAL: (900, 1050, 900, 150, 2054.75),
            "Kuraklık": (630, 1260, 630, 630, 1459.8),
            "Yağışlı dönem": (900, 840, 840, 0, 1848.2),
            "Su kaynağı artışı": (1170, 1050, 1050, 0, 2310.25),
            "Ekonomik kriz": (900, 1050, 900, 150, 2876.65),
        }
        for ad, beklenen in beklenenler.items():
            with self.subTest(ad=ad):
                ayar = hazir_senaryo_olustur(ad, self.temel)
                plan = senaryo_planini_hesapla(self.tarlalar, ayar)
                toplamlar = plan[[GUNLUK_IHTIYAC, AYRILAN_SU, KARSILANMAYAN_IHTIYAC, SULAMA_MALIYETI]].sum()
                np.testing.assert_allclose([ayar.rezerv, *toplamlar], beklenen)

    def test_hazir_butce_kisintisi(self):
        with self.assertRaises(ValueError):
            hazir_senaryo_olustur(BUTCE_KISINTISI, self.temel)
        temel = replace(self.temel, butce=1000)
        ayar = hazir_senaryo_olustur(BUTCE_KISINTISI, temel)
        self.assertEqual(ayar.butce, 700)
        self.assertAlmostEqual(senaryo_planini_hesapla(self.tarlalar, ayar)[SULAMA_MALIYETI].sum(), 700)

    def test_degisiklikler_birikmez_tarla_ve_ayarlar_korunur(self):
        kopya = self.tarlalar.copy()
        agirliklar = self.temel.agirliklar.copy()
        kurak = hazir_senaryo_olustur("Kuraklık", self.temel)
        ilk = senaryo_planini_hesapla(self.tarlalar, kurak)
        senaryo_planini_hesapla(self.tarlalar, replace(kurak, yagis_degisim_mm=-5, maliyet_yuzdesi=10))
        pd.testing.assert_frame_equal(ilk, senaryo_planini_hesapla(self.tarlalar, kurak))
        pd.testing.assert_frame_equal(self.tarlalar, kopya)
        self.assertEqual(self.temel.agirliklar, agirliklar)
        self.assertEqual(self.temel.rezerv, 900)
        self.assertIsNone(self.temel.butce)

    def test_maliyet_degisir_butcesiz_sira_tahsis_ve_amac_korunur(self):
        temel_plan = senaryo_planini_hesapla(self.tarlalar, self.temel)
        for degisim in (-100, -20, 40):
            with self.subTest(degisim=degisim):
                plan = senaryo_planini_hesapla(self.tarlalar, replace(self.temel, maliyet_yuzdesi=degisim))
                np.testing.assert_allclose(plan[BIRIM_MALIYET], temel_plan[BIRIM_MALIYET] * (1 + degisim / 100))
                self.assertAlmostEqual(plan[SULAMA_MALIYETI].sum(), 2054.75 * (1 + degisim / 100))
                pd.testing.assert_frame_equal(plan[[PUAN, "Sıra", AYRILAN_SU]], temel_plan[[PUAN, "Sıra", AYRILAN_SU]])
                self.assertEqual(plan.attrs["amac_degeri"], temel_plan.attrs["amac_degeri"])

    def test_sifir_kaynaklar_ve_gecersiz_girdiler(self):
        for degisim in (dict(rezerv=0), dict(butce=0)):
            plan = senaryo_planini_hesapla(self.tarlalar, replace(self.temel, **degisim))
            self.assertEqual(plan[AYRILAN_SU].sum(), 0)
        for degisim in (dict(rezerv=-1), dict(butce=-1), dict(ihtiyac_yuzdesi=-101),
                        dict(maliyet_yuzdesi=-101), dict(yagis_degisim_mm=math.inf)):
            with self.subTest(degisim=degisim), self.assertRaises(ValueError):
                senaryo_planini_hesapla(self.tarlalar, replace(self.temel, **degisim))

    def test_yagis_alt_siniri_ve_yeniden_topsis(self):
        duzeltilmis = senaryo_planini_hesapla(self.tarlalar, replace(self.temel, yagis_degisim_mm=-50))
        self.assertTrue(duzeltilmis[BEKLENEN_YAGIS].eq(0).all())
        beklenen = sulama_onceligini_hesapla(self.tarlalar.assign(**{BEKLENEN_YAGIS: 0}))
        np.testing.assert_allclose(duzeltilmis[PUAN], beklenen[PUAN])

    def test_fark_tanimlari(self):
        self.assertEqual(gosterge_farki(100, 80), (-20, -20))
        self.assertEqual(gosterge_farki(0, 80), (80, None))
        self.assertEqual(gosterge_farki(None, 0), (None, None))

    def test_csv_metin_ve_negatif_sayi_ayrimi(self):
        tablo = pd.DataFrame({"Tarla adı": ["=örnek", "Çınar Tarlası"], "Fark": [-2.5, 3.5]})
        sonuc = csv_oku(excel_csv(tablo))
        self.assertEqual(sonuc["Tarla adı"].tolist(), ["'=örnek", "Çınar Tarlası"])
        self.assertEqual(sonuc["Fark"].tolist(), [-2.5, 3.5])
        self.assertEqual(tablo["Tarla adı"].iat[0], "=örnek")


class DuyarlilikModeliTesti(unittest.TestCase):
    def setUp(self):
        self.veri = ornek_tarlalari_yukle()
        self.temel = SenaryoAyarlari(NORMAL, 900, None, agirliklari_normalize_et())

    def test_agirlik_toplami_oranlari_ve_sinirlar(self):
        for olcut in OLCUTLER:
            for agirlik in (0, 0.45, 0.8, 1):
                with self.subTest(olcut=olcut, agirlik=agirlik):
                    sonuc = agirliklari_dagit(self.temel.agirliklar, olcut, agirlik)
                    self.assertAlmostEqual(sum(sonuc.values()), 1)
                    self.assertEqual(sonuc[olcut], agirlik)
                    oranlar = [sonuc[ad] / self.temel.agirliklar[ad] for ad in OLCUTLER if ad != olcut]
                    np.testing.assert_allclose(oranlar, [oranlar[0]] * 3)

    def test_diger_agirliklar_sifirsa_esit_pay(self):
        baslangic = {ad: int(ad == NEM_ACIGI) for ad in OLCUTLER}
        sonuc = agirliklari_dagit(baslangic, NEM_ACIGI, 0.4)
        np.testing.assert_allclose(list(sonuc.values()), [0.4, 0.2, 0.2, 0.2])
        self.assertEqual(agirliklari_dagit(baslangic, NEM_ACIGI, 1), baslangic)

    def test_topsis_adimlari_temel_model_ve_esit_liderler(self):
        tablo, liderler = agirlik_duyarliligi(self.veri, self.temel, BEKLENEN_YAGIS, [0, 10, 100])
        temel_puan = sulama_onceligini_hesapla(self.veri).set_index(TARLA_ADI)[PUAN]
        karsilastir = tablo[tablo[ADIM].eq(10)].set_index(TARLA_ADI)[PUAN]
        pd.testing.assert_series_equal(karsilastir, temel_puan)
        self.assertEqual(set(liderler[-1]["Liderler"]), {"Çınar Tarlası", "Kuzey Parseli"})

    def test_kaynak_duyarliligi_modelle_uyumlu(self):
        ornekler = {"rezerv": [0, 900, 1100], "butce": [0, 1000, 3000], "maliyet_yuzdesi": [-20, 0, 20]}
        for alan, degerler in ornekler.items():
            with self.subTest(alan=alan):
                tablo = kaynak_duyarliligi(self.veri, self.temel, alan, degerler)
                beklenen = senaryo_planini_hesapla(self.veri, replace(self.temel, **{alan: degerler[1]}))
                self.assertAlmostEqual(tablo[AYRILAN_SU].iat[1], beklenen[AYRILAN_SU].sum())
                self.assertAlmostEqual(tablo[SULAMA_MALIYETI].iat[1], beklenen[SULAMA_MALIYETI].sum())
                self.assertAlmostEqual(tablo[AMAC].iat[1], beklenen.attrs["amac_degeri"])
                self.assertGreaterEqual(tablo[KALAN_REZERV].min(), 0)

    def test_aralik_ve_adim_sinirlari(self):
        np.testing.assert_allclose(ornekleme_degerleri(0, 100, 3), [0, 50, 100])
        for alt, ust, adim in ((100, 0, 3), (0, math.inf, 3), (0, 1, 32), (0, 1, 1)):
            with self.subTest(adim=adim), self.assertRaises(ValueError):
                ornekleme_degerleri(alt, ust, adim)


class AsamaDortArayuzTesti(GeciciVeritabaniTesti):
    def setUp(self):
        super().setUp()
        self.uygulama = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run()

    def sayfa(self, ad):
        sayfaya_git(self.uygulama, ad)
        self.assertFalse(self.uygulama.exception)
        self.assertFalse(self.uygulama.error)

    def test_senaryolar_csv_ve_anlik_ayarlar(self):
        self.sayfa("Senaryo Analizi")
        tablo = self.uygulama.dataframe[0].value.set_index("Gösterge")
        self.assertEqual(tablo.loc[AYRILAN_SU, ["Kuraklık", "Yağışlı dönem"]].tolist(), ["630", "840"])
        self.assertEqual(tablo.loc[KARSILANMAYAN_IHTIYAC, "Yağışlı dönem"], "0")
        self.assertNotIn(BUTCE_KISINTISI, self.uygulama.multiselect[0].options)
        self.assertGreaterEqual(len(self.uygulama.get("plotly_chart")), 2)
        veri = csv_oku(self.uygulama.session_state["senaryo_csv"])
        hucre = veri.loc[veri["Senaryo"].eq("Kuraklık") & veri["Gösterge"].eq(GUNLUK_IHTIYAC)]
        self.assertEqual(hucre["Senaryo değeri"].iat[0], 1260)
        self.assertEqual(hucre["Mutlak fark (senaryo − temel)"].iat[0], 210)
        self.assertEqual(hucre["Yüzdesel fark (%)"].iat[0], 20)
        self.assertIn(PLAN_TARIHI, veri)
        self.assertTrue(self.uygulama.get("download_button"))
        self.sayfa("Genel Bakış")
        self.assertEqual(self.uygulama.metric[1].value, "900 m³")
        self.assertEqual(self.uygulama.metric[6].value, "2.054,75 TL")

    def test_dort_duyarlilik_sayfasi_csv_ve_birinciler(self):
        self.sayfa("Duyarlılık Analizi")
        for tur in self.uygulama.selectbox[0].options:
            with self.subTest(tur=tur):
                self.uygulama.selectbox[0].set_value(tur).run()
                self.assertFalse(self.uygulama.exception)
                self.assertFalse(self.uygulama.error)
                veri = csv_oku(self.uygulama.session_state["duyarlilik_csv"])
                self.assertEqual(len(veri), 55 if tur == "TOPSIS kriter ağırlığı" else 11)
                self.assertIn(BIRINCI, veri)
                self.assertIn(PLAN_TARIHI, veri)
                self.assertTrue(self.uygulama.get("plotly_chart"))
        self.uygulama.selectbox[0].set_value("TOPSIS kriter ağırlığı").run()
        self.uygulama.selectbox[1].set_value(BEKLENEN_YAGIS).run()
        veri = csv_oku(self.uygulama.session_state["duyarlilik_csv"])
        self.assertIn("Çınar Tarlası, Kuzey Parseli", veri[BIRINCI].tolist())

    def test_ozel_senaryonun_yedi_girdisi_ve_tarih(self):
        self.sayfa("Senaryo Analizi")
        istenen = {
            "Senaryo su rezervi (m³)": 700.0, "Günlük su ihtiyacı değişimi (%)": 10.0,
            "Birim sulama maliyeti değişimi (%)": -20.0, "Beklenen yağış değişimi (mm)": -0.5,
        }
        for alan in self.uygulama.number_input:
            if alan.label in istenen:
                alan.set_value(istenen[alan.label])
        for kutu in self.uygulama.checkbox:
            if kutu.label in ("Senaryoda bütçe kısıtını etkinleştir", "Senaryo için ayrı TOPSIS ağırlıkları kullan"):
                kutu.check()
        self.uygulama.run()
        for alan in self.uygulama.number_input:
            if alan.label in OLCUTLER:
                alan.set_value(float(alan.label == BEKLENEN_YAGIS))
        self.uygulama.run()
        self.assertFalse(self.uygulama.exception)
        self.assertFalse(self.uygulama.error)
        tablo = self.uygulama.dataframe[0].value.set_index("Gösterge")
        self.assertEqual(tablo.loc[GUNLUK_IHTIYAC, "Senaryo"], "1.155")
        self.assertEqual(tablo.loc[AYRILAN_SU, "Senaryo"], "0")
        self.assertEqual(tablo.loc[BIRINCI, "Senaryo"], "Çınar Tarlası, Kuzey Parseli")
        self.assertEqual(tablo.loc[SULAMA_MALIYETI, "Temel plan"], "2.054,75")

        dugme = next(dugme for dugme in self.uygulama.button if dugme.label == "Planı karar geçmişine kaydet")
        dugme.click().run()
        parametreler = karar_gecmisi.karar_parametrelerini_getir(1)
        plan = karar_gecmisi.karar_planini_getir(1)
        self.assertEqual(parametreler["rezerv"], 700)
        self.assertTrue(parametreler["butce_etkin"])
        self.assertEqual(parametreler["butce"], 0)
        self.assertEqual(parametreler["agirliklar"][BEKLENEN_YAGIS], 1)
        self.assertEqual(parametreler["senaryo_degisiklikleri"]["Birim maliyet değişimi (%)"], -20)
        self.assertEqual(parametreler["senaryo_degisiklikleri"]["Beklenen yağış değişimi (mm)"], -0.5)
        self.assertGreaterEqual(min(tarla[BEKLENEN_YAGIS] for tarla in plan), 0)
        self.assertEqual({tarla[PLAN_TARIHI] for tarla in plan}, {parametreler["plan_tarihi"]})
        self.assertIsNone(self.uygulama.session_state["karar_ayarlari"].butce)

    def test_senaryo_kaydi_filtreler_ve_eski_kayit(self):
        eski_plan = su_dagitimini_hesapla(ornek_tarlalari_yukle(), 900)
        eski_id = karar_gecmisi.karari_kaydet("Su Optimizasyonu", eski_plan, 900)
        eski_ayrinti = karar_gecmisi.karar_planini_getir(eski_id)
        with closing(sqlite3.connect(self.karar_db)) as db, db:
            db.execute("UPDATE kararlar SET tarih = '2020-01-02T10:00:00+03:00' WHERE id = ?", (eski_id,))
        self.sayfa("Senaryo Analizi")
        self.uygulama.selectbox[0].set_value("Kuraklık").run()
        sonraki_kayit = next(dugme for dugme in self.uygulama.button if dugme.label == "Planı karar geçmişine kaydet")
        sonraki_kayit.click().run()
        kayitlar = karar_gecmisi.kararlari_listele()
        self.assertEqual(len(kayitlar), 2)
        yeni = karar_gecmisi.karar_parametrelerini_getir(kayitlar[0]["id"])
        self.assertEqual(yeni["senaryo_adi"], "Kuraklık")
        self.assertEqual(yeni["senaryo_degisiklikleri"]["Su ihtiyacı değişimi (%)"], 20)
        self.assertEqual(yeni["senaryo_degisiklikleri"]["Temel rezerv (m³)"], 900)
        self.assertEqual(yeni["rezerv"], 630)
        self.assertEqual(karar_gecmisi.karar_planini_getir(eski_id), eski_ayrinti)
        self.sayfa("Karar Geçmişi")
        self.uygulama.multiselect[0].set_value(["Su Optimizasyonu"]).run()
        self.assertEqual(self.uygulama.dataframe[0].value["Kayıt no"].tolist(), [eski_id])
        self.assertTrue(any("kayıtlı değil" in bildirim.value for bildirim in self.uygulama.info))
        self.uygulama.multiselect[0].set_value([])
        tarih = date(2020, 1, 2)
        self.uygulama.date_input[0].set_value((tarih, tarih)).run()
        self.assertEqual(self.uygulama.dataframe[0].value["Kayıt no"].tolist(), [eski_id])
        self.assertTrue(self.uygulama.get("download_button"))
        csv_plan = csv_oku(excel_csv(pd.DataFrame(eski_ayrinti)))
        self.assertEqual(csv_plan[TARLA_ADI].tolist(), eski_plan[TARLA_ADI].tolist())
        self.assertAlmostEqual(csv_plan[SULAMA_MALIYETI].sum(), 2054.75)
