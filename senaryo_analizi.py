from dataclasses import replace

import pandas as pd
import plotly.express as px
import streamlit as st

from arayuz import ADACAYI, GRAFIK_RENKLERI, ORMAN, SU, UYARI, grafik_goster, gosterge_kartlari, tarla_cubuklari
from karar_kriterleri import agirlik_tablosu
from models.analiz import BIRINCI, BUTCE, KALAN_REZERV, gosterge_farki, plan_ozeti
from models.optimizasyon import AYRILAN_SU, GUNLUK_IHTIYAC, KARSILANMAYAN_IHTIYAC, SULAMA_MALIYETI
from models.senaryo import (
    BUTCE_KISINTISI, HAZIR_SENARYOLAR, NORMAL, OZEL_SENARYO, SenaryoAyarlari,
    hazir_senaryo_olustur, senaryo_planini_hesapla,
)
from models.topsis import OLCUTLER, agirliklari_normalize_et
from services.tarla_verisi import PLAN_TARIHI, TARLA_ADI
from utils.bicimlendirme import (
    gostergeyi_bicimlendir, sayiyi_bicimlendir, su_hacmini_bicimlendir, tabloyu_bicimlendir,
)
from utils.csv_aktarimi import excel_csv


def _ozel_senaryo_girdileri(temel):
    rezerv_alani, ihtiyac_alani = st.columns(2)
    rezerv = rezerv_alani.number_input(
        "Senaryo su rezervi (m³)", min_value=0.0, value=temel.rezerv, step=50.0
    )
    ihtiyac = ihtiyac_alani.number_input(
        "Günlük su ihtiyacı değişimi (%)", min_value=-100.0, value=0.0, step=5.0
    )
    with st.expander("Diğer senaryo ayarları · Bütçe, maliyet, yağış ve ağırlıklar"):
        sol, sag = st.columns(2)
        etkin = sol.checkbox("Senaryoda bütçe kısıtını etkinleştir", value=temel.butce is not None)
        butce = sag.number_input(
            "Senaryonun günlük bütçesi (TL)", min_value=0.0, value=temel.butce or 0.0, disabled=not etkin
        )
        maliyet_yuzdesi = sol.number_input("Birim sulama maliyeti değişimi (%)", min_value=-100.0, value=0.0)
        yagis = sag.number_input(
            "Beklenen yağış değişimi (mm)", value=0.0,
            help="Her tarlaya aynı mm farkı uygulanır. Yağış sıfırın altına inmez.",
        )
        agirliklar = temel.agirliklar
        if st.checkbox("Senaryo için ayrı TOPSIS ağırlıkları kullan"):
            sutunlar = st.columns(len(OLCUTLER))
            agirliklar = {
                ad: sutun.number_input(ad, min_value=0.0, value=temel.agirliklar[ad] * 100, key=f"senaryo_{ad}")
                for ad, sutun in zip(OLCUTLER, sutunlar)
            }
            agirliklar = agirliklari_normalize_et(agirliklar)
            st.table(tabloyu_bicimlendir(agirlik_tablosu(agirliklar)))
    return replace(
        temel, ad=OZEL_SENARYO, rezerv=rezerv, butce=butce if etkin else None,
        agirliklar=agirliklar, ihtiyac_yuzdesi=ihtiyac,
        maliyet_yuzdesi=maliyet_yuzdesi, yagis_degisim_mm=yagis,
    )


def _gosterge_metni(ad, deger):
    return gostergeyi_bicimlendir(ad, deger, bos_metin="Kapalı" if ad == BUTCE else "Uygulanamaz")


