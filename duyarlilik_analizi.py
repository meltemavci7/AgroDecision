import math
from dataclasses import replace

import plotly.express as px
import streamlit as st

from arayuz import GRAFIK_RENKLERI, METIN, ORMAN, SU, grafik_goster
from models.analiz import (
    ADIM, AMAC, BIRINCI, KALAN_REZERV, PUAN, agirlik_duyarliligi, kaynak_duyarliligi,
    ornekleme_degerleri, plan_ozeti,
)
from models.optimizasyon import (
    AYRILAN_SU, KARSILAMA_ORANI, KARSILANMAYAN_IHTIYAC, SULAMA_MALIYETI,
)
from models.senaryo import NORMAL, SenaryoAyarlari, senaryo_planini_hesapla
from models.topsis import OLCUTLER
from services.tarla_verisi import PLAN_TARIHI, TARLA_ADI
from utils.bicimlendirme import sayiyi_bicimlendir, tabloyu_bicimlendir
from utils.csv_aktarimi import excel_csv

ANALIZLER = ("Su rezervi", "Günlük bütçe", "TOPSIS kriter ağırlığı", "Birim sulama maliyeti")


def _araligi_gir(tur, birim, alt, ust, en_az, en_cok):
    sol, orta, sag = st.columns(3)
    alt = sol.number_input(f"Alt sınır ({birim})", min_value=en_az, max_value=en_cok,
                           value=alt, key=f"duyarlilik_alt_{tur}")
    ust = orta.number_input(f"Üst sınır ({birim})", min_value=en_az, max_value=en_cok,
                            value=ust, key=f"duyarlilik_ust_{tur}")
    adim = sag.number_input("Adım sayısı", min_value=2, max_value=31, value=11, key=f"duyarlilik_adim_{tur}")
    return ornekleme_degerleri(alt, ust, adim)


def _agirlik_sonuclarini_goster(tarlalar, temel, temel_plan):
    olcut = st.selectbox("Değiştirilecek kriter", list(OLCUTLER))
    st.caption("Diğer kriterlerin oranları korunur. Hepsi sıfırsa kalan ağırlık aralarında eşit paylaşılır.")
    degerler = _araligi_gir("agirlik", "%", 0.0, 100.0, 0.0, 100.0)
    tablo, liderler = agirlik_duyarliligi(tarlalar, temel, olcut, degerler)
    baslik = f"{olcut} ağırlığı (%)"
    grafik = px.line(
        tablo.sort_values(ADIM), x=ADIM, y=PUAN, color=TARLA_ADI, line_dash=TARLA_ADI, symbol=TARLA_ADI,
        labels={ADIM: baslik}, hover_data=["Sıra", BIRINCI], color_discrete_sequence=GRAFIK_RENKLERI,
    )
    temel_deger = 100 * temel.agirliklar[olcut]
    grafik.add_vline(x=temel_deger, line_dash="dash", line_color=ORMAN,
                     annotation_text=f"Temel %{sayiyi_bicimlendir(temel_deger)}")
    grafik.add_scatter(
        x=[temel_deger] * len(temel_plan), y=temel_plan[PUAN], text=temel_plan[TARLA_ADI],
        name="Temel plan", mode="markers", marker=dict(symbol="diamond", size=10, color=METIN),
        hovertemplate="%{text}<br>Temel puan %{y:.6f}<extra></extra>",
    )
    st.subheader("Tarla puanları ve temel ağırlık")
    grafik_goster(grafik, yukseklik=380)
    gecisler = []
    for onceki, sonraki in zip(liderler, liderler[1:]):
        if set(onceki["Liderler"]) != set(sonraki["Liderler"]):
            gecisler.append({
                "Önceki adım (%)": onceki[ADIM], "Sonraki adım (%)": sonraki[ADIM],
                "Önceki ilk sıra": onceki[BIRINCI], "Sonraki ilk sıra": sonraki[BIRINCI],
            })
    if gecisler:
        st.subheader("İlk sıranın değiştiği örnek aralıkları")
        st.dataframe(tabloyu_bicimlendir(gecisler), hide_index=True, width="stretch")
        st.caption("Bu aralıklar örneklerden elde edilir. Kesin eşik için daha sık örnekleme gerekir.")
    else:
        st.write(f"İncelenen adımlarda ilk sıra değişmedi · {liderler[0][BIRINCI]}")
    st.caption("Aynı sırayı paylaşan tarlalar birlikte listelenir. Ağırlık değişince puanları kendi adımı içinde yorumlayın.")
    return tablo.rename(columns={ADIM: baslik})


