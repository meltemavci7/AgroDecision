import sqlite3
from datetime import datetime, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from arayuz import (
    ADACAYI, ORMAN, SU, grafik_goster, gosterge_kartlari, karar_kriterlerine_git,
    sayfayi_hazirla, tahsis_renk_stili, tarla_cubuklari,
)
from duyarlilik_analizi import duyarlilik_analizini_goster
from karar_aciklamalari import tahsis_aciklamalarini_goster, topsis_adimlarini_goster
from karar_kriterleri import agirlik_tablosu, etkin_ayarlari_getir, karar_kriterlerini_goster
from models.optimizasyon import (
    AYRILAN_SU,
    BIRIM_MALIYET,
    GUNLUK_IHTIYAC,
    KARSILAMA_ORANI,
    KARSILANMAYAN_IHTIYAC,
    SULAMA_MALIYETI,
    TAHSIS_DURUMU,
    su_dagitimini_hesapla,
)
from models.topsis import OLCUTLER, topsis_detaylarini_hesapla
from services.hava_durumu import bugunun_tarihi
from services.karar_gecmisi import (
    karari_kaydet, karar_parametrelerini_getir, karar_planini_getir, kararlari_listele,
)
from services.tarla_deposu import tarlalari_yukle
from services.tarla_verisi import HAVA_VERISI, PLAN_TARIHI, hava_tahminlerini_uygula
from senaryo_analizi import senaryo_analizini_goster
from tarla_yonetimi import (
    HAVA_TAHMINI_KAYNAGI,
    oturum_tahminlerini_guncelle,
    tarla_yonetimini_goster,
)
from utils.bicimlendirme import (
    gostergeyi_bicimlendir, sayiyi_bicimlendir, su_hacmini_bicimlendir,
    tabloyu_bicimlendir, tarihi_bicimlendir,
)
from utils.csv_aktarimi import excel_csv

def oran_metni(pay, toplam):
    if toplam == 0:
        return "Uygulanamaz"
    return f"%{sayiyi_bicimlendir(100 * pay / toplam)}"


def genel_bakisi_goster(tarlalar, ayarlar):
    toplam_ihtiyac = tarlalar[GUNLUK_IHTIYAC].sum()
    plan = None
    if not tarlalar.empty:
        try:
            plan = su_dagitimini_hesapla(
                tarlalar, ayarlar.rezerv, agirliklar=ayarlar.agirliklar, butce=ayarlar.butce
            )
        except (ValueError, RuntimeError) as hata:
            st.error(str(hata))
    su_acigi = (
        su_hacmini_bicimlendir(plan[KARSILANMAYAN_IHTIYAC].sum()) if plan is not None
        else ("0 m³" if tarlalar.empty else "Hesaplanamadı")
    )
    kartlar = [
        ("Tarla Sayısı", len(tarlalar), "agriculture"),
        ("Mevcut su rezervi", su_hacmini_bicimlendir(ayarlar.rezerv), "water_drop"),
        ("Toplam günlük su ihtiyacı", su_hacmini_bicimlendir(toplam_ihtiyac), "water"),
        ("Günlük Su Açığı", su_acigi, "warning"),
    ]
    gosterge_kartlari(kartlar, "agro-kpi")
    if tarlalar.empty:
        st.info("Grafikleri görmek için Tarla Yönetimi’nden bir tarla ekleyin.")
        return
    if plan is not None:
        ayrilan_su = plan[AYRILAN_SU].sum()
        eksik_tarlalar = plan.loc[plan[KARSILANMAYAN_IHTIYAC].gt(1e-8)]
        liderler = ", ".join(plan.loc[plan["Sıra"].eq(1), "Tarla adı"])
        gosterge_kartlari([
            ("İhtiyaç karşılama oranı", oran_metni(ayrilan_su, toplam_ihtiyac), "donut_large"),
            ("Tam ihtiyacı karşılanamayan tarla", len(eksik_tarlalar), "water_drop"),
            ("Tahmini toplam sulama maliyeti", f"{sayiyi_bicimlendir(plan[SULAMA_MALIYETI].sum())} TL", "payments"),
        ], "agro-kpi-detail", sutun_sayisi=3)
        with st.container(border=True, key="agro-decision"):
            st.subheader("Günlük karar özeti")
            st.write(f"**En yüksek öncelikli tarla** · {liderler}")
            st.write(f"Planlanan tahsis **{su_hacmini_bicimlendir(ayrilan_su)}** · "
                     f"Toplam ihtiyaç **{su_hacmini_bicimlendir(toplam_ihtiyac)}**")
            if toplam_ihtiyac > 0:
                oran = float(ayrilan_su / toplam_ihtiyac)
                st.progress(min(1.0, max(0.0, oran)), text=f"İhtiyaç karşılama oranı {oran_metni(ayrilan_su, toplam_ihtiyac)}")
            if not eksik_tarlalar.empty:
                st.warning(f"{len(eksik_tarlalar)} tarlada su ihtiyacının tamamı karşılanamıyor.", icon=":material/warning:")
                with st.expander("Su açığı kalan tarlalar", icon=":material/water_drop:"):
                    st.dataframe(
                        tabloyu_bicimlendir(
                            eksik_tarlalar[["Tarla adı", AYRILAN_SU, KARSILANMAYAN_IHTIYAC, TAHSIS_DURUMU]]
                        ).map(tahsis_renk_stili, subset=[TAHSIS_DURUMU]),
                        hide_index=True, width="stretch",
                    )

    nem_paneli, su_paneli = st.columns(2)
    with nem_paneli.container(border=True, key="agro-chart-nem"):
        st.subheader("Mevcut ve hedef toprak nemi")
        tarla_cubuklari(
            tarlalar, ["Toprak nemi (%)", "Hedef nem (%)"], "Toprak nemi (%)", [ORMAN, ADACAYI],
            anahtar="genel_nem_grafigi",
        )
    with su_paneli.container(border=True, key="agro-chart-su"):
        st.subheader("Günlük su ihtiyacı ve tahsis")
        su_sutunlari = [GUNLUK_IHTIYAC, AYRILAN_SU] if plan is not None else [GUNLUK_IHTIYAC]
        tarla_cubuklari(
            plan if plan is not None else tarlalar, su_sutunlari, "Su miktarı (m³)", [ADACAYI, SU],
            anahtar="genel_tahsis_grafigi",
        )


