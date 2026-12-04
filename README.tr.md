# AgroDecision

Akademik teslim belgeleri [Proje Mimarisi](docs/PROJE_MIMARISI.md), [Kod Rehberi](docs/KOD_REHBERI.md), [Matematiksel Modeller](docs/MATEMATIKSEL_MODELLER.md) ve [Test Raporu](docs/TEST_RAPORU.md) dosyalarındadır.

AgroDecision, tarım işletmelerinin sınırlı su rezervini günlük sulama ihtiyaçlarıyla karşılaştırmasına yardımcı olan bir Karar Destek Sistemleri dersi projesidir.

## Windows PowerShell ile çalıştırma

AgroDecision klasöründe mevcut sanal ortamın Python yorumlayıcısını kullanın.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Kaynak kod ZIP’ini yeni bir klasöre açtıysanız, PowerShell’de o klasöre geçin. Python 3.14 kuruluysa sanal ortamı oluşturup bağımlılıkları yükleyin.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

SQLite, Python'un standart kütüphanesinde `sqlite3` olarak bulunur.

## Örnek veriler ve hesaplar

`data/tarlalar.csv` beş sentetik tarla kaydı içerir. Uygulama bunları ilk kurulumda `data/tarlalar.sqlite3` dosyasına aktarır ve güncel kayıtları SQLite’tan okur. Günlük su ihtiyacı tarlanın tamamı için m³ cinsindendir. Varsayılan 900 m³ rezerv, başlangıç verisi ve bütçe kapalıyken toplam ihtiyaç 1.050 m³, tahsis 900 m³, açık 150 m³ ve maliyet 2.054,75 TL olur. Günlük Su Açığı kartı, etkin ayarlarla planlanan tahsisten sonra kalan toplam ihtiyacı gösterir.

## Dosya yapısı

| Yol | Görevi |
| --- | --- |
| `app.py` | Streamlit menüsü, özet kartları ve analiz ekranları |
| `arayuz.py` | Gruplu menü, gösterge kartları, ortak grafik stili ve tahsis renkleri |
| `assets/agrodecision.svg` | Su damlasını ve filizi birleştiren özgün marka işareti |
| `assets/arayuz.css` | Kart, panel, menü ve dar ekran düzeni için merkezi stiller |
| `data/tarlalar.csv` | Sentetik tarla kayıtları |
| `tarla_yonetimi.py` | Tarla formları, arama, ürün filtresi ve hava tahmini arayüzü |
| `karar_kriterleri.py` | Oturum ayarları, karar profilleri, etkin ağırlıklar, rezerv ve bütçe |
| `karar_aciklamalari.py` | TOPSIS ara tabloları ve tarla bazında tahsis açıklamaları |
| `senaryo_analizi.py` | Hazır ve özel senaryolar, karşılaştırma, grafikler ve karar kaydı |
| `duyarlilik_analizi.py` | Tek değişkenli analiz ekranı, grafikler ve CSV indirme |
| `services/tarla_deposu.py` | SQLite kurulumu, tarla kayıtları ve girdi doğrulama |
| `services/tarla_verisi.py` | Tarla sütunları, başlangıç CSV’si ve tahmin eşleştirme |
| `services/hava_durumu.py` | Open-Meteo'dan günlük hava tahminini alır |
| `services/karar_gecmisi.py` | Sulama planlarını SQLite ile kaydeder ve listeler |
| `utils/bicimlendirme.py` | Tablolarda sayıları, tarihleri ve boş değerleri Türkçe gösterir |
| `models/topsis.py` | Öncelik ölçütleri, TOPSIS puanı ve tarla sıralaması |
| `models/optimizasyon.py` | Doğrusal programlama ile tarlalara su dağıtımı |
| `models/senaryo.py` | Hazır senaryo kuralları ve mevcut modele gönderilen senaryo girdileri |
| `models/analiz.py` | Plan özetleri, senaryo farkları, duyarlılık örneklemesi ve ağırlık dağıtımı |
| `utils/csv_aktarimi.py` | Excel için UTF-8 BOM, noktalı virgül ve ondalık virgülle CSV |
| `tests/` | Model, servis ve Streamlit AppTest testleri |
| `.streamlit/config.toml` | Yeşil ve beyaz renk teması |
| `requirements.txt` | Sanal ortamda kullanılan paket sürümleri |
| `.gitignore` | Sanal ortam ve yerel önbellek dosyaları için Git kuralları |

