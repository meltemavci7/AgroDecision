import streamlit as st

from karar_kriterleri import agirlik_tablosu
from models.optimizasyon import (
    AYRILAN_SU, GUNLUK_IHTIYAC, KARSILAMA_ORANI, KARSILANMAYAN_IHTIYAC,
    SULAMA_MALIYETI, TAHSIS_DURUMU,
)
from models.topsis import NEM_ACIGI
from services.tarla_verisi import BEKLENEN_YAGIS, GECEN_GUN, HASSASIYET, HEDEF_NEM, MEVCUT_NEM
from utils.bicimlendirme import sayiyi_bicimlendir, su_hacmini_bicimlendir, tabloyu_bicimlendir


def topsis_adimlarini_goster(detay):
    with st.expander("Hesaplama Detayları", icon=":material/functions:"):
        st.markdown("**1. Ham karar matrisi**")
        st.caption("Nem açığı sıfırın altına inmez. Düşük, Orta ve Yüksek hassasiyet 1, 2 ve 3 ile kodlanır.")
        st.latex(r"a_{i,\mathrm{nem}}=\max(0,\mathrm{hedef}_i-\mathrm{mevcut}_i)")
        st.dataframe(tabloyu_bicimlendir(detay.ham), width="stretch")
        st.markdown("**2. Ağırlıklar ve ölçüt yönleri**")
        st.caption("Gösterilen yüzdeler toplamı bire normalize edilen karar verici tercihleridir.")
        st.latex(r"w_j=\frac{u_j}{\sum_k u_k}")
        st.table(tabloyu_bicimlendir(agirlik_tablosu(detay.agirliklar)))
        st.markdown("**3. Normalize edilmiş matris**")
        st.caption("Her sütun kendi vektör normuna bölünür. Sıfır normlu sütun sıfır kalır.")
        st.latex(r"r_{ij}=\frac{a_{ij}}{\sqrt{\sum_k a_{kj}^{2}}}")
        st.dataframe(tabloyu_bicimlendir(detay.normalize, ara_hesap=True), width="stretch")
        st.markdown("**4. Ağırlıklandırılmış normalize matris**")
        st.caption("Her normalize değer, ölçütün etkin ağırlığıyla çarpılır.")
        st.latex(r"v_{ij}=w_j r_{ij}")
        st.dataframe(tabloyu_bicimlendir(detay.agirlikli, ara_hesap=True), width="stretch")
        st.markdown("**5. Pozitif ideal çözüm**")
        st.caption("Yüksek yönlü ölçütlerde en büyük, yağışta en küçük ağırlıklı değer seçilir.")
        st.latex(r"v_j^+=\begin{cases}\max_i v_{ij}&\text{yüksek yön}\\\min_i v_{ij}&\text{düşük yön}\end{cases}")
        st.dataframe(tabloyu_bicimlendir(detay.idealler.iloc[:1], ara_hesap=True), width="stretch")
        st.markdown("**6. Negatif ideal çözüm**")
        st.caption("Her ölçüt için önceliği en az destekleyen uç değer seçilir.")
        st.latex(r"v_j^-=\begin{cases}\min_i v_{ij}&\text{yüksek yön}\\\max_i v_{ij}&\text{düşük yön}\end{cases}")
        st.dataframe(tabloyu_bicimlendir(detay.idealler.iloc[1:], ara_hesap=True), width="stretch")
        st.markdown("**7. İdeallere Öklid uzaklıkları**")
        st.caption("Her tarlanın iki referans noktasına uzaklığı hesaplanır.")
        st.latex(r"D_i^{\pm}=\sqrt{\sum_j (v_{ij}-v_j^{\pm})^2}")
        st.dataframe(tabloyu_bicimlendir(detay.uzakliklar.iloc[:, :2], ara_hesap=True), width="stretch")
        st.markdown("**8. İdeal çözüme yakınlık katsayısı**")
        st.caption("İki uzaklık da sıfırsa puan 0,5 kabul edilir.")
        st.latex(r"p_i=\frac{D_i^-}{D_i^+ + D_i^-}")
        st.dataframe(tabloyu_bicimlendir(detay.uzakliklar[["TOPSIS puanı"]]), width="stretch")
        st.markdown("**9. Nihai öncelik sıralaması**")
        st.caption("Puanlar büyükten küçüğe sıralanır. Eşit puanlar aynı sırayı alır.")
        siralama = detay.siralama[["Sıra", "Tarla adı", "TOPSIS puanı"]]
        st.dataframe(tabloyu_bicimlendir(siralama), hide_index=True, width="stretch")


def tahsis_aciklamalarini_goster(plan):
    with st.expander("Tarla bazında karar açıklamaları", icon=":material/description:"):
        secilen = st.selectbox("Açıklamasını görmek için tarla seç", plan["Tarla adı"].tolist())
        tarla = plan.loc[plan["Tarla adı"].eq(secilen)].iloc[0]
        oran = tarla[KARSILAMA_ORANI]
        oran_metni = "Uygulanamaz (ihtiyaç yok)" if tarla[GUNLUK_IHTIYAC] == 0 else f"%{sayiyi_bicimlendir(oran)}"
        puan = f"{tarla['TOPSIS puanı']:.3f}".replace(".", ",")
        durum = tarla[TAHSIS_DURUMU]
        renk = {"İhtiyacın tamamı karşılandı": "green", "İhtiyaç kısmen karşılandı": "orange",
                "Su ayrılamadı": "red", "İhtiyaç yok": "gray"}[durum]
        st.badge(durum, color=renk)
        st.write(
            f"**TOPSIS puanı {puan} · Sıra {tarla['Sıra']}**. "
            f"Mevcut nem %{sayiyi_bicimlendir(tarla[MEVCUT_NEM])}, hedef nem %{sayiyi_bicimlendir(tarla[HEDEF_NEM])}. "
            f"Nem açığı {sayiyi_bicimlendir(tarla[NEM_ACIGI])} yüzde puan. "
            f"Son sulamadan {tarla[GECEN_GUN]} gün geçti. Ürün hassasiyeti {tarla[HASSASIYET].lower()}, "
            f"beklenen yağış {sayiyi_bicimlendir(tarla[BEKLENEN_YAGIS])} mm."
        )
        st.write(
            f"Günlük ihtiyaç {su_hacmini_bicimlendir(tarla[GUNLUK_IHTIYAC])}, "
            f"ayrılan su {su_hacmini_bicimlendir(tarla[AYRILAN_SU])}, "
            f"karşılanamayan ihtiyaç {su_hacmini_bicimlendir(tarla[KARSILANMAYAN_IHTIYAC])}. "
            f"Karşılama oranı {oran_metni}. Sulama maliyeti {sayiyi_bicimlendir(tarla[SULAMA_MALIYETI])} TL."
        )
        st.caption("TOPSIS puanı mevcut tarlalar arasındaki göreli önceliği gösterir. Mutlak sulama aciliyeti için saha verileri gerekir.")