def sulama_onceligini_goster(tarlalar, ayarlar):
    st.caption("TOPSIS puanı, mevcut tarlalar arasındaki göreli öncelik skorudur. "
               "Kuraklık olasılığı veya ürün kaybı yüzdesi olarak yorumlanamaz.")
    st.caption("Matrisleri ve formülleri görmek için sıralama tablosunun altındaki **Hesaplama Detayları** bölümünü açın.")

    try:
        detay = topsis_detaylarini_hesapla(tarlalar, ayarlar.agirliklar)
        siralama = detay.siralama
    except ValueError as hata:
        st.warning(str(hata))
        return

    grafik_verisi = siralama.assign(
        Öncelik=siralama["Sıra"].map(lambda sira: "İlk sırada" if sira == 1 else "Diğer tarlalar")
    )
    liderler = ", ".join(siralama.loc[siralama["Sıra"].eq(1), "Tarla adı"])
    st.success(f"İlk sıra · {liderler}", icon=":material/leaderboard:")
    grafik = px.bar(
        grafik_verisi,
        x="TOPSIS puanı",
        y="Tarla adı",
        range_x=[0, 1],
        hover_data={"TOPSIS puanı": ":.3f", "Sıra": True},
        color="Öncelik", color_discrete_map={"İlk sırada": ORMAN, "Diğer tarlalar": ADACAYI},
        orientation="h",
    )
    # Renk serileri eksen sırasını değiştirmesin. Yatay eksen düzeni en üstte ilk kategoriyi gösterir.
    grafik.update_yaxes(type="category", categoryorder="array", categoryarray=siralama["Tarla adı"].tolist())
    grafik_goster(grafik, yatay=True, yukseklik=min(540, max(300, 37 * len(siralama) + 100)))

    st.subheader("Tarla sıralaması")
    sutunlar = ["Sıra", "Tarla adı", "Ürün türü", "TOPSIS puanı", *OLCUTLER]
    if HAVA_VERISI in siralama:
        sutunlar.append(HAVA_VERISI)
    st.dataframe(
        tabloyu_bicimlendir(siralama[sutunlar]),
        column_config={
            "Tarla adı": st.column_config.TextColumn(pinned=True),
            "TOPSIS puanı": st.column_config.ProgressColumn(min_value=0, max_value=1, format="%.3f"),
        },
        hide_index=True,
        width="stretch",
    )
    with st.container(border=True):
        st.subheader("TOPSIS hesap adımları")
        topsis_adimlarini_goster(detay)