def karsilastirma_tablolari(ozetler):
    temel = ozetler["Temel plan"]
    kisa_tablo = []
    farklar = []
    for ad, deger in temel.items():
        satir = {"Gösterge": ad}
        for plan, ozet in ozetler.items():
            sonuc = ozet[ad]
            baslik = "Senaryo" if plan == OZEL_SENARYO else plan
            satir[baslik] = _gosterge_metni(ad, sonuc)
            if plan == "Temel plan":
                continue
            fark, yuzde = gosterge_farki(deger, sonuc)
            farklar.append({
                "Senaryo": plan, "Gösterge": ad,
                "Temel değer": deger, "Senaryo değeri": sonuc,
                "Mutlak fark (senaryo − temel)": fark, "Yüzdesel fark (%)": yuzde,
            })
        kisa_tablo.append(satir)
    return pd.DataFrame(kisa_tablo), pd.DataFrame(farklar)


def _senaryo_yorumu(temel, sonuc):
    notlar = []
    acik_farki, _ = gosterge_farki(temel[KARSILANMAYAN_IHTIYAC], sonuc[KARSILANMAYAN_IHTIYAC])
    if acik_farki:
        yon = "arttı" if acik_farki > 0 else "azaldı"
        notlar.append(f"Karşılanamayan ihtiyaç {sayiyi_bicimlendir(abs(acik_farki))} m³ {yon}.")
    if sonuc[BUTCE] is not None and sonuc[KALAN_REZERV] > 1e-8 and sonuc[KARSILANMAYAN_IHTIYAC] > 1e-8:
        notlar.append("Bütçe kısıtı etkin. Karşılanamayan ihtiyaç varken rezervin bir kısmı kullanılmadı.")
    if temel[BIRINCI] != sonuc[BIRINCI]:
        notlar.append(f"İlk sıra değişti. Senaryoda ilk sırada {sonuc[BIRINCI]} var.")
    if (sonuc[SULAMA_MALIYETI] < temel[SULAMA_MALIYETI] - 1e-8
            and sonuc[AYRILAN_SU] < temel[AYRILAN_SU] - 1e-8):
        notlar.append("Toplam maliyetle birlikte tahsis edilen su da azaldı.")
    elif abs(sonuc[SULAMA_MALIYETI] - temel[SULAMA_MALIYETI]) > 1e-8:
        fark = sonuc[SULAMA_MALIYETI] - temel[SULAMA_MALIYETI]
        notlar.append(f"Maliyet {sayiyi_bicimlendir(abs(fark))} TL {'arttı' if fark > 0 else 'azaldı'}.")
    return " ".join(notlar) or "İlk sıra ve karşılanamayan ihtiyaç temel planla aynı."


def _kayit_parametreleri(temel, ayarlar):
    return {
        "senaryo_adi": ayarlar.ad,
        "senaryo_degisiklikleri": {
            "Temel rezerv (m³)": temel.rezerv,
            "Senaryo rezervi (m³)": ayarlar.rezerv,
            "Temel bütçe etkin": temel.butce is not None,
            "Temel bütçe (TL)": temel.butce,
            "Senaryo bütçesi etkin": ayarlar.butce is not None,
            "Senaryo bütçesi (TL)": ayarlar.butce,
            "Su ihtiyacı değişimi (%)": ayarlar.ihtiyac_yuzdesi,
            "Birim maliyet değişimi (%)": ayarlar.maliyet_yuzdesi,
            "Beklenen yağış değişimi (mm)": ayarlar.yagis_degisim_mm,
            "Temel TOPSIS ağırlıkları (%)": {ad: deger * 100 for ad, deger in temel.agirliklar.items()},
            "Senaryo TOPSIS ağırlıkları (%)": {ad: deger * 100 for ad, deger in ayarlar.agirliklar.items()},
        },
    }


