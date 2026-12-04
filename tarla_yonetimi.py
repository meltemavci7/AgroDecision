import sqlite3
from datetime import timedelta

import pandas as pd
import streamlit as st

from arayuz import gosterge_kartlari
from services.hava_durumu import bugunun_tarihi, yarinin_tahminini_getir
from services.tarla_deposu import arama_metni, tarla_ekle, tarla_guncelle, tarla_sil
from services.tarla_verisi import (
    ALAN, BEKLENEN_YAGIS, BIRIM_MALIYET, BOYLAM, ENLEM, GECEN_GUN, GUNCELLENME,
    HASSASIYET, HAVA_VERISI, HEDEF_NEM, MEVCUT_NEM, OLUSTURULMA, SICAKLIK, SU_IHTIYACI, TARLA_ADI,
    TARLA_ID, URUN_TURU, gecerli_tahminler,
)
from utils.bicimlendirme import sayiyi_bicimlendir, tabloyu_bicimlendir, tarihi_bicimlendir

HAVA_TAHMINI_KAYNAGI = (
    "Hava tahmini [Open-Meteo](https://open-meteo.com/) · "
    "[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)"
)


def _tarla_formu(form_id, mevcut=None):
    bilgiler = {}
    baslangic = mevcut.to_dict() if mevcut is not None else {}
    with st.form(form_id):
        st.markdown("**Genel tarla bilgileri**")
        sol, sag = st.columns(2)
        bilgiler[TARLA_ADI] = sol.text_input(TARLA_ADI, value=baslangic.get(TARLA_ADI, ""))
        bilgiler[URUN_TURU] = sag.text_input(URUN_TURU, value=baslangic.get(URUN_TURU, ""))
        bilgiler[ALAN] = _sayisal_alan(sol, ALAN, baslangic, form_id)
        hassasiyetler = ["Düşük", "Orta", "Yüksek"]
        secili = hassasiyetler.index(baslangic[HASSASIYET]) if mevcut is not None else None
        bilgiler[HASSASIYET] = sag.selectbox(HASSASIYET, hassasiyetler, index=secili)
        for grup, alanlar in (
            ("Toprak ve nem bilgileri", (MEVCUT_NEM, HEDEF_NEM)),
            ("Sulama gereksinimleri", (SU_IHTIYACI, GECEN_GUN)),
            ("Ekonomik bilgiler", (BIRIM_MALIYET,)),
            ("Konum ve hava durumu", (ENLEM, BOYLAM, SICAKLIK, BEKLENEN_YAGIS)),
        ):
            st.markdown(f"**{grup}**")
            for baslangic_indeksi in range(0, len(alanlar), 2):
                satir = alanlar[baslangic_indeksi:baslangic_indeksi + 2]
                for sutun, alan in zip(st.columns(2), satir):
                    bilgiler[alan] = _sayisal_alan(sutun, alan, baslangic, form_id)
        if not st.form_submit_button("Tarlayı ekle" if mevcut is None else "Değişiklikleri kaydet",
                                     type="primary", icon=":material/save:"):
            return

    try:
        if mevcut is None:
            tarla_ekle(bilgiler)
            st.session_state["yeni_tarla_form_sirasi"] += 1
            st.session_state["yeni_tarla_form_acik"] = False
            st.session_state["tarla_bildirimi"] = "Yeni tarla eklendi."
        else:
            tarla_guncelle(int(mevcut[TARLA_ID]), bilgiler, mevcut[GUNCELLENME])
            st.session_state["tarla_bildirimi"] = "Tarla güncellendi."
    except ValueError as hata:
        st.error(str(hata))
        return
    except sqlite3.Error:
        st.error("Tarla kaydedilemedi. Veri tabanına erişimi kontrol edin.")
        return
    st.rerun()


def _sayisal_alan(sutun, alan, baslangic, form_id):
    deger = baslangic.get(alan)
    tam_sayi = alan == GECEN_GUN
    if pd.isna(deger):
        deger = None
    else:
        deger = int(deger) if tam_sayi else float(deger)
    return sutun.number_input(
        alan, value=deger, step=1 if tam_sayi else 0.1,
        format="%.6f" if alan in (ENLEM, BOYLAM) else None,
        key=f"{form_id}_{alan}",
    )


def _silme_formu(tarla):
    tarla_id = int(tarla[TARLA_ID])
    form_id = f"sil_{tarla_id}_{tarla[GUNCELLENME]}"
    with st.form(form_id):
        onay = st.checkbox(f"{tarla[TARLA_ADI]} adlı tarlanın silinmesini onaylıyorum.")
        gonderildi = st.form_submit_button("Tarlayı sil", icon=":material/delete:")
    if not gonderildi:
        return
    if not onay:
        st.warning("Tarlayı silmek için onay kutusunu işaretleyin.")
        return
    try:
        tarla_sil(tarla_id, tarla[GUNCELLENME])
    except ValueError as hata:
        st.error(str(hata))
        return
    except sqlite3.Error:
        st.error("Tarla silinemedi. Veri tabanına erişimi kontrol edin.")
        return
    st.session_state["hava_tahminleri"].pop(tarla_id, None)
    st.session_state["tarla_bildirimi"] = "Tarla silindi."
    st.rerun()