def su_optimizasyonunu_goster(tarlalar, ayarlar):
    try:
        plan = su_dagitimini_hesapla(
            tarlalar, ayarlar.rezerv, agirliklar=ayarlar.agirliklar, butce=ayarlar.butce
        )
    except (ValueError, RuntimeError) as hata:
        st.error(str(hata))
        return

    st.caption("Bir tarlanın sonucunu incelemek için tablonun altındaki **Tarla bazında karar açıklamaları** bölümünü açın.")
    dagitilan_su = plan[AYRILAN_SU].sum()
    toplam_ihtiyac = plan[GUNLUK_IHTIYAC].sum()
    maliyet = plan[SULAMA_MALIYETI].sum()
    kartlar = [
        ("Dağıtılan su", su_hacmini_bicimlendir(dagitilan_su), "water_drop"),
        ("Karşılanamayan ihtiyaç", su_hacmini_bicimlendir(plan[KARSILANMAYAN_IHTIYAC].sum()), "warning"),
        ("Kalan rezerv", su_hacmini_bicimlendir(max(0, ayarlar.rezerv - dagitilan_su)), "water"),
        ("Tahmini maliyet", f"{sayiyi_bicimlendir(maliyet)} TL", "payments"),
    ]
    gosterge_kartlari(kartlar, "agro-kpi")
    kaynaklar = [
        ("Mevcut su rezervi", su_hacmini_bicimlendir(ayarlar.rezerv), "water"),
        ("Toplam su ihtiyacı", su_hacmini_bicimlendir(toplam_ihtiyac), "water_drop"),
        ("İhtiyaç karşılama oranı", oran_metni(dagitilan_su, toplam_ihtiyac), "donut_large"),
        ("Amaç fonksiyonu değeri", sayiyi_bicimlendir(plan.attrs["amac_degeri"]), "functions"),
    ]
    gosterge_kartlari(kaynaklar, "agro-kpi-detail")
    if ayarlar.butce is not None:
        gosterge_kartlari([
            ("Günlük sulama bütçesi", f"{sayiyi_bicimlendir(ayarlar.butce)} TL", "account_balance_wallet"),
            ("Kalan bütçe", f"{sayiyi_bicimlendir(max(0, ayarlar.butce - maliyet))} TL", "savings"),
            ("Bütçe kullanım oranı", oran_metni(maliyet, ayarlar.butce), "donut_large"),
        ], "agro-kpi-budget", sutun_sayisi=3)
    st.write(f"**Çözüm durumu** · {plan.attrs['cozum_durumu']}")
    plan_kaydetme_dugmesini_goster("Su Optimizasyonu", plan, ayarlar, ayarlar.rezerv)

    st.subheader("İhtiyaç ve ayrılan su")
    tarla_cubuklari(
        plan, [GUNLUK_IHTIYAC, AYRILAN_SU], "Su miktarı (m³)", [ADACAYI, SU],
        anahtar="optimizasyon_tahsis_grafigi",
    )
    sutunlar = [
        "Tarla adı", "TOPSIS puanı", GUNLUK_IHTIYAC, AYRILAN_SU,
        KARSILANMAYAN_IHTIYAC, BIRIM_MALIYET, SULAMA_MALIYETI,
        KARSILAMA_ORANI, TAHSIS_DURUMU,
    ]
    st.dataframe(
        tabloyu_bicimlendir(plan[sutunlar], bos_metinler={KARSILAMA_ORANI: "Uygulanamaz"})
        .map(tahsis_renk_stili, subset=[TAHSIS_DURUMU]),
        column_config={"Tarla adı": st.column_config.TextColumn(pinned=True)},
        hide_index=True,
        width="stretch",
    )
    tahsis_aciklamalarini_goster(plan)
    with st.expander("Dağıtım nasıl hesaplanır?", icon=":material/functions:"):
        st.markdown(
            "Model, rezerv ve etkinse bütçe sınırları altında TOPSIS puanıyla ağırlıklandırılmış su tahsisini "
            "en üst düzeye çıkarır. Birincil optimum korunarak toplam tahsis ikinci adımda artırılabilir. "
            "İki amaçta da eşit kalan tahsisler arasından HiGHS geçerli bir çözüm seçer."
        )
        st.latex(r"\max Z=\sum_i p_ix_i,\quad \sum_i x_i\le R,\quad 0\le x_i\le d_i")
        st.latex(r"\sum_i c_ix_i\le B\quad\text{(bütçe etkinse)}")
        st.latex(r"\max \sum_i x_i\quad\text{öyle ki}\quad\sum_i p_ix_i=Z^*")


