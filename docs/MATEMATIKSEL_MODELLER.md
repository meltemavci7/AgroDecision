# AgroDecision Matematiksel Modelleri

Bu belge beş sentetik başlangıç tarlasını, 900 m³ varsayılan rezervi ve dengeli karar profilini kullanır. Hava tahmini uygulanmamıştır. Ara değerler en çok altı ondalık basamağa yuvarlanmıştır. Modelin iç hesapları yuvarlanmamış değerlerle yapılır. TOPSIS ağırlıkları varsayımsaldır. Model gerçek ürün verimini tahmin etmez ve saha doğrulaması yapılmamıştır.

## 1. TOPSIS

$i$ tarla, $j$ ölçüt, $a_{ij}$ ham karar değeri, $u_j$ girilen ağırlık ve $w_j$ etkin ağırlıktır. [Kaynak kodu](../models/topsis.py) · [Hwang ve Yoon](https://doi.org/10.1007/978-3-642-48318-9)

| Ölçüt | Ham değerin tanımı | Yön | Varsayılan ağırlık |
| --- | --- | --- | ---: |
| Nem açığı | $\max(0,\text{hedef nem}-\text{mevcut nem})$, yüzde puan | Yüksek | 0,45 |
| Geçen gün | Son sulamadan geçen gün | Yüksek | 0,25 |
| Hassasiyet | Düşük 1, Orta 2, Yüksek 3 | Yüksek | 0,20 |
| Yağış | Beklenen yağış, mm | Düşük | 0,10 |

Karar Kriterleri ekranında üç alternatif hazır profil daha bulunur. Ölçütler tablodaki sırayla yazıldığında ağırlıklar Kuraklık odaklı planlama için %65, %15, %15, %5, Ürün hassasiyeti odaklı profil için %25, %20, %45, %10, Yağış odaklı planlama için %25, %15, %15, %45’tir. Özel ağırlık girişinde örneğin 2, 1, 1, 0 değerleri %50, %25, %25, %0 olur. [Karar profillerinin kaynak kodu](../karar_kriterleri.py)

Ham ağırlıklar sonlu ve negatif olmamalıdır. Toplamları pozitifse $w_j=u_j/\sum_k u_k$ ile normalize edilir. Karar matrisinde her sütunun normu $N_j=\sqrt{\sum_i a_{ij}^{2}}$ olarak hesaplanır. $N_j>0$ ise $r_{ij}=a_{ij}/N_j$, sıfırsa $r_{ij}=0$ kullanılır. Ağırlıklı matris $v_{ij}=w_jr_{ij}$ olur.

**Ham karar matrisi**

| Tarla | Nem açığı | Geçen gün | Hassasiyet | Yağış |
| --- | ---: | ---: | ---: | ---: |
| Çınar Tarlası | 9 | 4 | 3 | 0 |
| Dereye Bakan Tarla | 7 | 3 | 3 | 1,5 |
| Tepe Tarlası | 3 | 2 | 2 | 3 |
| Kuzey Parseli | 7 | 5 | 2 | 0 |
| Kavak Tarlası | 1 | 1 | 1 | 2 |
| **Sütun normu** | **13,747727** | **7,416198** | **5,196152** | **3,905125** |

**Normalize matris**

| Tarla | Nem açığı | Geçen gün | Hassasiyet | Yağış |
| --- | ---: | ---: | ---: | ---: |
| Çınar Tarlası | 0,654654 | 0,539360 | 0,577350 | 0,000000 |
| Dereye Bakan Tarla | 0,509175 | 0,404520 | 0,577350 | 0,384111 |
| Tepe Tarlası | 0,218218 | 0,269680 | 0,384900 | 0,768221 |
| Kuzey Parseli | 0,509175 | 0,674200 | 0,384900 | 0,000000 |
| Kavak Tarlası | 0,072739 | 0,134840 | 0,192450 | 0,512148 |

**Ağırlıklı normalize matris ve ideal noktalar**

| Tarla veya ideal | Nem açığı | Geçen gün | Hassasiyet | Yağış |
| --- | ---: | ---: | ---: | ---: |
| Çınar Tarlası | 0,294594 | 0,134840 | 0,115470 | 0,000000 |
| Dereye Bakan Tarla | 0,229129 | 0,101130 | 0,115470 | 0,038411 |
| Tepe Tarlası | 0,098198 | 0,067420 | 0,076980 | 0,076822 |
| Kuzey Parseli | 0,229129 | 0,168550 | 0,076980 | 0,000000 |
| Kavak Tarlası | 0,032733 | 0,033710 | 0,038490 | 0,051215 |
| **Pozitif ideal $v^+$** | **0,294594** | **0,168550** | **0,115470** | **0,000000** |
| **Negatif ideal $v^-$** | **0,032733** | **0,033710** | **0,038490** | **0,076822** |

Pozitif ideal her yüksek yönlü sütunun maksimumunu ve yağışın minimumunu kullanır. Negatif ideal ters uçlardan oluşur. Her tarlanın Öklid uzaklığı $D_i^\pm=\sqrt{\sum_j(v_{ij}-v_j^\pm)^2}$, göreli puanı $p_i=D_i^-/(D_i^+ + D_i^-)$ olarak hesaplanır. Payda sıfırsa 0,5 atanır. Puanlar azalan sıraya dizilir ve tam eşitlikler aynı sıra numarasını paylaşır.

| Sıra | Tarla | $D_i^+$ | $D_i^-$ | $p_i$ |
| ---: | --- | ---: | ---: | ---: |
| 1 | Çınar Tarlası | 0,033710 | 0,301042 | 0,899299 |
| 2 | Kuzey Parseli | 0,075942 | 0,253252 | 0,769309 |
| 3 | Dereye Bakan Tarla | 0,101521 | 0,224763 | 0,688856 |
| 4 | Tepe Tarlası | 0,237027 | 0,083088 | 0,259556 |
| 5 | Kavak Tarlası | 0,308710 | 0,025607 | 0,076596 |

## 2. Doğrusal programlama

$x_i$ ayrılan su (m³), $d_i$ ihtiyaç (m³), $R$ rezerv (m³), $c_i$ birim maliyet (TL/m³) ve $B$ etkin bütçe (TL) olsun. Amaç $\max Z=\sum_i p_i x_i$ değerini bulmaktır. SciPy `linprog` en küçük değeri aradığı için birincil katsayılar $-p_i$ olarak verilir. [Kaynak kodu](../models/optimizasyon.py) · [SciPy linprog belgeleri](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.linprog.html)

- Her tarla için $0\le x_i\le d_i$.
- Bütçe kapalıysa $\sum_i x_i=\min(R,\sum_i d_i)$. Öncelik puanları negatif olmadığı için bu eşitlik birincil optimumu korur ve mümkün olan toplam suyu dağıtır.
- Bütçe açıksa $\sum_i x_i\le R$ ve $\sum_i c_ix_i\le B$. Bütçe sıfırsa pozitif maliyetli tarlaların üst sınırı sıfıra çekilir.
- Bütçeli modelde ikinci çözüm $Z=Z^*$ şartıyla toplam tahsisi $\sum_i x_i$ artırmayı dener. Sayısal doğrulama ikinci çözümü kabul etmezse birincil çözüm kullanılır. Her iki amaç bakımından eşdeğer çözümler arasında HiGHS geçerli bir dağılım seçer.

Su açığı $d_i-x_i$, maliyet $c_ix_i$, toplam maliyet $\sum_i c_ix_i$, kalan rezerv $\max(0,R-\sum_i x_i)$ olur. Günlük toplam ihtiyaç pozitif olduğunda karşılanma oranı $100\sum_i x_i/\sum_i d_i$ olarak gösterilir. Amaç değeri öncelik ağırlıklı tahsistir. Maliyet ayrıca hesaplanır.

| Tarla | İhtiyaç (m³) | Birim maliyet (TL/m³) | Varsayılan tahsis / açık (m³) | Varsayılan maliyet (TL) | 1.000 TL tahsis / açık (m³) | 1.000 TL plan maliyeti (TL) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Çınar Tarlası | 290 | 2,40 | 290 / 0 | 696,00 | 290 / 0 | 696,00 |
| Kuzey Parseli | 190 | 2,10 | 190 / 0 | 399,00 | 144,761905 / 45,238095 | 304,00 |
| Dereye Bakan Tarla | 215 | 2,70 | 215 / 0 | 580,50 | 0 / 215 | 0 |
| Tepe Tarlası | 245 | 1,85 | 205 / 40 | 379,25 | 0 / 245 | 0 |
| Kavak Tarlası | 110 | 1,65 | 0 / 110 | 0 | 0 / 110 | 0 |
| **Toplam** | **1.050** | | **900 / 150** | **2.054,75** | **434,761905 / 615,238095** | **1.000,00** |

Bütçesiz örnekte yüksek puanlı tarlalar önce dolduğunda 205 m³ Tepe Tarlası’na kalır. Bütçeli örnekte Çınar Tarlası 696 TL kullanır. Kalan 304 TL ile Kuzey Parseli’ne $304/2{,}10$ m³ ayrılır. Bağımsız doğrulamada beş değişkenli kısıt kümesinin uygun köşeleri tarandı. Dört örnekte elde edilen optimum amaç değerleri uygulama sonuçlarıyla eşleşti.

## 3. What-if analizi

Her senaryo temel tarla tablosunun kopyasından başlar. İhtiyaç ve birim maliyet $d_i'=d_i(1+\Delta_d/100)$ ve $c_i'=c_i(1+\Delta_c/100)$, yağış $r_i'=\max(0,r_i+\Delta_r)$ olarak ayarlanır. $\Delta_r$ mm farkıdır. Yeni rezerv, bütçe ve ağırlıklar senaryoya özeldir. TOPSIS ve doğrusal programlama aynı model işlevleriyle yeniden çalışır. Fark, senaryo sonucu eksi temel sonuçtur. Yüzdesel fark, temel sonuç sıfırdan farklıysa $100(\text{fark})/\text{temel}$ olur. [Kaynak kodu](../models/senaryo.py) · [Gösterge hesabı](../models/analiz.py)

Kuraklık örneği rezervi %30 azaltır ve ihtiyacı %20 artırır. Yağışlı dönem örneği ihtiyacı %20 düşürür. Bu iki örnek doğrudan yağış hücrelerini değiştirmediği için varsayılan sıralama aynı kalır.

| Tarla | Kuraklık ihtiyacı / tahsis / açık (m³) | Kuraklık maliyeti (TL) | Yağışlı dönem ihtiyacı / tahsis / açık (m³) | Yağışlı dönem maliyeti (TL) |
| --- | ---: | ---: | ---: | ---: |
| Çınar Tarlası | 348 / 348 / 0 | 835,20 | 232 / 232 / 0 | 556,80 |
| Kuzey Parseli | 228 / 228 / 0 | 478,80 | 152 / 152 / 0 | 319,20 |
| Dereye Bakan Tarla | 258 / 54 / 204 | 145,80 | 172 / 172 / 0 | 464,40 |
| Tepe Tarlası | 294 / 0 / 294 | 0 | 196 / 196 / 0 | 362,60 |
| Kavak Tarlası | 132 / 0 / 132 | 0 | 88 / 88 / 0 | 145,20 |

| Plan | Rezerv (m³) | İhtiyaç (m³) | Tahsis (m³) | Açık (m³) | Kalan rezerv (m³) | Karşılama | Maliyet (TL) | $Z$ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Varsayılan | 900 | 1.050 | 900 | 150 | 0 | %85,71 | 2.054,75 | 608,278248 |
| 1.000 TL bütçeli | 900 | 1.050 | 434,761905 | 615,238095 | 465,238095 | %41,41 | 1.000,00 | 372,163209 |
| Kuraklık | 630 | 1.260 | 630 | 630 | 0 | %50 | 1.459,80 | 525,556549 |
| Yağışlı dönem | 900 | 840 | 840 | 0 | 60 | %100 | 1.848,20 | 501,668827 |

Dört planın da ilk sırasında Çınar Tarlası vardır. Senaryo karşılaştırma tablosu birinci sırayı paylaşan tüm tarla adlarını ve toplam sulama maliyetini plan özetinden alır.

## 4. Duyarlılık analizi

Alt sınır $L$, üst sınır $U$ ve örnek sayısı $n$ için $s_k=L+k(U-L)/(n-1)$ kullanılır. $k$, 0 ile $n-1$ arasındadır. Arayüz 2–31 örneğe izin verir. Rezerv, bütçe ve maliyet analizlerinde her adımda bir girdi değişir ve tahsis modeli yeniden çözülür. Bütçe kapalıyken birim maliyet değişimi sıralamayı, tahsisi ve $Z$ değerini değiştirmez.

Bir kriterin yeni ağırlığı $q$ olduğunda diğer kriterin etkin ağırlığı $w_j'=(1-q)w_j/\sum_{k\ne\text{seçili}}w_k$ olur. Kalan eski ağırlıkların toplamı sıfırsa her birine $(1-q)/3$ verilir. Her ağırlık adımında TOPSIS yeniden çalışır. Örneğin yağış %40’a çıkarılırsa diğer ağırlıklar %30, %16,6667 ve %13,3333 olur. Varsayılan veriyle 11 adımlı %0–%100 yağış taramasında Çınar Tarlası %0–%90 örneklerinde ilk sıradadır. %100 örneğinde Kuzey Parseli ile birinciliği paylaşır. Bu gözlem, seçilen örnekler arasındaki bir geçişi gösterir. [Kaynak kodu](../models/analiz.py)