def _hava_tahminini_goster(tarla, tahminler):
    tarla_id = int(tarla[TARLA_ID])
    enlem, boylam = tarla[ENLEM], tarla[BOYLAM]
    st.write(f"**Kayıtlı hava verisi** · {tarla[HAVA_VERISI]}")
    st.caption(f"Sıcaklık {sayiyi_bicimlendir(tarla[SICAKLIK])} °C · "
               f"Beklenen yağış {sayiyi_bicimlendir(tarla[BEKLENEN_YAGIS])} mm")
    st.caption("Kaydedilen koordinatlar Open-Meteo’ya gönderilir.")
    if pd.isna(enlem) or pd.isna(boylam):
        st.info("Tahmin almak için önce tarla kaydına enlem ve boylam girin.")
        return
    st.write(f"{ENLEM} {enlem:.6f} · {BOYLAM} {boylam:.6f}")
    if st.button("Yarının tahminini al", key=f"tahmin_{tarla_id}"):
        try:
            with st.spinner("Hava tahmini alınıyor…"):
                tahminler[tarla_id] = yarinin_tahminini_getir(enlem, boylam)
        except (RuntimeError, ValueError) as hata:
            st.error(str(hata))

    tahmin = tahminler.get(tarla_id)
    if tahmin is None:
        return
    st.success(
        f"Open-Meteo · {tahmin.tarih:%d.%m.%Y} tahmini · En yüksek sıcaklık "
        f"{sayiyi_bicimlendir(tahmin.sicaklik)} °C · Toplam yağış "
        f"{sayiyi_bicimlendir(tahmin.yagis)} mm"
    )
    st.caption(HAVA_TAHMINI_KAYNAGI)
    st.caption("Tahmini değerlendirmek için ilgili analiz sayfasında yarın planını seçin.")
    if st.button("Oturumdaki tahmini kaldır", key=f"tahmin_kaldir_{tarla_id}"):
        del tahminler[tarla_id]
        st.rerun()


def tarla_yonetimini_goster(tarlalar, tahminler):
    sol, sag = st.columns([1, 3], vertical_alignment="center")
    with sol:
        gosterge_kartlari([("Tarla Sayısı", len(tarlalar), "agriculture")], "agro-kpi")
    bildirim = st.session_state.pop("tarla_bildirimi", None)
    if bildirim:
        st.success(bildirim)
    form_acik = st.session_state.get("yeni_tarla_form_acik", False)
    if not tarlalar.empty and sag.button(
        "Ekleme formunu kapat" if form_acik else "Yeni tarla ekle",
        type="secondary" if form_acik else "primary", icon=":material/close:" if form_acik else ":material/add:",
    ):
        st.session_state["yeni_tarla_form_acik"] = not form_acik
        st.rerun()
    if form_acik or tarlalar.empty:
        st.subheader("Yeni tarla bilgileri")
        form_sirasi = st.session_state.setdefault("yeni_tarla_form_sirasi", 0)
        _tarla_formu(f"yeni_tarla_{form_sirasi}")
    if tarlalar.empty:
        st.info("Henüz tarla kaydı yok. Yeni tarla ekleyerek başlayın.")
        return

    with st.container(border=True, key="agro-field-filters"):
        arama_alani, urun_alani = st.columns(2)
        aranan = arama_metni(arama_alani.text_input("Tarla adına göre ara", placeholder="Örn. Çınar"))
        urun = urun_alani.selectbox(
            "Ürün türüne göre filtrele", sorted(tarlalar[URUN_TURU].unique()),
            index=None, placeholder="Tüm ürünler",
        )
    eslesen = tarlalar[tarlalar[TARLA_ADI].map(arama_metni).str.contains(aranan, regex=False)]
    if urun is not None:
        eslesen = eslesen[eslesen[URUN_TURU] == urun]
    st.caption(f"Gösterilen tarla sayısı {len(eslesen)} / {len(tarlalar)}")
    if eslesen.empty:
        st.info("Arama ve filtreye uyan tarla bulunamadı.")
        return
    st.dataframe(
        tabloyu_bicimlendir(eslesen), hide_index=True, width="stretch",
        column_order=[TARLA_ADI, URUN_TURU, ALAN, MEVCUT_NEM, HEDEF_NEM, SU_IHTIYACI, HAVA_VERISI,
                      HASSASIYET, BIRIM_MALIYET, SICAKLIK, BEKLENEN_YAGIS, GECEN_GUN, ENLEM, BOYLAM],
        column_config={
            TARLA_ADI: st.column_config.TextColumn(pinned=True),
            TARLA_ID: None, OLUSTURULMA: None, GUNCELLENME: None,
        },
    )

    etiketler = eslesen.set_index(TARLA_ID)[TARLA_ADI].to_dict()
    tarla_id = st.selectbox("İşlem yapılacak tarla", list(etiketler), format_func=etiketler.get)
    tarla = eslesen.loc[eslesen[TARLA_ID].eq(tarla_id)].iloc[0]
    with st.expander("Seçili tarlanın kayıt bilgileri", icon=":material/info:"):
        st.write(f"**Tarla ID** {tarla_id}")
        st.write(f"**Oluşturulma tarihi** {tarihi_bicimlendir(tarla[OLUSTURULMA], saat=True)}")
        st.write(f"**Son güncellenme tarihi** {tarihi_bicimlendir(tarla[GUNCELLENME], saat=True)}")
    duzenleme, tahmin, silme = st.tabs(["Düzenle", "Hava tahmini", "Sil"])
    with duzenleme:
        _tarla_formu(f"tarla_{tarla_id}_{tarla[GUNCELLENME]}", tarla)
    with tahmin:
        _hava_tahminini_goster(tarla, tahminler)
    with silme:
        _silme_formu(tarla)


def oturum_tahminlerini_guncelle(tarlalar):
    yarin = bugunun_tarihi() + timedelta(days=1)
    tahminler = gecerli_tahminler(tarlalar, st.session_state.get("hava_tahminleri", {}), yarin)
    st.session_state["hava_tahminleri"] = tahminler
    return tahminler