def plan_kaydetme_dugmesini_goster(
    kaynak, plan, ayarlar, su_rezervi, ihtiyac_degisim_yuzdesi=0, *, ek_parametreler=None
):
    if st.button("Planı karar geçmişine kaydet", key=f"karar_kaydet_{kaynak}",
                 type="primary", icon=":material/save:"):
        try:
            karar_id = karari_kaydet(
                kaynak, plan, su_rezervi, ihtiyac_degisim_yuzdesi,
                parametreler={
                    "profil": ayarlar.profil, "agirliklar": ayarlar.agirliklar,
                    "butce_etkin": ayarlar.butce is not None, "butce": ayarlar.butce,
                    **(ek_parametreler or {}),
                },
            )
        except (sqlite3.Error, ValueError):
            st.error("Plan kaydedilemedi. Veritabanı dosyasının erişilebilir olduğunu kontrol et.")
        else:
            st.success(f"Plan, Karar Geçmişi’ne {karar_id} numaralı kayıt olarak eklendi.")


def karar_gecmisini_goster():
    st.caption("Kaydedilen sulama planları • Tarihler Türkiye saatiyle gösterilir.")
    with st.expander("Oturumdaki analizleri CSV indir", icon=":material/download:"):
        for anahtar, etiket, dosya in (
            ("senaryo_csv", "Son senaryo karşılaştırmasını indir", "senaryo_karsilastirmasi.csv"),
            ("duyarlilik_csv", "Son duyarlılık sonuçlarını indir", "duyarlilik_sonuclari.csv"),
        ):
            veri = st.session_state.get(anahtar)
            if veri is not None:
                st.download_button(etiket, veri, dosya, "text/csv", key=f"gecmis_{anahtar}",
                                   icon=":material/download:", on_click="ignore")
        if not any(anahtar in st.session_state for anahtar in ("senaryo_csv", "duyarlilik_csv")):
            st.caption("İndirmek için önce Senaryo Analizi veya Duyarlılık Analizi sayfasını açıp sonuç oluşturun.")
    try:
        kararlar = kararlari_listele()
    except sqlite3.Error:
        st.error("Karar geçmişi okunamadı. Veritabanı dosyasına erişimi kontrol et.")
        return

    if not kararlar:
        st.info("Henüz kayıt yok. Su Optimizasyonu veya Senaryo Analizi ekranından bir plan kaydet.")
        return

    tarihler = [datetime.fromisoformat(karar["tarih"]).date() for karar in kararlar]
    with st.container(border=True, key="agro-history-filters"):
        st.subheader("Kayıt filtreleri")
        tarih_alani, tur_alani = st.columns(2)
        aralik = tarih_alani.date_input(
            "Kayıt tarihi aralığı", (min(tarihler), max(tarihler)), format="DD.MM.YYYY",
        )
        turler = tur_alani.multiselect(
            "Plan türüne göre filtrele", sorted({karar["kaynak"] for karar in kararlar}),
            placeholder="Tüm plan türleri",
        )
    if not isinstance(aralik, (tuple, list)) or len(aralik) != 2:
        st.info("Filtrelemek için başlangıç ve bitiş gününü seçin.")
        return
    ilk_gun, son_gun = aralik
    kararlar = [karar for karar, gun in zip(kararlar, tarihler)
                if ilk_gun <= gun <= son_gun and (not turler or karar["kaynak"] in turler)]
    if not kararlar:
        st.info("Bu tarih ve plan türü filtrelerine uyan karar kaydı yok.")
        return

    ozet = [
        {
            "Kayıt no": karar["id"],
            "Tarih ve saat": tarihi_bicimlendir(karar["tarih"], saat=True),
            "Plan türü": karar["kaynak"],
            "Su rezervi (m³)": karar["su_rezervi"],
            "İhtiyaç değişimi (%)": karar["ihtiyac_degisim_yuzdesi"],
            AYRILAN_SU: karar["ayrilan_su"],
            KARSILANMAYAN_IHTIYAC: karar["karsilanamayan_ihtiyac"],
            SULAMA_MALIYETI: karar["maliyet"],
        }
        for karar in kararlar
    ]
    st.subheader("Kaydedilen planlar")
    st.dataframe(
        tabloyu_bicimlendir(ozet),
        column_config={"Kayıt no": st.column_config.NumberColumn(pinned=True)},
        hide_index=True,
        width="stretch",
    )
    karar_id = st.selectbox(
        "Tarla dağılımını görmek için kayıt numarasını seç",
        [karar["id"] for karar in kararlar],
    )
    st.caption("Ağırlık, bütçe ve tarih bilgileri için dağılım tablosunun altındaki **Kaydedilen model parametreleri** bölümünü açın.")

    try:
        plan = karar_planini_getir(karar_id)
        parametreler = karar_parametrelerini_getir(karar_id)
    except (sqlite3.Error, ValueError):
        st.error("Kaydedilen tarla dağılımı okunamadı.")
        return

    secili_kayit = next(satir for satir in ozet if satir["Kayıt no"] == karar_id)
    with st.container(border=True, key="agro-decision"):
        st.subheader(f"Karar no {karar_id} · {secili_kayit['Plan türü']}")
        st.caption(f"Kayıt tarihi {secili_kayit['Tarih ve saat']}")
        st.write(f"**Rezerv** {su_hacmini_bicimlendir(secili_kayit['Su rezervi (m³)'])} · "
                 f"**Ayrılan su** {su_hacmini_bicimlendir(secili_kayit[AYRILAN_SU])} · "
                 f"**Açık** {su_hacmini_bicimlendir(secili_kayit[KARSILANMAYAN_IHTIYAC])} · "
                 f"**Maliyet** {sayiyi_bicimlendir(secili_kayit[SULAMA_MALIYETI])} TL")
    baslik, indirme = st.columns([3, 2], vertical_alignment="center")
    baslik.subheader("Kaydedilen tarla dağılımı")
    indirme.download_button(
        "Tarla dağılımını CSV indir", excel_csv(pd.DataFrame(plan)), f"karar_{karar_id}_tarla_dagilimi.csv", "text/csv",
        icon=":material/download:", on_click="ignore",
    )
    if any((tarla.get(HAVA_VERISI) or "").startswith("Open-Meteo") for tarla in plan):
        st.caption(HAVA_TAHMINI_KAYNAGI)
    st.dataframe(
        tabloyu_bicimlendir(plan, bos_metinler={KARSILAMA_ORANI: "Uygulanamaz"}),
        column_config={"Tarla adı": st.column_config.TextColumn(pinned=True)},
        hide_index=True,
        width="stretch",
    )
    with st.expander("Kaydedilen model parametreleri", icon=":material/tune:"):
        if parametreler is None:
            st.info("Kriter ağırlıkları, karar profili, bütçe ayarı, model sürümü ve TOPSIS girdileri kayıtlı değil.")
            if not any(tarla.get(PLAN_TARIHI) for tarla in plan):
                st.caption("Plan tarihi kayıtlı değil.")
        else:
            butce = parametreler["butce"]
            st.write(f"Profil **{parametreler['profil']}** · Model **{parametreler['model_surumu']}**")
            st.write(f"Plan tarihi **{tarihi_bicimlendir(parametreler['plan_tarihi'])}** · "
                     f"Rezerv **{su_hacmini_bicimlendir(parametreler['rezerv'])}**")
            st.write("Bütçe kısıtı kapalı." if butce is None else
                     f"Bütçe kısıtı etkin · **{sayiyi_bicimlendir(butce)} TL**")
            if "senaryo_adi" in parametreler:
                st.write(f"Senaryo **{parametreler['senaryo_adi']}**")
                degisiklikler = parametreler["senaryo_degisiklikleri"]
                st.table([
                    {"Senaryo parametresi": ad, "Değer": gostergeyi_bicimlendir(ad, deger, bos_metin="Kapalı")}
                    for ad, deger in degisiklikler.items() if not isinstance(deger, dict)
                ])
                st.write(f"Temel karar profili **{parametreler['temel_profil']}**")
            st.table(tabloyu_bicimlendir(agirlik_tablosu(parametreler["agirliklar"])))
            st.caption("Hesaplamada kullanılan kayıtlı tarla girdileri")
            st.dataframe(tabloyu_bicimlendir(parametreler["girdiler"]), hide_index=True, width="stretch")