## Arayüz ve gezinme

Sol menü **Yönetim**, **Karar Destek** ve **Raporlama** olmak üzere üç gruptur. Analiz ekranlarındaki **Karar ayarlarını aç** kısayolu etkin profili, rezervi ve bütçeyi yönetmek için Karar Kriterleri’ni açar. Etkin seçimler oturum içinde sayfalar arasında korunur.

| Sayfa | Arayüzde öne çıkan alan |
| --- | --- |
| Genel Bakış | Üstte plan bilgileri ve ayar kısayolu. Günlük özette modelin hesapladığı ihtiyaç karşılama oranı için ilerleme çubuğu. |
| Tarla Yönetimi | Arama, ürün filtresi ve **Yeni tarla ekle**. ID ve kayıt tarihleri için **Seçili tarlanın kayıt bilgileri**. |
| Karar Kriterleri | Üstte etkin ayarlar. Taslak alanda hazır profil, kaynak kısıtları, ham ağırlıklar ve normalize ağırlık grafiği. |
| Sulama Öncelik Analizi | En yüksek puan grafikte üstte, eşit puanlı tarlalar aynı sırada. Sıralama tablosunun altında **Hesaplama Detayları**. |
| Su Optimizasyonu | Üstte tahsis ve bütçe kartları ile **Planı karar geçmişine kaydet**. Aşağıda ihtiyaç ve tahsis grafiği, etiketli tahsis durumları ve tarla açıklamaları. |
| Senaryo Analizi | Hazır seçimler, özel senaryo alanı, karşılaştırma tablosu, su dengesi ve maliyet sekmeleri, seçili senaryo kartları. |
| Duyarlılık Analizi | Analiz türü ve aralık girdileri, temel plan referanslı grafik, sıralama geçişleri ve sonuç tablosu. |
| Karar Geçmişi | Filtre paneli, kayıt listesi ve seçili kaydın özeti. Dağıtım başlığının yanında CSV düğmesi, altında model parametreleri. |

Orman yeşili menü ve kırık beyaz içerik zemini, beyaz kartlarla birlikte kullanılır. Grafiklerde su için mavi, amaç ve temel karar vurguları için yeşil kullanılır. Uyarı ve kritik kayıtlar renklerle birlikte metin olarak gösterilir. Yazı tipi yerel sistem sans-serif ailesindendir. Geniş veri tabloları kendi alanlarında yatay kaydırılabilir. AgroDecision akademik bir karar destek prototipidir. Örnek veriler sentetiktir ve saha kullanımı uzman doğrulaması gerektirir.

## Tarla Yönetimi

**Yeni tarla ekle** formu tüm tarla bilgilerini alır. Tarla adına göre arama ve ürün türü filtresi birlikte kullanılabilir. Listeden bir tarla seçip **Düzenle**, **Hava tahmini** veya **Sil** sekmesine geçin. Silme işlemi seçili tarla için onay kutusunun işaretlenmesini gerektirir. Toplam kayıt sayısı ve filtreye uyan kayıt sayısı ekranda ayrı ayrı görünür.

Tarla adları, boşluk ve Türkçe büyük-küçük harf farkları giderilerek yinelenmeye karşı denetlenir. Nem, alan, ihtiyaç, maliyet, sıcaklık ve koordinatlar kayıt öncesinde doğrulanır. Yeni tarlalar için enlem ve boylam gerekir. CSV’den aktarılan tarlalarda başlangıç koordinatları boştur ve gerektiğinde düzenleme formundan kaydedilir.

