import unicodedata


def _hucre_metnini_koru(deger):
    if isinstance(deger, str):
        baslangic = unicodedata.normalize("NFKC", deger).lstrip()[:1]
        if baslangic in ("=", "+", "-", "@") or deger.startswith(("\t", "\r", "\n")):
            return "'" + deger
    return deger


def excel_csv(tablo):
    # Kullanıcı metninin hesap tablosunda formül olarak yorumlanma riskini azaltırız.
    # Yalnızca dışa aktarılan kopyadaki metinler değişir. Sayılar aynı türde kalır.
    tablo = tablo.map(_hucre_metnini_koru)
    # Türkçe Excel ayarlarında ayırıcı noktalı virgül, ondalık işareti virgüldür.
    return tablo.to_csv(index=False, sep=";", decimal=",", lineterminator="\r\n").encode("utf-8-sig")