def _plan_tarihi_secimini_sakla():
    st.session_state["yarin_plani_secili"] = st.session_state["yarin_plani_anahtari"]


def plan_verisini_hazirla(tarlalar, tahminler):
    bugun = bugunun_tarihi()
    plan_tarihi = bugun
    if not tahminler:
        st.session_state["yarin_plani_secili"] = False
    else:
        # Menü değişiminde Streamlit geçici bileşeni temizlese de plan seçimi oturumda kalır.
        st.session_state["yarin_plani_anahtari"] = st.session_state.get("yarin_plani_secili", False)
    if tahminler and st.toggle(
        "Yarın için tahminli planı hesapla",
        help="Kapalıyken bugünün planı kayıtlı tarla değerleriyle hesaplanır.",
        key="yarin_plani_anahtari",
        on_change=_plan_tarihi_secimini_sakla,
    ):
        plan_tarihi = bugun + timedelta(days=1)
        tarlalar = hava_tahminlerini_uygula(tarlalar, tahminler, plan_tarihi)
        st.caption(
            f"Yarın planı · {plan_tarihi:%d.%m.%Y} · {len(tahminler)} / {len(tarlalar)} tarla için tahmin. "
            "Diğer tarlalarda kayıtlı hava değerleri ve tüm tarlalarda kayıtlı sulama girdileri kullanılır."
        )
        st.caption(HAVA_TAHMINI_KAYNAGI)
    else:
        st.caption(f"Bugünün planı · {bugun:%d.%m.%Y} · Kayıtlı tarla değerleri")
    return tarlalar.assign(**{PLAN_TARIHI: plan_tarihi.isoformat()})


