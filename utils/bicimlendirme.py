from datetime import datetime
from numbers import Real
from zoneinfo import ZoneInfo

import pandas as pd


def sayiyi_bicimlendir(deger, *, ondalik=2, sabit=False):
    # Python'un ayırıcılarını Türkçe sayı biçimine dönüştürürüz.
    sayi = f"{deger:,.{ondalik}f}"
    if ondalik and not sabit:
        sayi = sayi.rstrip("0").rstrip(".")
    return sayi.translate(str.maketrans(",.", ".,"))


def su_hacmini_bicimlendir(hacim):
    return f"{sayiyi_bicimlendir(hacim)} m³"


def tarihi_bicimlendir(deger, *, saat=False):
    if pd.isna(deger) or not deger:
        return "Kayıtlı değil"
    tarih = datetime.fromisoformat(str(deger))
    if tarih.tzinfo is not None:
        tarih = tarih.astimezone(ZoneInfo("Europe/Istanbul"))
    return tarih.strftime("%d.%m.%Y %H:%M:%S" if saat else "%d.%m.%Y")


def gostergeyi_bicimlendir(baslik, deger, *, bos_metin="Kayıtlı değil"):
    if pd.isna(deger):
        return bos_metin
    if isinstance(deger, bool):
        return "Evet" if deger else "Hayır"
    if not isinstance(deger, Real):
        return str(deger)
    if baslik == "TOPSIS puanı":
        return sayiyi_bicimlendir(deger, ondalik=3, sabit=True)
    if baslik.endswith(("(TL)", "(TL/m³)")):
        return sayiyi_bicimlendir(deger, sabit=True)
    return sayiyi_bicimlendir(deger)


def tabloyu_bicimlendir(veri, *, bos_metinler=None, ara_hesap=False):
    # Sayısal sıralama için değerleri koruruz. Boş hücre içeren sütunlarda
    # Streamlit'in boş simgesi yerine kullanıcıya açıklayıcı metin gösteririz.
    tablo = pd.DataFrame(veri).copy()
    bos_metinler = bos_metinler or {}
    bicimler = {}
    for sutun in tablo:
        if sutun == "Plan tarihi":
            tablo[sutun] = tablo[sutun].map(tarihi_bicimlendir)
            continue
        if ara_hesap:
            bicimler[sutun] = lambda deger: sayiyi_bicimlendir(deger, ondalik=6)
            continue
        if tablo[sutun].isna().any():
            tablo[sutun] = tablo[sutun].map(
                lambda deger: gostergeyi_bicimlendir(
                    sutun, deger, bos_metin=bos_metinler.get(sutun, "Kayıtlı değil"),
                )
            )
        elif sutun == "TOPSIS puanı" or sutun.endswith(
            ("(m³)", "(%)", "(yüzde puan)", "(TL)", "(TL/m³)", "(mm)", "(°C)", "(da)")
        ):
            bicimler[sutun] = lambda deger, baslik=sutun: gostergeyi_bicimlendir(baslik, deger)
    return tablo.style.format(bicimler)
