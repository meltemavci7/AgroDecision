# AgroDecision Proje Mimarisi

## Amaç ve karar problemi

AgroDecision, tarla bazında günlük sulama önceliğini ve sınırlı suyun dağıtımını incelemek için geliştirilmiş bir akademik karar destek sistemi prototipidir. Karar verici, tarla ve kaynak bilgilerini giren işletme planlayıcısıdır. Karar alternatifleri kayıtlı tarlalardır. Sistem her tarlanın göreli önceliğini hesaplar ve tarla başına ayrılabilecek su miktarını belirler. Kullanıcı planı inceleyebilir, farklı koşulları karşılaştırabilir ve seçtiği kararı kaydedebilir.

TOPSIS ölçütleri nem açığı, son sulamadan geçen gün, ürün hassasiyeti ve beklenen yağıştır. İlk üç ölçütte yüksek, yağışta düşük değer daha yüksek önceliği destekler. Varsayılan ağırlıklar sırasıyla %45, %25, %20 ve %10’dur. Günlük ihtiyaç, rezerv ve isteğe bağlı bütçe su tahsisinin sınırlarını tanımlar. Birim maliyet bütçe hesabında kullanılır. [Matematiksel modeller](MATEMATIKSEL_MODELLER.md)

## Sistem mimarisi

| KDS katmanı | Sorumluluk | Uygulamadaki karşılığı |
| --- | --- | --- |
| Veri yönetimi | Tarla kaydı, sentetik başlangıç verisi, hava tahmini, geçmiş plan ve CSV aktarımı | `services/`, `data/tarlalar.csv`, `utils/csv_aktarimi.py` |
| Model yönetimi | Puan, sıralama, tahsis, senaryo hesaplama ve örnekleme | `models/topsis.py`, `models/optimizasyon.py`, `models/senaryo.py`, `models/analiz.py` |
| Diyalog yönetimi | Menü, oluşturma ve düzenleme formları, ayarlar, grafikler, tablo gösterimi ve indirmeler | `app.py`, `arayuz.py`, `tarla_yonetimi.py`, `karar_kriterleri.py`, `senaryo_analizi.py`, `duyarlilik_analizi.py`, `utils/bicimlendirme.py` |
| Yöntem bilgisi yönetimi | Ölçüt yönleri, ağırlık profilleri, senaryo varsayımları, formüller ve sonuç açıklamaları | Model sabitleri, `karar_kriterleri.py`, `karar_aciklamalari.py` ve bu belgeler |

Yöntem bilgisi, projede kod sabitleri, açıklamalar ve belgeler içinde tutulur. TOPSIS ekranı ara değerleri aynı hesaplama nesnesinden alır. Tahsis açıklamaları model tablosundaki nem, puan, ihtiyaç, tahsis ve maliyet değerleriyle oluşturulur.

## Veri akışı ve dosya ilişkileri

1. `app.py`, `arayuz.sayfayi_hazirla` ile sekiz sayfanın menüsünü kurar. Yönetim ve analiz sayfaları güncel tarla tablosunu `services.tarla_deposu` üzerinden alır. Karar Geçmişi doğrudan geçmiş sorgularını çağırır.
2. İlk açılışta `services/tarla_deposu.py`, sentetik CSV’yi okur ve `tarlalar.sqlite3` içine bir işlemde aktarır. Şema sürümü işareti, tekrar açıldığında aktarımı engeller. Ekleme, düzenleme ve silme tarla kimliğiyle yapılır.
3. Karar Kriterleri etkin ağırlık, rezerv ve bütçeyi Streamlit oturumunda tutar. Hava tahmini, kullanıcının talebiyle kayıtlı enlem ve boylam üzerinden alınır. Analiz ekranları, yarın planı seçilirse tarih ve koordinatları eşleşen tahmini tablonun bir kopyasına uygular.
4. `models/topsis.py` kriterlerden puan üretir. `models/optimizasyon.py` bu puanları, günlük ihtiyaçları ve kaynak kısıtlarını kullanır. Senaryo ve duyarlılık ekranları aynı model işlevlerini farklı girdilerle çağırır.
5. Kullanıcı planı kaydederse `services/karar_gecmisi.py` anlık sonuçları ve mevcut model girdilerini ayrı `karar_gecmisi.sqlite3` dosyasına yazar. Geçmiş, tarla tablosu daha sonra değişse bile kayıt sırasındaki planı gösterir. CSV indirmeleri ekranın hesapladığı veya geçmişten okuduğu tablolardan üretilir.