def uygulamayi_calistir():
    bolum = sayfayi_hazirla()
    if bolum == "Genel Bakış":
        baslik_alani, ayar_alani = st.columns([3, 1], vertical_alignment="center")
        baslik_alani.title(bolum)
        ayar_alani.button("Karar ayarlarını aç", key="agro_baslik_ayar", icon=":material/tune:",
                         on_click=karar_kriterlerine_git, width="stretch")
        st.caption("Sentetik örnekler eğitim amaçlıdır. Saha uygulamasında uzman doğrulaması gerekir.")
    else:
        st.title(bolum)

    if bolum == "Karar Geçmişi":
        karar_gecmisini_goster()
        return
    ayarlar = etkin_ayarlari_getir()
    if bolum == "Karar Kriterleri":
        karar_kriterlerini_goster(ayarlar)
        return

    try:
        tarlalar = tarlalari_yukle()
    except pd.errors.DatabaseError:
        st.error("Tarla verileri okunamadı. Veri tabanının yapısını kontrol edin.")
        return
    except (OSError, ValueError, sqlite3.Error, RuntimeError) as hata:
        st.error(f"Tarla verileri açılamadı. {hata}")
        return

    tahminler = oturum_tahminlerini_guncelle(tarlalar)
    if bolum == "Tarla Yönetimi":
        tarla_yonetimini_goster(tarlalar, tahminler)
        return
    if tarlalar.empty and bolum != "Genel Bakış":
        st.info("Analiz yapmak için Tarla Yönetimi’nden en az bir tarla ekleyin.")
        return

    tarlalar = plan_verisini_hazirla(tarlalar, tahminler)
    butce_metni = "kapalı" if ayarlar.butce is None else f"{sayiyi_bicimlendir(ayarlar.butce)} TL"
    st.caption(f"Karar profili {ayarlar.profil} · Bütçe kısıtı {butce_metni}")
    if bolum == "Genel Bakış":
        genel_bakisi_goster(tarlalar, ayarlar)
    elif bolum == "Sulama Öncelik Analizi":
        sulama_onceligini_goster(tarlalar, ayarlar)
    elif bolum == "Su Optimizasyonu":
        su_optimizasyonunu_goster(tarlalar, ayarlar)
    elif bolum == "Duyarlılık Analizi":
        duyarlilik_analizini_goster(tarlalar, ayarlar)
    else:
        senaryo_analizini_goster(tarlalar, ayarlar, plan_kaydetme_dugmesini_goster)


if __name__ == "__main__":
    uygulamayi_calistir()