### Tarla veri tabanı şeması

| Alanlar | Saklama biçimi |
| --- | --- |
| `id` | Artan tamsayı birincil anahtar. Silinen kimlikler tekrar verilmez. |
| `ad`, `urun_turu`, `urun_hassasiyeti` | Tarla adı, ürün ve hassasiyet metinleri |
| `alan`, `mevcut_nem`, `hedef_nem`, `sicaklik`, `beklenen_yagis` | Ölçüm ve hava değerleri |
| `gunluk_su_ihtiyaci`, `son_sulamadan_gecen_gun`, `birim_sulama_maliyeti` | Sulama girdileri. Geçen gün tamsayıdır. |
| `enlem`, `boylam` | Ondalıklı koordinatlar |
| `olusturulma_tarihi`, `guncellenme_tarihi` | Türkiye saat dilimi bilgili ISO tarih-saat değerleri |
| `ad_anahtari`, `hava_kaynagi` | Benzersizlik için normalleştirilmiş ad ve kayıtlı hava verisinin kaynağı |

İlk aktarım ve şema sürümü aynı SQLite işlemi içinde kaydedilir. Son tarla da silinirse veri tabanı boş kalır. Tarla veri tabanı ve karar geçmişi ayrı SQLite dosyalarında tutulur.

## Karar Kriterleri

Hazır profiller arasından seçim yapın veya **Özel ağırlıklar** ile dört ağırlığı girin. Ardından mevcut rezervi belirleyin. Günlük bütçe kısıtını etkinleştirirseniz TL cinsinden bir üst sınır girin. **Karar ayarlarını uygula** düğmesiyle etkinleştirilen ayarlar açık oturumdaki Genel Bakış, TOPSIS, Su Optimizasyonu ve Senaryo Analizi sayfalarında kullanılır. **Varsayılan ayarlara dön** düğmesi dengeli profili, 900 m³ rezervi ve kapalı bütçeyi geri getirir.

| Profil | Nem açığı | Geçen gün | Hassasiyet | Yağış |
| --- | ---: | ---: | ---: | ---: |
| Dengeli planlama | 45 | 25 | 20 | 10 |
| Kuraklık odaklı planlama | 65 | 15 | 15 | 5 |
| Ürün hassasiyeti odaklı | 25 | 20 | 45 | 10 |
| Yağış odaklı planlama | 25 | 15 | 15 | 45 |

Girilen ağırlıkların toplamı pozitif olmalıdır. Her ağırlık sonlu ve sıfır ya da pozitif olmalıdır. Etkin ağırlıklar `wⱼ = uⱼ / Σuₖ` ile hesaplanır ve ekranda yüzde olarak gösterilir. Örneğin 2, 1, 1, 0 girişleri %50, %25, %25 ve %0 olur. Ağırlıklar, bu ders projesi için tanımlanmış varsayımsal karar verici tercihleridir.

## Sulama Öncelik Analizi

Sol menüden **Sulama Öncelik Analizi** sayfasını açarak beş tarlanın TOPSIS puanını ve sırasını görebilirsiniz.

| Ölçüt | Örnek ağırlık | Önceliği artıran değer |
| --- | ---: | --- |
| Nem açığı | %45 | Yüksek |
| Son sulamadan geçen gün | %25 | Yüksek |
| Ürün hassasiyeti | %20 | Yüksek |
| Beklenen yağış | %10 | Düşük |

Nem açığı, hedef nem ile mevcut nem arasındaki farktır. Mevcut nem hedefi karşılıyorsa açık sıfırdır. Hassasiyet düzeyleri düşük, orta ve yüksek için sırasıyla 1, 2 ve 3 olarak kodlanır. Ağırlıklar ders projesi için seçilmiş örnek varsayımlardır.