def _kaynak_yorumu(tur, tablo, temel, temel_ozet, tarlalar):
    if tur == "Günlük bütçe":
        butcesiz = temel_ozet if temel.butce is None else plan_ozeti(
            senaryo_planini_hesapla(tarlalar, replace(temel, butce=None)), replace(temel, butce=None)
        )
        hedef = butcesiz[AYRILAN_SU]
        dusuk = tablo[tablo[AYRILAN_SU] < hedef - 1e-8]
        if not dusuk.empty:
            st.write(f"{len(dusuk)} adımda, bütçesiz plana göre daha az su ayrıldı.")
        ulasan = tablo[tablo[AYRILAN_SU] >= hedef - 1e-8]
        if not ulasan.empty:
            st.write(f"Bütçesiz tahsise ulaşan ilk örnek bütçe {sayiyi_bicimlendir(ulasan[ADIM].iat[0])} TL.")
        son = tablo[AYRILAN_SU].iat[-1]
        farkli = tablo.index[(tablo[AYRILAN_SU] - son).abs() > 1e-8]
        baslangic = farkli[-1] + 1 if len(farkli) else 0
        if baslangic < len(tablo) - 1:
            st.write(f"{sayiyi_bicimlendir(tablo[ADIM].iat[baslangic])} TL’den son örneğe kadar tahsis aynı kaldı. "
                     "Bu sonuç seçilen aralık ve adımlar için geçerlidir.")
    elif tur == "Birim sulama maliyeti" and temel.butce is None:
        st.write("Bütçe kapalıyken birim maliyet değişimi TOPSIS sırasını, tahsisi veya amaç değerini değiştirmez.")
    else:
        ilk, son = tablo.iloc[0], tablo.iloc[-1]
        st.write(
            f"İlk ve son adımda açık sırasıyla {sayiyi_bicimlendir(ilk[KARSILANMAYAN_IHTIYAC])} ve "
            f"{sayiyi_bicimlendir(son[KARSILANMAYAN_IHTIYAC])} m³. Tahsis "
            f"{sayiyi_bicimlendir(ilk[AYRILAN_SU])} m³’ten {sayiyi_bicimlendir(son[AYRILAN_SU])} m³’e ulaştı."
        )


def _kaynak_sonuclarini_goster(tarlalar, temel, temel_plan, tur):
    temel_ozet = plan_ozeti(temel_plan, temel)
    if tur == "Su rezervi":
        alan, birim, isaret = "rezerv", "m³", temel.rezerv
        varsayilan_ust = max(100.0, temel.rezerv * 1.5)
        degerler = _araligi_gir(alan, birim, 0.0, varsayilan_ust, 0.0, max(1e6, varsayilan_ust))
        gostergeler = [AYRILAN_SU, KARSILANMAYAN_IHTIYAC, KARSILAMA_ORANI, SULAMA_MALIYETI, AMAC]
    elif tur == "Günlük bütçe":
        alan, birim, isaret = "butce", "TL", temel.butce
        varsayilan_ust = max(100.0, (isaret or temel_ozet[SULAMA_MALIYETI]) * 1.5)
        if isaret is None:
            st.caption("Temel planda bütçe kapalı. Her örnek adım geçici bir bütçe sınırı uygular.")
        degerler = _araligi_gir(alan, birim, 0.0, varsayilan_ust, 0.0, max(1e7, varsayilan_ust))
        gostergeler = [AYRILAN_SU, KALAN_REZERV, KARSILANMAYAN_IHTIYAC, SULAMA_MALIYETI]
    else:
        alan, birim, isaret = "maliyet_yuzdesi", "%", 0
        degerler = _araligi_gir(alan, birim, -30.0, 50.0, -100.0, 300.0)
        gostergeler = [SULAMA_MALIYETI, AYRILAN_SU, KALAN_REZERV, KARSILAMA_ORANI, AMAC]

    tablo = kaynak_duyarliligi(tarlalar, temel, alan, degerler)
    gosterge = st.selectbox("Grafikte gösterilecek sonuç", gostergeler)
    baslik = f"İncelenen {tur.lower()} ({birim})"
    grafik = px.line(tablo, x=ADIM, y=gosterge, markers=True,
                     labels={ADIM: baslik}, color_discrete_sequence=[SU])
    referans = temel_ozet[gosterge]
    if referans is not None and math.isfinite(referans):
        if isaret is None:
            grafik.add_hline(y=referans, line_dash="dash", annotation_text="Bütçesiz temel plan")
        else:
            grafik.add_scatter(x=[isaret], y=[referans], name="Temel plan", mode="markers",
                               marker=dict(symbol="diamond", size=12, color=ORMAN))
    st.subheader("Seçilen girdinin etkisi")
    grafik_goster(grafik, yukseklik=375)
    _kaynak_yorumu(tur, tablo, temel, temel_ozet, tarlalar)
    return tablo.rename(columns={ADIM: baslik})


def duyarlilik_analizini_goster(tarlalar, ayarlar):
    st.caption("Her adımda yalnızca seçtiğiniz girdi değişir. Diğer değerler temel plandan alınır.")
    with st.container(border=True, key="agro-sensitivity-controls"):
        st.subheader("Analiz parametreleri")
        tur = st.selectbox("Duyarlılık analizi türü", ANALIZLER)
        st.caption("Aralığı ve adım sayısını aşağıda değiştir. Sonuçlar otomatik güncellenir.")
    temel = SenaryoAyarlari(NORMAL, ayarlar.rezerv, ayarlar.butce, ayarlar.agirliklar)
    try:
        temel_plan = senaryo_planini_hesapla(tarlalar, temel)
        if tur == "TOPSIS kriter ağırlığı":
            tablo = _agirlik_sonuclarini_goster(tarlalar, temel, temel_plan)
        else:
            tablo = _kaynak_sonuclarini_goster(tarlalar, temel, temel_plan, tur)
    except (ValueError, RuntimeError) as hata:
        st.error(str(hata))
        return
    st.subheader("Duyarlılık sonuçları")
    st.dataframe(
        tabloyu_bicimlendir(tablo, bos_metinler={KARSILAMA_ORANI: "Uygulanamaz"}),
        hide_index=True, width="stretch",
    )
    csv_tablo = tablo.assign(**{PLAN_TARIHI: tarlalar[PLAN_TARIHI].iat[0]})
    veri = excel_csv(csv_tablo)
    st.session_state["duyarlilik_csv"] = veri
    st.download_button("Duyarlılık sonuçlarını CSV indir", veri, "duyarlilik_sonuclari.csv", "text/csv",
                       icon=":material/download:", on_click="ignore")
