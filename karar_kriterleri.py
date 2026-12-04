from dataclasses import dataclass, field

import pandas as pd
import plotly.express as px
import streamlit as st

from arayuz import ORMAN, grafik_goster
from models.optimizasyon import kaynaklari_dogrula
from models.topsis import OLCUTLER, agirliklari_normalize_et
from utils.bicimlendirme import sayiyi_bicimlendir, tabloyu_bicimlendir

PROFILLER = {
    "Dengeli planlama": (45, 25, 20, 10),
    "Kuraklık odaklı planlama": (65, 15, 15, 5),
    "Ürün hassasiyeti odaklı": (25, 20, 45, 10),
    "Yağış odaklı planlama": (25, 15, 15, 45),
}
VARSAYILAN_PROFIL = next(iter(PROFILLER))
OZEL_PROFIL = "Özel ağırlıklar"
PROFIL_ACIKLAMALARI = {
    "Dengeli planlama": "Nem açığına öncelik verir, geçen süreyi ve ürün hassasiyetini de dikkate alır.",
    "Kuraklık odaklı planlama": "Nem açığını ölçütler arasında en belirleyici girdi olarak kullanır.",
    "Ürün hassasiyeti odaklı": "Su stresine hassas ürünlerin öncelik puanına daha fazla ağırlık verir.",
    "Yağış odaklı planlama": "Beklenen yağışı daha belirleyici kabul eder ve az yağış beklenen tarlalara öncelik verir.",
    OZEL_PROFIL: "Dört ölçüt için kendi ağırlıklarını gir. Etkin yüzdeler otomatik hesaplanır.",
}


@dataclass
class KararAyarlari:
    profil: str = VARSAYILAN_PROFIL
    agirliklar: dict = field(default_factory=agirliklari_normalize_et)
    rezerv: float = 900.0
    butce: float | None = None
    girilen_agirliklar: dict | None = None


def etkin_ayarlari_getir():
    return st.session_state.setdefault("karar_ayarlari", KararAyarlari())


def _ayarlari_sifirla():
    st.session_state["karar_ayarlari"] = KararAyarlari()
    st.session_state["kriter_profil_secimi"] = VARSAYILAN_PROFIL
    st.session_state.pop("kriter_taslak_tercihler", None)
    st.session_state["kriter_form_surumu"] = st.session_state.get("kriter_form_surumu", 0) + 1


def agirlik_tablosu(agirliklar):
    return [
        {
            "Ölçüt": ad,
            "Etkin ağırlık (%)": agirliklar[ad] * 100,
            "Önceliği artıran değer": "Yüksek" if yuksek else "Düşük",
        }
        for ad, (_, yuksek) in OLCUTLER.items()
    ]


def karar_kriterlerini_goster(ayarlar):
    etkin_alan = st.container(border=True, key="agro-active-settings")
    st.subheader("Taslak karar ayarları")
    st.caption("Diğer sayfalara aktarmak için **Karar ayarlarını uygula** düğmesine basın.")
    st.caption("Ağırlıklar ders projesi için kullanılan varsayımsal karar verici tercihleridir.")
    profil = st.selectbox(
        "Karar profili", [*PROFILLER, OZEL_PROFIL],
        index=[*PROFILLER, OZEL_PROFIL].index(ayarlar.profil), key="kriter_profil_secimi",
    )
    st.caption(PROFIL_ACIKLAMALARI[profil])
    surum = st.session_state.get("kriter_form_surumu", 0)
    taslak = st.session_state.get("kriter_taslak_tercihler", {})
    with st.container(border=True, key="agro-resource-settings"):
        st.subheader("Kaynak Kısıtları")
        su_alani, butce_alani = st.columns(2)
        rezerv = su_alani.number_input(
            "Mevcut su rezervi (m³)", value=taslak.get("rezerv", ayarlar.rezerv), min_value=0.0,
            key=f"kriter_rezerv_{surum}",
        )
        butce_etkin = butce_alani.checkbox(
            "Günlük bütçe kısıtını etkinleştir", value=taslak.get("butce_etkin", ayarlar.butce is not None),
            key=f"kriter_butce_etkin_{surum}",
        )
        butce = butce_alani.number_input(
            "Günlük sulama bütçesi (TL)", value=taslak.get("butce", ayarlar.butce or 0.0),
            min_value=0.0, disabled=not butce_etkin, key=f"kriter_butce_{surum}",
        )
    st.session_state["kriter_taslak_tercihler"] = dict(rezerv=rezerv, butce_etkin=butce_etkin, butce=butce)

    onceki_girdiler = getattr(ayarlar, "girilen_agirliklar", None)
    ozel_girdiler = onceki_girdiler or {ad: ayarlar.agirliklar[ad] * 100 for ad in OLCUTLER}
    varsayilanlar = PROFILLER.get(profil, [ozel_girdiler[ad] for ad in OLCUTLER])
    agirliklar = {}
    with st.container(border=True, key="agro-weight-settings"):
        st.subheader("Ham kriter ağırlıkları")
        sutunlar = st.columns(len(OLCUTLER), gap="small")
        for (ad, deger), sutun in zip(zip(OLCUTLER, varsayilanlar), sutunlar):
            agirliklar[ad] = sutun.number_input(
                f"{ad} ağırlığı", value=float(deger), step=1.0, disabled=profil != OZEL_PROFIL,
                key=f"agirlik_{surum}_{profil}_{ad}",
            )
        st.caption(f"Ham ağırlık toplamı {sayiyi_bicimlendir(sum(agirliklar.values()))}")
    try:
        normalize = agirliklari_normalize_et(agirliklar)
        kaynaklari_dogrula(rezerv, butce if butce_etkin else None)
    except ValueError as hata:
        st.error(str(hata))
        normalize = None
    uygula, sifirla = st.columns(2)
    if normalize is not None:
        if uygula.button("Karar ayarlarını uygula", type="primary", icon=":material/check:", width="stretch"):
            ayarlar = KararAyarlari(
                profil=profil, agirliklar=normalize, rezerv=rezerv,
                butce=butce if butce_etkin else None,
                girilen_agirliklar=agirliklar if profil == OZEL_PROFIL else onceki_girdiler,
            )
            st.session_state["karar_ayarlari"] = ayarlar
            st.success("Karar ayarları uygulandı.")
    sifirla.button("Varsayılan ayarlara dön", on_click=_ayarlari_sifirla, icon=":material/restart_alt:", width="stretch")
    if normalize is not None:
        st.subheader("Normalize edilmiş taslak ağırlıklar")
        st.caption("Toplam %100")
        tablo = agirlik_tablosu(normalize)
        grafik_goster(px.bar(
            pd.DataFrame(tablo), x="Etkin ağırlık (%)", y="Ölçüt", orientation="h",
            range_x=[0, 100], color_discrete_sequence=[ORMAN],
        ), yatay=True, yukseklik=245)
        st.table(tabloyu_bicimlendir(tablo))

    butce_metni = "kapalı" if ayarlar.butce is None else f"{sayiyi_bicimlendir(ayarlar.butce)} TL"
    with etkin_alan:
        st.subheader("Etkin karar ayarları")
        st.write(f"**{ayarlar.profil}** · Rezerv {sayiyi_bicimlendir(ayarlar.rezerv)} m³ · Bütçe {butce_metni}")
        yuzdeler = [f"{ad} %{sayiyi_bicimlendir(oran * 100)}" for ad, oran in ayarlar.agirliklar.items()]
        st.caption(" · ".join(yuzdeler))