**Hesaplama Detayları** bölümünde dokuz adım, LaTeX formülleri ve algoritmanın ürettiği tablolar gösterilir. Ham değer `aᵢⱼ` önce vektör normuna bölünür `rᵢⱼ = aᵢⱼ / √Σₖ aₖⱼ²`, sonra etkin ağırlıkla çarpılır `vᵢⱼ = wⱼ rᵢⱼ`. Sıfır normlu sütun sıfır kalır. Pozitif ideal, yüksek yönlü ölçütlerde maksimum ve yağışta minimum değerlerden oluşur. Negatif ideal ters uçları kullanır. İdeallere Öklid uzaklıkları `Dᵢ⁺` ve `Dᵢ⁻` ile göreli puan `pᵢ = Dᵢ⁻ / (Dᵢ⁺ + Dᵢ⁻)` hesaplanır. Payda sıfırsa 0,5 kullanılır. Puanın anlamı mevcut tarlalar arasındaki göreli önceliktir. [Hwang ve Yoon, Çok Ölçütlü Karar Verme](https://doi.org/10.1007/978-3-642-48318-9)

## Su Optimizasyonu

**Su Optimizasyonu** sayfasında rezerv, ihtiyaç, tahsis, açık, karşılama oranı, tahmini maliyet ve amaç değeri görünür. Bütçe etkinse kalan bütçe ve kullanım oranı da gösterilir. **Tarla bazında karar açıklamaları** bölümü puan, nem, yağış, hassasiyet, geçen süre, ihtiyaç, tahsis ve maliyeti gerçek hesaplama değerlerinden açıklar. İhtiyacı sıfır olan tarla için karşılama oranı uygulanamaz. Sıfır bütçede bütçe kullanım oranı da uygulanamaz.

- **Karar değişkeni** her tarlaya ayrılan su miktarıdır (m³).
- **Amaç** her tarlanın TOPSIS puanıyla ağırlıklandırılan toplam su tahsisini en üst düzeye çıkarmaktır.
- **Kısıtlar** her tarla için `0 ≤ xᵢ ≤ dᵢ` ve toplamda `Σxᵢ ≤ R` şeklindedir. Bütçe açıksa `Σcᵢxᵢ ≤ B` eklenir. Bütçe kapalıyken eski hesap, dağıtımı `min(R, Σdᵢ)` olarak sabitler.
- **Tahmini maliyet** her tarlaya ayrılan suyun birim sulama maliyetiyle çarpılması ve sonuçların toplanmasıyla bulunur.

Model SciPy’nin `linprog` işlevi ve HiGHS ile `Σpᵢxᵢ` değerini en üst düzeye çıkarır. Bütçeli planda ikinci çözüm, ilk amaç değeri sabitken `Σxᵢ` değerini artırmayı dener. İki amaç da eşitse çözücü eşdeğer tahsislerden birini seçer. Bütçesiz planda toplam tahsis zaten sabittir. Sayısal tolerans nedeniyle ikinci çözüm doğrulanamazsa birincil optimum kullanılır ve durum ekranda belirtilir. [SciPy doğrusal programlama dokümantasyonu](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.linprog.html)

Başlangıç verisi, dengeli profil, 900 m³ rezerv ve 1.000 TL bütçede Çınar Tarlası’na 290 m³, Kuzey Parseli’ne yaklaşık 144,76 m³ tahsis edilir. Toplam 434,76 m³ su dağıtılır, açık 615,24 m³, kalan rezerv 465,24 m³ ve maliyet 1.000 TL olur. Genel Bakış en yüksek öncelikli tarlayı, plan tarihini, etkin profili ve aynı tahsisten hesaplanan göstergeleri gösterir.

## Senaryo Analizi

Sol menüden **Senaryo Analizi**’ni açın. **Karşılaştırılacak hazır senaryolar** listesinden birden fazla senaryo seçebilirsiniz. **Özel senaryoyu karşılaştırmaya ekle** seçeneği rezerv ve ihtiyaç yüzdesini düzenlemeye açar. **Diğer senaryo ayarları** altında bütçeyi, bütçe etkinliğini, birim maliyet yüzdesini, yağış farkını ve TOPSIS ağırlıklarını bağımsız olarak değiştirebilirsiniz.

Temel plan etkin rezervi, bütçeyi, ağırlıkları ve seçili plan tarihine ait tarla verilerini kullanır. Her senaryo bu veri kümesinin kopyasından hesaplanır. İhtiyaçlar `d′ᵢ = dᵢ(1 + Δd/100)`, maliyetler `c′ᵢ = cᵢ(1 + Δc/100)`, yağış `r′ᵢ = max(0, rᵢ + Δr)` ile güncellenir. İhtiyaç ve maliyet değişiminin alt sınırı −%100’dür. Yeni girdiler aynı TOPSIS ve doğrusal programlama modelleriyle işlenir.

| Hazır senaryo | Temel plana göre değişiklik |
| --- | --- |
| Normal koşullar | Temel ayarlar |
| Kuraklık | Rezerv −%30, ihtiyaç +%20 |
| Yağışlı dönem | İhtiyaç −%20 |
| Ekonomik kriz | Birim maliyet +%40 |
| Su kaynağı artışı | Rezerv +%30 |
| Bütçe kısıntısı | Etkin bütçe −%30. Temel bütçe kapalıysa seçenek gizlenir ve neden açıklanır. |

Başlangıçtaki beş tarla, dengeli ayarlar ve kapalı bütçe için kuraklıkta rezerv **630 m³**, ihtiyaç **1.260 m³**, tahsis **630 m³**, açık **630 m³** olur. Yağışlı dönemde rezerv **900 m³**, ihtiyaç ve tahsis **840 m³**, açık **0 m³** olur. Hazır ayarlar deneysel What-if varsayımlarıdır.

**Temel plana göre farklar** bölümünde `fark = senaryo − temel` ve temel değer sıfırdan farklıysa `yüzdesel fark = 100 × fark / temel` gösterilir. Karşılama oranının mutlak farkı yüzde puandır. Ağırlıklar veya tarla kümesi farklıysa puan ve ağırlıklı amaç değeri farklı ölçeklerde yorumlanabilir. Maliyet, tahsis ve açıkla birlikte değerlendirilir. **Tarla dağılımı ve kayıt için senaryo** listesinden bir sonuç seçerek grafiğini inceleyin veya kararı kaydedin.

## Duyarlılık Analizi

1. Sol menüden **Duyarlılık Analizi**’ni açıp **Su rezervi**, **Günlük bütçe**, **TOPSIS kriter ağırlığı** veya **Birim sulama maliyeti** türünü seçin.
2. Alt ve üst sınırı ve 2–31 arasında adım sayısını girin. Eşit aralıklı örneklerin uç noktaları `alt` ve `üst` değerleridir. `k` numaralı örnek `alt + k × (üst − alt)/(n − 1)` ile bulunur.
3. Kaynak analizlerinde **Grafikte gösterilecek sonuç** listesini kullanın. Grafikte temel plan elmas işaretle, temel bütçe kapalıysa yatay referans çizgisiyle gösterilir. Bütçesiz bir temel planda bütçe duyarlılığı, yalnızca incelenen adımlarda geçici olarak bütçeyi etkinleştirir.
4. Kriter analizinde bir ölçüt seçin. Yeni ağırlık `q` ise diğer her ölçütün ağırlığı `(1 − q) × wⱼ / Σw_diğer` olur. Diğer ağırlıkların toplamı sıfırsa kalan pay üç ölçüte eşit dağıtılır. Her adımda TOPSIS yeniden hesaplanır. Grafik tarla puanlarını, tablo sıraları ve eşit birincileri gösterir.

Varsayılan beş tarlada yağış ağırlığı %0–%100 arasında 11 adımla incelendiğinde %0–%90 örneklerinde Çınar Tarlası ilk sıradadır. %100 örneğinde Çınar Tarlası ile Kuzey Parseli ilk sırayı paylaşır. %90–%100 arasındaki gözlem, bu örneklemeye aittir. Aynı şekilde bütçe grafiğindeki sabit tahsis aralıkları, seçilen örneklerin sonucudur. Bütçe kapalıyken birim maliyet değişimi yalnızca maliyet hesabını etkiler. Duyarlılık tablosu tek değişkenin etkisini gösterir ve etkileşimleri incelemek için çok girdili Senaryo Analizi kullanılabilir.

## Karar Geçmişi

1. **Su Optimizasyonu** veya **Senaryo Analizi** ekranından bir planı inceleyin.
2. **Planı karar geçmişine kaydet** düğmesine basın. Senaryo Analizi’nde **Tarla dağılımı ve kayıt için senaryo** listesinden seçilen plan kaydedilir.
3. **Karar Geçmişi**’nde kayıt tarihi aralığı veya plan türüyle listeyi süzün. Kayıt numarasını seçerek tarla dağılımını ve **Kaydedilen model parametreleri** bölümünü inceleyin.
4. **Tarla dağılımını CSV indir** düğmesi seçilen kaydı dışa aktarır. **Oturumdaki analizleri CSV indir** bölümü bu oturumda en son hesaplanan senaryo karşılaştırmasını ve duyarlılık sonuçlarını sunar. İndirme düğmeleri analiz ekranlarında da bulunur.

Uygulama ilk kayıtta `data/karar_gecmisi.sqlite3` dosyasını oluşturur. `parametreler_json TEXT` alanı etkin ağırlıkları, profili, rezervi, bütçe ayarını, plan tarihini, model sürümünü ve puanları yeniden üretmek için gereken tarla girdilerini saklar. Yeni senaryo kayıtlarında aynı JSON alanına senaryo adı ve temel plana göre ayarlanan parametreler eklenir. Eski satırların içeriği korunur ve o dönemde saklanmayan parametreler **kayıtlı değil** olarak gösterilir. [Python SQLite dokümantasyonu](https://docs.python.org/3/library/sqlite3.html)

## Hava tahmini entegrasyonu

1. **Tarla Yönetimi** sayfasında tarlayı seçin ve **Düzenle** sekmesinden koordinatlarını kaydedin.
2. **Hava tahmini** sekmesinde **Yarının tahminini al** düğmesine basın. Requests, Open-Meteo’ya tarlanın kayıtlı koordinatlarıyla sorgu gönderir. [Open-Meteo Weather Forecast API](https://open-meteo.com/en/docs)
3. Genel Bakış veya analiz ekranlarından birinde **Yarın için tahminli planı hesapla** seçeneğini açın. Bu seçim analiz ekranları arasında geçerlidir.

Varsayılan bugünün planı kayıtlı tarla değerlerini kullanır. Yarın planı seçildiğinde ekran plan tarihini ve tahmin kapsamını gösterir. TOPSIS, yalnızca yarına ait geçerli tahmini bulunan tarlaların yağışını günceller. Diğer tarlalar kayıtlı hava değerlerini kullanır. Günlük ihtiyaç ve diğer sulama girdileri kayıtlı değerlerden başlar. Hava tahmini sıcaklığı gösterir, günlük ihtiyacı yeniden hesaplamaz.

Tahminler açık oturumda tarla kimliğiyle tutulur. Tarla silinmişse, koordinat değişmişse veya tahmin yarına ait değilse tekrar kullanılmaz. **Oturumdaki tahmini kaldır** düğmesiyle tahmini temizleyebilirsiniz. Bağlantı başarısız olursa geçerli değerler korunur.

## Testleri çalıştırma

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

Testler geçici SQLite dosyalarını ve taklit Open-Meteo yanıtlarını kullanır. 900 m³ regresyon testi 1.050 m³ ihtiyacı, 900 m³ tahsisi, 150 m³ açığı ve 2.054,75 TL maliyeti doğrular. Hazır ve özel senaryo, dört duyarlılık türü, sıfır kaynaklar, ağırlık oranları, UTF-8 BOM CSV, tarih ve tür filtreleri ve eski kararların açılması da test edilir.
