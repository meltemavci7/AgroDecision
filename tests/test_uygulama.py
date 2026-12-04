import json
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path
from unittest.mock import patch

from streamlit.dataframe_util import convert_arrow_bytes_to_pandas_df
from streamlit.testing.v1 import AppTest

from karar_kriterleri import OZEL_PROFIL, PROFILLER
from models.optimizasyon import (
    AYRILAN_SU, BIRIM_MALIYET, KARSILAMA_ORANI, KARSILANMAYAN_IHTIYAC, SULAMA_MALIYETI,
    su_dagitimini_hesapla,
)
from services import karar_gecmisi, tarla_deposu
from services.hava_durumu import HavaTahmini
from services.tarla_verisi import (
    BEKLENEN_YAGIS, GUNCELLENME, HAVA_VERISI, OLUSTURULMA, PLAN_TARIHI, SU_IHTIYACI,
    SICAKLIK, TARLA_ADI, TARLA_ID, URUN_TURU, ornek_tarlalari_yukle,
)
from tests.destek import GeciciVeritabaniTesti, sayfaya_git, tarla_bilgileri

APP_DOSYASI = Path(__file__).resolve().parents[1] / "app.py"


class UygulamaTesti(GeciciVeritabaniTesti):
    def setUp(self):
        super().setUp()
        self.uygulama = AppTest.from_file(str(APP_DOSYASI)).run()
        self.assertFalse(self.uygulama.exception)

    def sayfayi_ac(self, sayfa):
        sayfaya_git(self.uygulama, sayfa)
        self.assertFalse(self.uygulama.exception)
        self.assertEqual([baslik.value for baslik in self.uygulama.main.title], [sayfa])

    def dugme(self, etiket):
        return next(dugme for dugme in self.uygulama.button if dugme.label == etiket)

    def secim(self, etiket):
        return next(secim for secim in self.uygulama.selectbox if secim.label == etiket)

    def arama_alani(self):
        return next(alan for alan in self.uygulama.text_input if alan.label == "Tarla adına göre ara")

    def optimizasyonu_kontrol_et(self, ihtiyac, acik, maliyet, tarla_ihtiyaci=None):
        self.sayfayi_ac("Su Optimizasyonu")
        self.assertFalse(self.uygulama.error)
        plan = self.uygulama.dataframe[0].value
        self.assertEqual(len(self.uygulama.get("plotly_chart")), 1)
        self.assertEqual(plan[SU_IHTIYACI].sum(), ihtiyac)
        self.assertEqual(plan[AYRILAN_SU].sum(), 900)
        self.assertEqual(plan[KARSILANMAYAN_IHTIYAC].sum(), acik)
        self.assertAlmostEqual(plan[SULAMA_MALIYETI].sum(), maliyet)
        self.assertEqual(self.uygulama.metric[0].value, "900 m³")
        self.assertEqual(self.uygulama.metric[1].value, f"{acik} m³")
        deneme = plan[plan[TARLA_ADI].eq("Deneme Parseli")]
        if tarla_ihtiyaci is None:
            self.assertTrue(deneme.empty)
        else:
            self.assertEqual(deneme[SU_IHTIYACI].tolist(), [tarla_ihtiyaci])
            self.assertEqual(deneme[AYRILAN_SU].tolist(), [tarla_ihtiyaci])

    def test_sayfa_basliklari_ve_temel_plan(self):
        self.assertEqual(self.uygulama.sidebar.title[0].value, "AgroDecision")
        self.assertEqual(self.uygulama.metric[0].label, "Tarla Sayısı")
        self.assertEqual(self.uygulama.metric[3].label, "Günlük Su Açığı")
        self.assertEqual(len(self.uygulama.get("plotly_chart")), 2)
        cubuk = self.uygulama.get("progress")[0].proto
        self.assertEqual(cubuk.value, int(100 * 900 / 1050))
        self.assertIn("%85,71", cubuk.text)
        sayfalar = (
            "Genel Bakış", "Tarla Yönetimi", "Karar Kriterleri",
            "Sulama Öncelik Analizi", "Su Optimizasyonu", "Senaryo Analizi", "Duyarlılık Analizi",
            "Karar Geçmişi",
        )
        self.assertEqual([grup.label for grup in self.uygulama.sidebar.radio], ["Yönetim", "Karar Destek", "Raporlama"])
        self.assertEqual([ad for grup in self.uygulama.sidebar.radio for ad in grup.options], list(sayfalar))
        for sayfa in sayfalar:
            with self.subTest(sayfa=sayfa):
                self.sayfayi_ac(sayfa)
                self.assertFalse(self.uygulama.error)
                self.assertEqual([grup.value for grup in self.uygulama.sidebar.radio if grup.value], [sayfa])
                if sayfa == "Su Optimizasyonu":
                    self.assertEqual(
                        [metrik.value for metrik in self.uygulama.metric[:4]],
                        ["900 m³", "150 m³", "0 m³", "2.054,75 TL"],
                    )

    def test_tablo_gosterimi_ve_ihtiyaci_olmayan_tarla(self):
        bilgiler = tarla_bilgileri("Su ihtiyacı olmayan tarla")
        bilgiler[SU_IHTIYACI] = 0.0
        bilgiler[BIRIM_MALIYET] = 2.1254
        tarla_deposu.tarla_ekle(bilgiler)
        self.sayfayi_ac("Tarla Yönetimi")
        tarlalar = self.uygulama.dataframe[0]
        self.assertTrue({TARLA_ID, OLUSTURULMA, GUNCELLENME}.isdisjoint(tarlalar.proto.column_order))
        self.assertTrue(any(exp.label == "Seçili tarlanın kayıt bilgileri" for exp in self.uygulama.expander))

        self.sayfayi_ac("Su Optimizasyonu")
        tablo = self.uygulama.dataframe[0]
        self.assertIn(2.1254, tablo.value[BIRIM_MALIYET].tolist())
        gosterilen_degerler = tablo.proto.arrow_data.styler.display_values
        gorunum = convert_arrow_bytes_to_pandas_df(gosterilen_degerler).set_index(TARLA_ADI)
        satir = gorunum.loc[bilgiler[TARLA_ADI]]
        self.assertRegex(satir["TOPSIS puanı"], r"^\d,\d{3}$")
        self.assertEqual(satir[BIRIM_MALIYET], "2,13")
        self.assertEqual(satir[SULAMA_MALIYETI], "0,00")
        self.assertEqual(satir[AYRILAN_SU], "0")
        self.assertEqual(satir[KARSILAMA_ORANI], "Uygulanamaz")

    def test_formlar_arama_filtre_onay_ve_analiz_entegrasyonu(self):
        self.optimizasyonu_kontrol_et(1050, 150, 2054.75)
        self.sayfayi_ac("Tarla Yönetimi")
        self.dugme("Yeni tarla ekle").click().run()
        self.dugme("Tarlayı ekle").click().run()
        self.assertIn("boş", self.uygulama.error[0].value)
        bilgiler = tarla_bilgileri("Deneme Parseli")
        bilgiler[URUN_TURU] = "Arpa"
        bilgiler[SU_IHTIYACI] = 20.0
        for alan in self.uygulama.text_input:
            if alan.label in (TARLA_ADI, URUN_TURU) and not alan.value:
                alan.set_value(bilgiler[alan.label])
        yeni_sayilar = [alan for alan in self.uygulama.number_input if alan.key.startswith("yeni_tarla_")]
        self.assertEqual(len(yeni_sayilar), 10)
        for alan in yeni_sayilar:
            alan.set_value(bilgiler[alan.label])
        self.secim("Ürün hassasiyeti").set_value("Orta")
        self.dugme("Tarlayı ekle").click().run()
        self.assertFalse(self.uygulama.error)
        self.assertEqual(self.uygulama.metric[0].value, "6")
        self.optimizasyonu_kontrol_et(1070, 170, 2065.75, tarla_ihtiyaci=20)

        self.sayfayi_ac("Tarla Yönetimi")
        self.secim("Ürün türüne göre filtrele").set_value("Arpa").run()
        self.arama_alani().set_value("  DENEME  ").run()
        self.assertEqual(self.uygulama.dataframe[0].value[TARLA_ADI].tolist(), ["Deneme Parseli"])
        tarla_id = self.uygulama.dataframe[0].value[TARLA_ID].iat[0]
        ihtiyac = next(
            alan for alan in self.uygulama.number_input
            if alan.label == SU_IHTIYACI and alan.key.startswith(f"tarla_{tarla_id}_")
        )
        ihtiyac.set_value(50.0)
        self.dugme("Değişiklikleri kaydet").click().run()
        self.assertEqual(self.uygulama.dataframe[0].value[SU_IHTIYACI].tolist(), [50])
        self.assertEqual(self.uygulama.dataframe[0].value[TARLA_ID].iat[0], tarla_id)

        self.sayfayi_ac("Genel Bakış")
        self.assertEqual(self.uygulama.metric[2].value, "1.100 m³")
        self.sayfayi_ac("Sulama Öncelik Analizi")
        self.assertIn("Deneme Parseli", self.uygulama.dataframe[0].value[TARLA_ADI].tolist())
        self.optimizasyonu_kontrol_et(1100, 200, 2082.25, tarla_ihtiyaci=50)
        self.sayfayi_ac("Senaryo Analizi")
        self.assertEqual(self.uygulama.dataframe[0].value.iloc[1, 1], "1.100")

        self.sayfayi_ac("Tarla Yönetimi")
        self.arama_alani().set_value("Deneme").run()
        self.dugme("Tarlayı sil").click().run()
        self.assertTrue(self.uygulama.warning)
        self.assertEqual(self.uygulama.metric[0].value, "6")
        self.uygulama.checkbox[0].check()
        self.dugme("Tarlayı sil").click().run()
        self.assertEqual(self.uygulama.metric[0].value, "5")
        self.assertNotIn(tarla_id, tarla_deposu.tarlalari_yukle()[TARLA_ID].tolist())
        self.optimizasyonu_kontrol_et(1050, 150, 2054.75)

    def test_eski_karar_kayitlari_secilebilir(self):
        plan = su_dagitimini_hesapla(ornek_tarlalari_yukle(), 900)
        ilk_id = karar_gecmisi.karari_kaydet("Su Optimizasyonu", plan, 900)
        # İlk kayıt biçiminde sıcaklık ve yağış alanları bulunmuyordu.
        ilk_plan = plan[karar_gecmisi.PLAN_SUTUNLARI].drop(columns=[SICAKLIK, BEKLENEN_YAGIS])
        with closing(sqlite3.connect(self.karar_db)) as baglanti, baglanti:
            baglanti.execute(
                "UPDATE kararlar SET plan_json = ? WHERE id = ?",
                (json.dumps(ilk_plan.to_dict("records"), ensure_ascii=False), ilk_id),
            )
        ikinci_id = karar_gecmisi.karari_kaydet("Su Optimizasyonu", plan, 900)

        self.sayfayi_ac("Karar Geçmişi")
        self.assertFalse(self.uygulama.error)
        self.assertEqual(self.uygulama.dataframe[0].value["Kayıt no"].tolist(), [ikinci_id, ilk_id])
        for karar_id in (ikinci_id, ilk_id):
            with self.subTest(karar_id=karar_id):
                self.uygulama.selectbox[0].set_value(karar_id).run()
                self.assertFalse(self.uygulama.exception)
                self.assertFalse(self.uygulama.error)
                ayrinti = self.uygulama.dataframe[1].value
                self.assertEqual(ayrinti[TARLA_ADI].tolist(), plan[TARLA_ADI].tolist())
                self.assertAlmostEqual(ayrinti[SULAMA_MALIYETI].sum(), 2054.75)
                self.assertEqual(SICAKLIK in ayrinti, karar_id == ikinci_id)
                self.assertNotIn(TARLA_ID, ayrinti)
                self.assertTrue(any("kayıtlı değil" in bildirim.value for bildirim in self.uygulama.info))

    def test_bos_tarlalarla_sayfalar_acilir(self):
        for _, tarla in tarla_deposu.tarlalari_yukle().iterrows():
            tarla_deposu.tarla_sil(int(tarla[TARLA_ID]), tarla[GUNCELLENME])
        for sayfa in [ad for grup in self.uygulama.sidebar.radio for ad in grup.options]:
            with self.subTest(sayfa=sayfa):
                self.sayfayi_ac(sayfa)
                if sayfa != "Karar Kriterleri":
                    self.assertTrue(self.uygulama.info)
                self.assertFalse(self.uygulama.error)
                self.assertEqual(len(self.uygulama.get("plotly_chart")), 1 if sayfa == "Karar Kriterleri" else 0)

    def test_gecersiz_tarla_semasi_okuma_hatasi_gosterir(self):
        with closing(sqlite3.connect(self.tarla_db)) as baglanti, baglanti:
            baglanti.execute("ALTER TABLE tarlalar RENAME TO gecici_tarlalar")
        self.uygulama.run()
        self.assertFalse(self.uygulama.exception)
        self.assertEqual(self.uygulama.error[0].value,
                         "Tarla verileri okunamadı. Veri tabanının yapısını kontrol edin.")

    def test_tarih_secimi_tahmini_bugunden_ayirir_ve_karara_yazar(self):
        tarla_id = tarla_deposu.tarla_ekle(tarla_bilgileri())
        bugun = date(2026, 12, 3)
        tarih = date(2026, 12, 4)
        tahmin = HavaTahmini(tarih, 4.2, 15.5, 37.87, 32.48)
        with (
            patch("services.hava_durumu.bugunun_tarihi", return_value=bugun),
            patch("tarla_yonetimi.bugunun_tarihi", return_value=bugun),
            patch("tarla_yonetimi.yarinin_tahminini_getir", return_value=tahmin) as api,
        ):
            self.sayfayi_ac("Tarla Yönetimi")
            self.arama_alani().set_value("Deneme").run()
            self.dugme("Yarının tahminini al").click().run()
            api.assert_called_once_with(37.87, 32.48)
            self.assertEqual(self.uygulama.session_state["hava_tahminleri"], {tarla_id: tahmin})
            self.assertIn("04.12.2026", self.uygulama.success[-1].value)
            self.assertEqual(self.uygulama.dataframe[0].value[BEKLENEN_YAGIS].iat[0], 0)
            self.sayfayi_ac("Sulama Öncelik Analizi")
            self.assertFalse(self.uygulama.toggle[0].value)
            self.assertEqual(self.uygulama.dataframe[0].value[BEKLENEN_YAGIS].max(), 3)
            self.uygulama.toggle[0].set_value(True).run()
            self.assertEqual(self.uygulama.dataframe[0].value[BEKLENEN_YAGIS].max(), 15.5)
            self.sayfayi_ac("Su Optimizasyonu")
            self.uygulama.toggle[0].set_value(True).run()
            self.dugme("Planı karar geçmişine kaydet").click().run()
            self.assertFalse(self.uygulama.error)
            self.sayfayi_ac("Karar Geçmişi")
            karar = karar_gecmisi.karar_planini_getir(1)
            tarla = next(tarla for tarla in karar if tarla[TARLA_ID] == tarla_id)
            self.assertEqual(tarla[PLAN_TARIHI], "2026-12-04")
            self.assertEqual(tarla[HAVA_VERISI], "Open-Meteo (04.12.2026)")

    def test_karar_ayarlari_tum_ekranlara_ve_gecmise_yansir(self):
        self.sayfayi_ac("Karar Kriterleri")
        self.assertEqual(self.secim("Karar profili").options, [*PROFILLER, OZEL_PROFIL])
        self.secim("Karar profili").set_value(OZEL_PROFIL).run()
        for alan, deger in zip(self.uygulama.number_input[2:], (0, 0, 0, 25)):
            alan.set_value(float(deger))
        self.uygulama.number_input[0].set_value(800.0)
        self.uygulama.checkbox[0].check().run()
        self.uygulama.number_input[1].set_value(1000.0)
        self.dugme("Karar ayarlarını uygula").click().run()
        self.assertFalse(self.uygulama.error)
        self.assertTrue(self.uygulama.success)

        self.sayfayi_ac("Sulama Öncelik Analizi")
        siralama = self.uygulama.dataframe[0].value
        self.assertEqual(siralama["Sıra"].tolist(), [1, 1, 3, 4, 5])
        grafik = json.loads(self.uygulama.get("plotly_chart")[0].proto.spec)
        self.assertEqual(grafik["layout"]["yaxis"]["categoryarray"], siralama[TARLA_ADI].tolist())
        self.assertEqual(grafik["layout"]["yaxis"]["autorange"], "reversed")
        liderler = next(seri for seri in grafik["data"] if seri["name"] == "İlk sırada")
        self.assertEqual(liderler["y"], siralama.loc[siralama["Sıra"].eq(1), TARLA_ADI].tolist())
        self.assertTrue(any(exp.label == "Hesaplama Detayları" for exp in self.uygulama.expander))
        self.assertGreaterEqual(len(self.uygulama.latex), 7)
        self.assertEqual(len(self.uygulama.dataframe), 9)
        self.sayfayi_ac("Genel Bakış")
        self.assertEqual(self.uygulama.metric[1].value, "800 m³")
        acik = self.uygulama.metric[3].value
        self.assertTrue(any(OZEL_PROFIL in eleman.value for eleman in self.uygulama.caption))
        self.sayfayi_ac("Su Optimizasyonu")
        self.assertEqual(self.uygulama.metric[1].value, acik)
        self.assertEqual(self.uygulama.metric[3].value, "1.000 TL")
        self.assertTrue(any(exp.label == "Tarla bazında karar açıklamaları" for exp in self.uygulama.expander))
        self.dugme("Planı karar geçmişine kaydet").click().run()
        self.assertTrue(self.uygulama.success)
        self.sayfayi_ac("Karar Geçmişi")
        self.assertTrue(any(exp.label == "Kaydedilen model parametreleri" for exp in self.uygulama.expander))
        parametreler = karar_gecmisi.karar_parametrelerini_getir(1)
        self.assertEqual(parametreler["profil"], OZEL_PROFIL)
        self.assertEqual(parametreler["agirliklar"][BEKLENEN_YAGIS], 1)
        self.assertEqual(parametreler["butce"], 1000)
        self.assertEqual(parametreler["rezerv"], 800)
        self.assertEqual(self.uygulama.table[0].value["Etkin ağırlık (%)"].tolist(), [0, 0, 0, 100])
        for metin in (date.fromisoformat(parametreler["plan_tarihi"]).strftime("%d.%m.%Y"), "800 m³", "1.000 TL"):
            self.assertTrue(any(metin in eleman.value for eleman in self.uygulama.markdown))
        self.sayfayi_ac("Senaryo Analizi")
        self.assertEqual(self.uygulama.number_input[0].value, 800)
        self.assertEqual(self.uygulama.dataframe[0].value.iloc[-1, 1], "1.000,00")

        self.sayfayi_ac("Karar Kriterleri")
        self.dugme("Varsayılan ayarlara dön").click().run()
        self.assertFalse(self.uygulama.error)
        self.assertEqual(self.secim("Karar profili").value, "Dengeli planlama")
        self.sayfayi_ac("Su Optimizasyonu")
        self.assertEqual(self.uygulama.metric[3].value, "2.054,75 TL")

    def test_gecersiz_ozel_agirliklar_uygulanamaz(self):
        self.sayfayi_ac("Karar Kriterleri")
        self.secim("Karar profili").set_value(OZEL_PROFIL).run()
        for alan in self.uygulama.number_input[2:]:
            alan.set_value(0.0)
        self.uygulama.run()
        self.assertTrue(self.uygulama.error)
        self.assertFalse(any(dugme.label == "Karar ayarlarını uygula" for dugme in self.uygulama.button))
        self.dugme("Varsayılan ayarlara dön").click().run()
        self.assertFalse(self.uygulama.error)
        self.sayfayi_ac("Genel Bakış")
        self.assertEqual(self.uygulama.metric[3].value, "150 m³")

    def test_dort_hazir_profil_ve_karar_ayarlari_kisayolu(self):
        self.uygulama.sidebar.button[0].click().run()
        self.assertEqual(self.uygulama.sidebar.radio[0].value, "Karar Kriterleri")
        for profil, oranlar in PROFILLER.items():
            with self.subTest(profil=profil):
                self.secim("Karar profili").set_value(profil).run()
                self.dugme("Karar ayarlarını uygula").click().run()
                self.assertTrue(self.uygulama.success)
                ayarlar = self.uygulama.session_state["karar_ayarlari"]
                self.assertEqual(ayarlar.profil, profil)
                for gercek, beklenen in zip(ayarlar.agirliklar.values(), oranlar):
                    self.assertAlmostEqual(gercek * 100, beklenen)

    def test_ozel_girdiler_normalize_edilir_ve_sayfalar_arasinda_korunur(self):
        self.sayfayi_ac("Karar Kriterleri")
        self.secim("Karar profili").set_value(OZEL_PROFIL).run()
        for alan, deger in zip(self.uygulama.number_input[2:], (2, 1, 1, 0)):
            alan.set_value(float(deger))
        self.uygulama.number_input[0].set_value(800.0)
        self.uygulama.checkbox[0].check().run()
        self.uygulama.number_input[1].set_value(1000.0)
        self.dugme("Karar ayarlarını uygula").click().run()
        self.assertTrue(self.uygulama.success)
        self.assertEqual(self.uygulama.table[0].value["Etkin ağırlık (%)"].tolist(), [50, 25, 25, 0])

        self.sayfayi_ac("Genel Bakış")
        etiketler = {metrik.label: metrik.value for metrik in self.uygulama.metric}
        self.assertEqual(etiketler["Tahmini toplam sulama maliyeti"], "1.000 TL")
        self.assertEqual(etiketler["Mevcut su rezervi"], "800 m³")
        self.assertIn("İhtiyaç karşılama oranı", etiketler)
        self.assertTrue(any("Bugünün planı" in eleman.value for eleman in self.uygulama.caption))
        self.assertTrue(any("En yüksek öncelikli tarla" in eleman.value for eleman in self.uygulama.markdown))

        self.sayfayi_ac("Su Optimizasyonu")
        etiketler = {metrik.label: metrik.value for metrik in self.uygulama.metric}
        self.assertEqual(etiketler["Tahmini maliyet"], "1.000 TL")
        self.assertEqual(etiketler["Kalan bütçe"], "0 TL")
        self.assertEqual(etiketler["Bütçe kullanım oranı"], "%100")
        self.secim("Açıklamasını görmek için tarla seç").set_value("Kuzey Parseli").run()
        self.assertTrue(any("Nem açığı" in eleman.value and "Son sulamadan" in eleman.value
                            for eleman in self.uygulama.markdown))

        self.sayfayi_ac("Senaryo Analizi")
        self.uygulama.number_input[0].set_value(200.0)
        self.uygulama.number_input[1].set_value(20.0).run()
        self.assertEqual(
            self.uygulama.dataframe[0].value.iloc[:4, 2].tolist(),
            ["200", "1.260", "200", "1.060"],
        )
        self.assertEqual(self.uygulama.dataframe[0].value.iloc[-1, 1], "1.000,00")

        self.sayfayi_ac("Karar Kriterleri")
        self.assertEqual([alan.value for alan in self.uygulama.number_input], [800, 1000, 2, 1, 1, 0])
        self.dugme("Varsayılan ayarlara dön").click().run()
        self.assertEqual([alan.value for alan in self.uygulama.number_input], [900, 0, 45, 25, 20, 10])
        self.assertFalse(self.uygulama.checkbox[0].value)