Sunum aşamasında `utils/bicimlendirme.py` tablolardaki sayı, tarih ve boş değerleri kullanıcıya uygun metne dönüştürür. Bu biçimlendirme model girdilerine ve SQLite kayıtlarına uygulanmaz. Genel Bakış ilerleme çubuğunda toplam tahsisin toplam ihtiyaca oranı kullanılır. Teknik tarla bilgileri, Tarla Yönetimi’nde seçili kaydın açılır bölümünde gösterilir.

## Veri yönetimi ve güvenlik

| Yerel dosya | İçerik |
| --- | --- |
| `data/tarlalar.csv` | Beş sentetik başlangıç tarlası. Koordinat ve kişi bilgisi alanı içermez. |
| `data/tarlalar.sqlite3` | `tarlalar` tablosu. Tarla kimliği, tarla ve ürün, alan, nem, hava, ihtiyaç, maliyet, hassasiyet, koordinat, kaynak etiketi ve zaman bilgileri. |
| `data/karar_gecmisi.sqlite3` | `kararlar` tablosu. Kayıt kimliği ve zamanı, kaynak, rezerv, ihtiyaç değişimi, toplamlar, dağıtım JSON’u ve saklandıysa model parametreleri JSON’u. |

Kullanıcı değerleri SQL’e parametre olarak bağlanır. Dinamik sütun listeleri kod içindeki sabit eşlemelerden gelir. Tarla deposu benzersiz ad anahtarı, alan ve nem sınırları gibi kontrolleri uygulama ve SQLite düzeyinde kullanır. Düzenleme ve silme, kayıt güncellenme zamanını karşılaştırır. Eski karar biçimindeki eksik alanlar geçmiş ekranında kayıtlı değil olarak gösterilir. CSV dışa aktarımı UTF-8 BOM kullanır ve formül gibi yorumlanabilecek veri hücrelerini metin olarak işaretler. SQLite dosyaları yerel olarak saklanır. [Python SQLite belgeleri](https://docs.python.org/3/library/sqlite3.html)

## Teknolojiler ve tercih nedenleri

| Teknoloji | Tercih nedeni |
| --- | --- |
| Python 3.14.3 | Aynı dilde arayüz, veri işleme, servis ve test yazılabilmesi |
| Streamlit 1.68.0 | Formların, tabloların, LaTeX açıklamalarının ve sayfaların Python ile kurulabilmesi |
| Pandas 3.1.2 / NumPy 2.5.5 | Tablo işlemleri, vektör normları, matrisler ve duyarlılık örneklemesi |
| SciPy 1.18.1 | Doğrusal amaç ve kısıtların `linprog` ile çözülmesi |
| Plotly 7.2.0 | Türkçe etiketli, etkileşimli karşılaştırma grafikleri |
| SQLite 3.50.4 | Ayrı bir veri tabanı sunucusu gerektirmeden yerel kayıt ve işlem desteği |
| Requests 2.34.2 | Open-Meteo HTTPS isteği, zaman aşımı ve HTTP hata denetimi |
| unittest / Streamlit AppTest | Model, servis ve kullanıcı akışlarının tekrarlanabilir kontrolü |

## Sınırlılıklar

- Planlama bir güne aittir. Model, ürün verimini tahmin etmez ve saha verileriyle doğrulanmamıştır.
- TOPSIS puanları mevcut alternatif kümesine ve varsayımsal ağırlıklara bağlıdır. Tahsis, öncelik ağırlıklı suyu optimize eder.
- Etkin ayarlar ve hava tahminleri oturuma özeldir. Yarın planında tahmini olmayan tarlalarda kayıtlı hava değerleri kullanılır. Yağış tahmini günlük ihtiyacı kendiliğinden değiştirmez. [Open-Meteo günlük tahmin belgeleri](https://open-meteo.com/en/docs)
- Yerel SQLite dosyalarında uygulama düzeyinde şifreleme veya kullanıcı girişi yoktur. Paylaşımlı üretim kullanımı bu teslimin kapsamı dışındadır.
- Temel erişilebilirlik kararları kaynakta uygulanmıştır. Geniş ve dar ekranların gerçek tarayıcı görünümü son doğrulamada sınanmadı. [Test raporu](TEST_RAPORU.md)
