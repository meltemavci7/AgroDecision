from pathlib import Path

import plotly.express as px
import streamlit as st

ORMAN = "#174D36"
ADACAYI = "#83A98C"
BEYAZ = "#FFFFFF"
SU = "#3987B8"
UYARI = "#D99A42"
KRITIK = "#C45B51"
METIN = "#24352C"
CIZGI = "#D5E0D6"
GRAFIK_RENKLERI = [ORMAN, SU, ADACAYI, UYARI, KRITIK]
VARLIKLAR = Path(__file__).resolve().parent / "assets"

MENU = {
    "Yönetim": ("dashboard", ("Genel Bakış", "Tarla Yönetimi", "Karar Kriterleri")),
    "Karar Destek": ("analytics", ("Sulama Öncelik Analizi", "Su Optimizasyonu", "Senaryo Analizi", "Duyarlılık Analizi")),
    "Raporlama": ("description", ("Karar Geçmişi",)),
}
TAHSIS_RENKLERI = {
    "İhtiyacın tamamı karşılandı": ("#E6F0E5", ORMAN),
    "İhtiyaç kısmen karşılandı": ("#F9E6CB", "#68420E"),
    "Su ayrılamadı": ("#F7DFDC", "#822F2A"),
    "İhtiyaç yok": ("#E8EFEB", METIN),
}


def _menu_secimini_sakla(anahtar):
    secim = st.session_state[anahtar]
    if secim:
        st.session_state["ana_menu_bolumu"] = secim


def karar_kriterlerine_git():
    st.session_state["ana_menu_bolumu"] = "Karar Kriterleri"


def sayfayi_hazirla():
    st.set_page_config(page_title="AgroDecision", page_icon=str(VARLIKLAR / "agrodecision.svg"), layout="wide")
    st.html(VARLIKLAR / "arayuz.css")
    secili = st.session_state.setdefault("ana_menu_bolumu", "Genel Bakış")
    with st.sidebar:
        with st.container(key="agro-brand"):
            isaret, marka = st.columns([1, 4], gap="small", vertical_alignment="center")
            isaret.image(str(VARLIKLAR / "agrodecision.svg"), width=40, alt="AgroDecision logosu")
            marka.title("AgroDecision")
            st.caption("Akıllı Tarımsal Karar Destek Sistemi")
        with st.container(key="agro-nav", gap="small"):
            for sira, (grup, (ikon, sayfalar)) in enumerate(MENU.items()):
                anahtar = f"agro_menu_{sira}"
                st.session_state[anahtar] = secili if secili in sayfalar else None
                st.markdown(f":material/{ikon}: **{grup}**")
                st.radio(
                    grup, sayfalar, index=None, label_visibility="collapsed",
                    key=anahtar, on_change=_menu_secimini_sakla, args=(anahtar,),
                )
        st.divider()
        if secili in ("Genel Bakış", *MENU["Karar Destek"][1]):
            st.button("Karar ayarlarını aç", on_click=karar_kriterlerine_git, icon=":material/tune:",
                      key="agro_menu_ayar", width="stretch")
        st.caption("Akademik KDS Prototipi")
    return secili


def gosterge_kartlari(kartlar, anahtar, *, sutun_sayisi=4):
    with st.container(key=anahtar):
        for baslangic in range(0, len(kartlar), sutun_sayisi):
            satir = kartlar[baslangic:baslangic + sutun_sayisi]
            for sutun, (etiket, deger, ikon) in zip(st.columns(len(satir), gap="small"), satir):
                sutun.metric(etiket, deger, icon=f":material/{ikon}:", border=True, height="stretch")


def grafik_goster(figur, *, yukseklik=340, yatay=False, anahtar=None):
    figur.update_layout(
        paper_bgcolor=BEYAZ, plot_bgcolor=BEYAZ, separators=",.",
        font=dict(family="system-ui, Segoe UI, sans-serif", size=13, color=METIN),
        height=yukseklik, margin=dict(t=14, r=14, b=12, l=8, autoexpand=True),
        legend=dict(orientation="h", x=0, xanchor="left", y=-0.22, yanchor="top", title_text=""),
        hoverlabel=dict(bgcolor=BEYAZ, font_color=METIN, bordercolor=CIZGI),
    )
    # Açık seri dolgularının beyaz zeminde de ayırt edilebilmesi için kontur ekleriz.
    figur.update_traces(marker_line_width=1, marker_line_color="#426350", selector=dict(type="bar"))
    figur.update_xaxes(automargin=True, gridcolor=CIZGI, zerolinecolor=CIZGI)
    figur.update_yaxes(automargin=True, gridcolor=CIZGI, zerolinecolor=CIZGI)
    if yatay:
        figur.update_yaxes(title=None, autorange="reversed", showgrid=False)
    return st.plotly_chart(
        figur, theme=None, width="stretch", key=anahtar,
        config={"displayModeBar": False, "responsive": True, "scrollZoom": False},
    )


def tarla_cubuklari(tablo, sutunlar, eksen, renkler, *, anahtar):
    figur = px.bar(
        tablo, x=sutunlar, y="Tarla adı", barmode="group",
        labels={"value": eksen, "variable": "Gösterge"}, color_discrete_sequence=renkler,
    )
    return grafik_goster(figur, yatay=True, yukseklik=min(570, max(310, 43 * len(tablo) + 100)), anahtar=anahtar)


def tahsis_renk_stili(durum):
    arka_plan, metin = TAHSIS_RENKLERI.get(durum, (BEYAZ, METIN))
    return f"background-color: {arka_plan}; color: {metin}; font-weight: 600"
