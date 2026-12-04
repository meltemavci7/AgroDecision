import numpy as np
from scipy.optimize import linprog

from models.topsis import sulama_onceligini_hesapla

GUNLUK_IHTIYAC = "Günlük su ihtiyacı (m³)"
BIRIM_MALIYET = "Birim sulama maliyeti (TL/m³)"
AYRILAN_SU = "Ayrılan su (m³)"
KARSILANMAYAN_IHTIYAC = "Karşılanamayan ihtiyaç (m³)"
SULAMA_MALIYETI = "Sulama maliyeti (TL)"
KARSILAMA_ORANI = "İhtiyaç karşılama oranı (%)"
TAHSIS_DURUMU = "Tahsis durumu"
MODEL_SURUMU = "3.0"


def kaynaklari_dogrula(su_rezervi, butce):
    if not np.isfinite(su_rezervi) or su_rezervi < 0:
        raise ValueError("Su rezervi sıfır veya pozitif bir sayı olmalıdır.")
    if butce is not None and (not np.isfinite(butce) or butce < 0):
        raise ValueError("Günlük bütçe sıfır veya pozitif bir sayı olmalıdır.")


def su_dagitimini_hesapla(tarlalar, su_rezervi, *, agirliklar=None, butce=None):
    kaynaklari_dogrula(su_rezervi, butce)
    plan = sulama_onceligini_hesapla(tarlalar, agirliklar)
    ihtiyac = plan[GUNLUK_IHTIYAC].to_numpy(dtype=float)
    birim_maliyet = plan[BIRIM_MALIYET].to_numpy(dtype=float)
    if not np.isfinite(ihtiyac).all() or (ihtiyac < 0).any():
        raise ValueError("Günlük su ihtiyaçları sıfır veya pozitif sayılar olmalıdır.")
    if not np.isfinite(birim_maliyet).all() or (birim_maliyet < 0).any():
        raise ValueError("Birim sulama maliyetleri sıfır veya pozitif sayılar olmalıdır.")

    birler = np.ones(len(plan))
    oncelik = plan["TOPSIS puanı"].to_numpy()
    ust_ihtiyac = np.where(birim_maliyet > 0, 0, ihtiyac) if butce == 0 else ihtiyac
    sinirlar = dict(bounds=list(zip(np.zeros(len(plan)), ust_ihtiyac)), method="highs")
    # linprog en küçük değeri arar. İşareti ters çevirerek ağırlıklı suyu en büyük yaparız.
    if butce is None:
        # Bütçesiz modelde azami dağıtım önceden bilinir. Eski tahsis hesabını koruruz.
        cozum = linprog(c=-oncelik, A_eq=[birler], b_eq=[min(su_rezervi, ihtiyac.sum())], **sinirlar)
        durum = "Optimal · Bütçesiz"
    else:
        sinirlar.update(A_ub=[birler, birim_maliyet], b_ub=[su_rezervi, butce])
        cozum = linprog(c=-oncelik, **sinirlar)
        durum = "Birincil amaç optimal. İkinci amaç doğrulanamadı."
    if not cozum.success:
        raise RuntimeError(f"Su dağıtımı çözülemedi (HiGHS durum kodu {cozum.status}).")

    # Birincil optimumu sabitleyip eşdeğer dağıtımlar arasında en fazla suyu kullananı ararız.
    if butce is not None:
        ikinci = linprog(c=-birler, A_eq=[oncelik], b_eq=[-cozum.fun], **sinirlar)
        if (ikinci.success and np.isclose(oncelik @ ikinci.x, -cozum.fun, rtol=1e-10, atol=1e-8)
                and ikinci.x.sum() >= cozum.x.sum() - 1e-8
                and ikinci.x.sum() <= su_rezervi + 1e-8 and birim_maliyet @ ikinci.x <= butce + 1e-8):
            cozum = ikinci
            durum = "Optimal · İki amaç"

    ayrilan = np.clip(cozum.x, 0, ihtiyac)
    if butce is not None:
        # HiGHS toleransından doğan küçük aşmaları, gerçek dağıtımı ve maliyeti hesaplamadan gideririz.
        toplam_su = ayrilan.sum()
        toplam_maliyet = birim_maliyet @ ayrilan
        if toplam_su > su_rezervi or toplam_maliyet > butce:
            katsayi = min(
                su_rezervi / toplam_su if toplam_su > su_rezervi else 1.0,
                butce / toplam_maliyet if toplam_maliyet > butce else 1.0,
            )
            if katsayi < 1 - 1e-8:
                raise RuntimeError("Çözücü, rezerv ve bütçe sınırları içinde doğrulanabilir bir tahsis bulamadı.")
            ayrilan *= np.nextafter(katsayi, 0)
    acik = ihtiyac - ayrilan
    plan[AYRILAN_SU] = ayrilan
    plan[KARSILANMAYAN_IHTIYAC] = acik
    plan[SULAMA_MALIYETI] = birim_maliyet * ayrilan
    plan[KARSILAMA_ORANI] = np.divide(100 * ayrilan, ihtiyac,
                                     out=np.full(len(plan), np.nan), where=ihtiyac > 0)
    plan[TAHSIS_DURUMU] = np.select(
        [ihtiyac == 0, acik <= 1e-8, ayrilan <= 1e-8],
        ["İhtiyaç yok", "İhtiyacın tamamı karşılandı", "Su ayrılamadı"],
        default="İhtiyaç kısmen karşılandı",
    )
    plan.attrs.update(amac_degeri=float(oncelik @ ayrilan), cozum_durumu=durum)
    return plan