def senaryo_analizini_goster(tarlalar, ayarlar, kaydetme_dugmesi):
    st.caption("Temel plan etkin rezervi, bütçeyi, kriter ağırlıklarını ve seçili plan tarihini kullanır.")
    st.caption("Hazır senaryolar What-if için deneysel varsayımlardır. Her değişiklik temel plana göre hesaplanır.")
    temel = SenaryoAyarlari(NORMAL, ayarlar.rezerv, ayarlar.butce, ayarlar.agirliklar)
    secenekler = [ad for ad in HAZIR_SENARYOLAR if ad != BUTCE_KISINTISI or temel.butce is not None]
    with st.container(border=True, key="agro-scenario-settings"):
        st.subheader("Karşılaştırma ayarları")
        secilenler = st.multiselect(
            "Karşılaştırılacak hazır senaryolar", secenekler,
            default=["Kuraklık", "Yağışlı dönem"],
            help="Aynı tabloda birden fazla hazır senaryo seçebilirsiniz.",
        )
        if temel.butce is None:
            st.caption("Bütçe kısıntısı için Karar Kriterleri’nde temel bütçeyi etkinleştirin.")
        ozel_etkin = st.checkbox("Özel senaryoyu karşılaştırmaya ekle", value=True)
    with st.expander("Hazır senaryoların varsayımları", icon=":material/info:"):
        st.write("**Normal koşullar** temel planı kullanır. **Kuraklık** rezervi %30 azaltır ve ihtiyacı %20 artırır.")
        st.write("**Yağışlı dönem** ihtiyacı %20 azaltır. **Ekonomik kriz** birim maliyetleri %40 artırır.")
        st.write("**Su kaynağı artışı** rezervi %30 artırır. **Bütçe kısıntısı** etkin bütçeyi %30 azaltır.")
    senaryolar = {}
    try:
        if ozel_etkin:
            with st.container(border=True):
                st.subheader("Özel senaryo")
                senaryolar[OZEL_SENARYO] = _ozel_senaryo_girdileri(temel)
        for ad in secilenler:
            senaryolar[ad] = hazir_senaryo_olustur(ad, temel)
        temel_plan = senaryo_planini_hesapla(tarlalar, temel)
        planlar = {"Temel plan": temel_plan}
        ozetler = {"Temel plan": plan_ozeti(temel_plan, temel)}
        for ad, senaryo in senaryolar.items():
            planlar[ad] = temel_plan if ad == NORMAL else senaryo_planini_hesapla(tarlalar, senaryo)
            ozetler[ad] = plan_ozeti(planlar[ad], senaryo)
    except (ValueError, RuntimeError) as hata:
        st.error(str(hata))
        return

    tablo, farklar = karsilastirma_tablolari(ozetler)
    st.subheader("Plan karşılaştırması")
    st.dataframe(tablo, hide_index=True, width="stretch",
                 column_config={"Gösterge": st.column_config.TextColumn(pinned=True)})
    if not senaryolar:
        st.info("Bir hazır senaryo seçin veya özel senaryoyu ekleyin.")
        return

    farklar.insert(0, PLAN_TARIHI, tarlalar[PLAN_TARIHI].iat[0])
    # CSV'de sayısal sütunlar sayı olarak kalır. Metin göstergeleri ayrı sütunlara yazılır.
    csv_tablo = farklar.copy()
    for ad in ("Temel değer", "Senaryo değeri"):
        csv_tablo[f"{ad} (metin)"] = csv_tablo[ad].map(lambda deger: deger if isinstance(deger, str) else "")
        csv_tablo[ad] = pd.to_numeric(csv_tablo[ad], errors="coerce")
    veri = excel_csv(csv_tablo)
    st.session_state["senaryo_csv"] = veri
    st.download_button("Senaryo karşılaştırmasını CSV indir", veri, "senaryo_karsilastirmasi.csv", "text/csv",
                       icon=":material/download:", on_click="ignore")
    with st.expander("Temel plana göre farklar"):
        st.caption("Mutlak fark, senaryo değerinden temel değerin çıkarılmasıyla bulunur. "
                   "Temel değer sıfırsa yüzdesel fark uygulanamaz.")
        fark_gosterimi = farklar.copy()
        for ad in ("Temel değer", "Senaryo değeri"):
            fark_gosterimi[ad] = [
                _gosterge_metni(g, v)
                for g, v in zip(farklar["Gösterge"], farklar[ad])
            ]
        fark_sutunu = "Mutlak fark (senaryo − temel)"
        fark_gosterimi[fark_sutunu] = [
            gostergeyi_bicimlendir(g, v, bos_metin="Uygulanamaz")
            for g, v in zip(farklar["Gösterge"], farklar[fark_sutunu])
        ]
        st.dataframe(
            tabloyu_bicimlendir(fark_gosterimi, bos_metinler={"Yüzdesel fark (%)": "Uygulanamaz"}),
            hide_index=True, width="stretch",
        )

    st.caption(
        "Kriter ağırlıkları veya tarla kümesi farklıysa TOPSIS puanları ve ağırlıklı amaç değerleri farklı ölçeklerde yorumlanabilir. "
        "Maliyet, dağıtılan su ve açıkla birlikte değerlendirilir."
    )
    karsilastirma = pd.DataFrame.from_dict(ozetler, orient="index").rename_axis("Plan").reset_index()
    renkler = {
        "Temel plan": ADACAYI,
        **{ad: GRAFIK_RENKLERI[sira % len(GRAFIK_RENKLERI)] for sira, ad in enumerate(senaryolar)},
    }
    st.subheader("Planlara göre su ve maliyet")
    su_sekmesi, maliyet_sekmesi = st.tabs(["Su dengesi", "Sulama maliyeti"])
    with su_sekmesi:
        grafik_goster(px.bar(
            karsilastirma, x="Plan", y=[AYRILAN_SU, KARSILANMAYAN_IHTIYAC], barmode="stack",
            labels={"value": "Su (m³)", "variable": "Gösterge"}, color_discrete_sequence=[SU, UYARI],
        ))
    with maliyet_sekmesi:
        grafik_goster(px.bar(
            karsilastirma, x="Plan", y=SULAMA_MALIYETI, color="Plan", color_discrete_map=renkler,
        ).update_layout(showlegend=False))
    st.subheader("Seçili senaryonun tarla dağılımı")
    secilen = st.selectbox("Tarla dağılımı ve kayıt için senaryo", list(senaryolar))
    secili_ozet = ozetler[secilen]
    gosterge_kartlari([
        ("İhtiyaç", su_hacmini_bicimlendir(secili_ozet[GUNLUK_IHTIYAC]), "water"),
        ("Ayrılan su", su_hacmini_bicimlendir(secili_ozet[AYRILAN_SU]), "water_drop"),
        ("Su açığı", su_hacmini_bicimlendir(secili_ozet[KARSILANMAYAN_IHTIYAC]), "warning"),
        ("Sulama maliyeti", f"{sayiyi_bicimlendir(secili_ozet[SULAMA_MALIYETI])} TL", "payments"),
    ], "agro-scenario-summary")
    st.write(_senaryo_yorumu(ozetler["Temel plan"], secili_ozet))
    senaryo = senaryolar[secilen]
    kaydetme_dugmesi(
        "Senaryo Analizi", planlar[secilen], ayarlar, senaryo.rezerv, senaryo.ihtiyac_yuzdesi,
        ek_parametreler={
            **_kayit_parametreleri(temel, senaryo),
            "temel_profil": ayarlar.profil,
            "profil": ayarlar.profil if senaryo.agirliklar == temel.agirliklar else "Özel senaryo ağırlıkları",
            "agirliklar": senaryo.agirliklar, "butce": senaryo.butce, "butce_etkin": senaryo.butce is not None,
        },
    )
    dagilim = temel_plan.set_index(TARLA_ADI)[AYRILAN_SU].rename("Temel plan").to_frame()
    dagilim[secilen] = planlar[secilen].set_index(TARLA_ADI)[AYRILAN_SU]
    tarla_cubuklari(dagilim.reset_index(), ["Temel plan", secilen], "Ayrılan su (m³)",
                    [ADACAYI, renkler.get(secilen, ORMAN)], anahtar="senaryo_tarla_tahsisi")
