# AgroDecision Kod Rehberi

İlk okuma için `app.py` içindeki `uygulamayi_calistir` işlevinden başlayın. Bir tarla tablosunun önce nereden okunduğunu, sonra hangi hesaplama işlevine verildiğini izleyin. Pandas DataFrame, Python içinde satır ve sütunlarla çalışmayı sağlayan bir tablodur. Bu projede çoğu model bir DataFrame alır ve sonuç sütunları eklenmiş yeni bir DataFrame döndürür. Ekran işlevlerinin çıktısı ise genellikle Streamlit bileşenleridir. Adı alt çizgiyle başlayan işlevler kendi dosyasındaki akışa yardımcı olur.

## app.py

Uygulamanın giriş noktasıdır. `uygulamayi_calistir()` menüyü alır, sayfayı seçer ve ilgili işlevi çağırır. Karar Kriterleri ve Karar Geçmişi, tarla tablosu okunmadan açılabilir. Diğer sayfalar tarla deposunu kullanır.

| İşlev | Girdi ve çıktı |
| --- | --- |
| `oran_metni(pay, toplam)` | Sayısal pay ve toplamdan yüzde metni üretir. Toplam sıfırsa uygulanamaz sonucunu verir. |
| `genel_bakisi_goster(tarlalar, ayarlar)` | Güncel tarla tablosundan model özetini, kartları ve grafikleri gösterir. Toplam ihtiyaç pozitifse karşılama oranını tahsisten hesaplayıp ilerleme çubuğunda gösterir. |
| `sulama_onceligini_goster(tarlalar, ayarlar)` | TOPSIS ayrıntı nesnesini kullanır. En yüksek puan grafikte üstte yer alır ve eşit sıralar korunur. Tabloyu ve dokuz adımlı hesaplama ayrıntılarını gösterir. |
| `su_optimizasyonunu_goster(tarlalar, ayarlar)` | Modeli çözerek dağıtım, açığı, maliyeti, kısıtları ve tarla açıklamalarını sunar. |
| `plan_kaydetme_dugmesini_goster(...)` | Plan, etkin ayarlar ve isteğe bağlı senaryo bilgileriyle kaydetme düğmesi ve sonuç mesajı oluşturur. |
| `karar_gecmisini_goster()` | SQLite geçmişini okur. Tarih ve tür filtreleri, kayıt özeti, detaylar ve CSV düğmeleri üretir. |
| `_plan_tarihi_secimini_sakla()` | Yarın planı seçimini Streamlit oturumunda tutar. |
| `plan_verisini_hazirla(tarlalar, tahminler)` | Tarih seçimi ve geçerli tahminlerle analiz tablosu üretir. Plan tarihini bir sütun olarak ekler. |

## arayuz.py

Arayüz paletini, menü gruplarını ve tekrar kullanılan çizim kurallarını tanımlar. `sayfayi_hazirla()` SVG ve CSS dosyalarını yükler, menüyü çizer ve seçili sayfanın adını döndürür. `_menu_secimini_sakla(anahtar)` seçili bölümü oturumdan okur. `karar_kriterlerine_git()` kısayolun hedefini değiştirir. `gosterge_kartlari(kartlar, anahtar, sutun_sayisi=…)` etiket, değer ve ikon üçlülerini kartlara dönüştürür. `grafik_goster(figur, ...)` bir Plotly grafiğine ortak stili uygular ve Streamlit’te gösterir. `tarla_cubuklari(tablo, sutunlar, eksen, renkler, anahtar=…)` yatay karşılaştırma grafiği kurar. `tahsis_renk_stili(durum)` tahsis metni için renk stili döndürür.

## tarla_yonetimi.py

Tarla ekleme, düzenleme, arama, ürün filtresi, tahmin görüntüleme ve onaylı silme arayüzüdür. `tarla_yonetimini_goster(tarlalar, tahminler)` tarla tablosunu ve seçili kaydın bölümünü çizer. Tarla ID ve kayıt tarihlerini **Seçili tarlanın kayıt bilgileri** bölümünde gösterir. `_tarla_formu(form_id, mevcut=None)` yeni veya mevcut tarla bilgilerini forma bağlar. `_sayisal_alan(sutun, alan, baslangic, form_id)` tek bir sayı kutusunun seçili değerini döndürür. `_silme_formu(tarla)` onaydan sonra kimlik ve güncellenme zamanı ile depoyu çağırır. `_hava_tahminini_goster(tarla, tahminler)` kaynak etiketi, tarih ve alınan tahmini sunar. `oturum_tahminlerini_guncelle(tarlalar)` yarın için geçerli tahmin sözlüğünü döndürür ve oturumda tutar.

## karar_kriterleri.py

`KararAyarlari` sınıfı etkin profil, ağırlıklar, rezerv, bütçe ve özel ağırlık girişlerini taşır. `etkin_ayarlari_getir()` mevcut ayarı döndürür veya varsayılanı oluşturur. `_ayarlari_sifirla()` varsayılan profili, 900 m³ rezervi ve kapalı bütçeyi yükler. `agirlik_tablosu(agirliklar)` yüzdeleri ve kriter yönlerini gösteren satırlar üretir. `karar_kriterlerini_goster(ayarlar)` geçici form değerlerini etkin ayarlardan ayırır. Uygulama düğmesine basılınca doğrulanmış ayarlar oturuma yazılır.

## karar_aciklamalari.py

`topsis_adimlarini_goster(detay)` modelin `TopsisSonucu` nesnesindeki matrisleri ve puanları dokuz bölümde, LaTeX formülleriyle gösterir. `tahsis_aciklamalarini_goster(plan)` seçilen tarlanın sonuç satırından nem, puan, sıra, yağış, su ve maliyet açıklamasını üretir. Sayısal algoritmalar `models/` altında çalışır.

## senaryo_analizi.py

Hazır ve özel senaryoların aynı sayfada karşılaştırılmasını sağlar. `_ozel_senaryo_girdileri(temel)` kullanıcı girdilerinden yeni ayar nesnesi üretir. `_gosterge_metni(ad, deger)` değerleri ekrana uygun biçimlendirir. `karsilastirma_tablolari(ozetler)` temel plan ile senaryolardan bir özet ve bir fark tablosu döndürür. `_senaryo_yorumu(temel, sonuc)` gerçek sonuç farklarından açıklama metni çıkarır. `_kayit_parametreleri(temel, ayarlar)` geçmişe eklenecek senaryo adı ve değişiklik sözlüğünü üretir. `senaryo_analizini_goster(tarlalar, ayarlar, kaydetme_dugmesi)` modelleri çalıştırır, grafik ve CSV’yi sunar ve seçilen planı `app.py` içindeki kaydetme işlevine verir.

## duyarlilik_analizi.py

`_araligi_gir(tur, birim, alt, ust, en_az, en_cok)` sayı kutularından örnekleme değerlerini döndürür. `_agirlik_sonuclarini_goster(tarlalar, temel, temel_plan)` puan eğrilerini, lider değişim aralıklarını ve kriter sonuç tablosunu üretir. `_kaynak_sonuclarini_goster(tarlalar, temel, temel_plan, tur)` rezerv, bütçe veya maliyet sonuçlarını hesaplatır ve tablo döndürür. `_kaynak_yorumu(...)` adımlardan kısa bir açıklama yazar. `duyarlilik_analizini_goster(tarlalar, ayarlar)` seçili analizi çalıştırır ve tablonun CSV indirmesini verir.

## models/topsis.py

`OLCUTLER` ölçüt sırasını, varsayılan ağırlıkları ve yönleri tutar. `agirliklari_normalize_et(agirliklar=None)` ölçüt adlarıyla eşleşen, toplamı bire normalize edilmiş bir sözlük döndürür. `topsis_detaylarini_hesapla(tarlalar, agirliklar=None)` nem açığı ve hassasiyet kodunu çıkarır, vektör normuyla normalize eder, ağırlıkları çarpar ve iki ideale uzaklığı hesaplar. Çıktı `TopsisSonucu` sınıfıdır. Bu sınıf sıralamayı, ham ve işlenmiş matrisleri, idealleri, uzaklıkları ve ağırlıkları taşır. `sulama_onceligini_hesapla(...)` aynı nesneden sadece sıralama tablosunu döndürür.

## models/optimizasyon.py

`kaynaklari_dogrula(su_rezervi, butce)` sonlu ve negatif olmayan kaynak değerlerini denetler. `su_dagitimini_hesapla(tarlalar, su_rezervi, agirliklar=…, butce=…)` TOPSIS puanlarını alır, HiGHS için katsayı ve sınırları kurar, SciPy `linprog` ile çözer. Bütçe etkinse birincil optimumda toplam tahsisi artıran ikinci çözümü dener. Çıktı tarla başına tahsis, açık, maliyet, karşılama oranı ve durum sütunlarını içerir. Amaç değeri ve çözüm durumu DataFrame’in `attrs` alanına yazılır.

## models/senaryo.py

`SenaryoAyarlari` sınıfı adı, kaynak sınırlarını, ağırlıkları ve ihtiyaç, maliyet, yağış değişimlerini taşır. `hazir_senaryo_olustur(ad, temel)` hazır kuralı uygulayan yeni ayar nesnesi üretir. `senaryo_planini_hesapla(tarlalar, ayarlar)` tarla tablosunun kopyasındaki üç değeri güncelleyip tahsis modeline verir. `senaryo_planlarini_hesapla(...)` temel ve özel planı birlikte döndüren yardımcı giriş noktasıdır.

## models/analiz.py

| İşlev | Girdi ve çıktı |
| --- | --- |
| `birinciler(plan)` | Birinci sırayı paylaşan tarla adlarının demeti. |
| `plan_ozeti(plan, ayarlar)` | Plan ve etkin ayarlardan toplam gösterge sözlüğü. |
| `gosterge_farki(temel, senaryo)` | Sayısal fark ve tanımlıysa yüzdesel fark. |
| `ornekleme_degerleri(en_az, en_cok, adim_sayisi)` | Alt ve üst uçları içeren eşit aralıklı sayılar. |
| `agirliklari_dagit(agirliklar, olcut, yeni_agirlik)` | Diğer kriterlerin oranını koruyan yeni ağırlık sözlüğü. |
| `agirlik_duyarliligi(tarlalar, temel, olcut, degerler)` | Her adımda TOPSIS puan ve sıralama tablosu ile lider listesi. |
| `kaynak_duyarliligi(tarlalar, temel, alan, degerler)` | Her örnek için tek girdisi değişmiş tahsis planlarının gösterge tablosu. |

## services/tarla_verisi.py

Ortak Türkçe sütun adlarını ve başlangıç CSV yolunu tanımlar. `ornek_tarlalari_yukle()` CSV’yi UTF-8 DataFrame olarak döndürür. `gecerli_tahminler(tarlalar, tahminler, tarih)` yalnızca tarla kimliği, tarih ve koordinatları eşleşen tahminleri döndürür. `hava_tahminlerini_uygula(tarlalar, tahminler, tarih)` eşleşen değerleri kopyaya yazar, uygun tahmin yoksa tabloyu olduğu gibi verir.

## services/tarla_deposu.py

`arama_metni(metin)` Türkçe ad ve arama için standart metin döndürür. `_sayisal_deger(bilgiler, alan)` bir form alanını sonlu sayıya çevirir. `tarla_bilgilerini_dogrula(bilgiler, koordinat_zorunlu=…)` geçerli değer sözlüğü döndürür veya açıklayıcı hata üretir. `_kayit_zamani()` Türkiye saatindeki kayıt zamanını, `_ekleme_degerleri(...)` ise SQL parametrelerini üretir. `_veritabanini_hazirla(baglanti)` ilk şemayı ve sentetik satırları işlem içinde yazar. `_baglan()` bağlantıyı açan ve kapatan bağlam yöneticisidir. `tarlalari_yukle()` Türkçe sütun adlarıyla bir tablo döndürür. `tarla_ekle(bilgiler)` yeni kimliği verir. `tarla_guncelle(tarla_id, bilgiler, onceki_guncellenme)` ve `tarla_sil(tarla_id, onceki_guncellenme)` geçerli kayıt üzerinde yazma işlemi yapar ve çakışmada hata bildirir.

## services/hava_durumu.py

`HavaTahmini` sınıfı tarih, sıcaklık, yağış ve koordinatları taşır. `bugunun_tarihi()` Türkiye saatine göre gün döndürür. `yarinin_tahminini_getir(enlem, boylam)` koordinat sınırlarını denetler, Open-Meteo’ya yarının günlük tahmini için istek gönderir, beklenen tarih ve sayıları doğrular. Başarıda tahmin nesnesi, bağlantı veya yanıt hatasında açıklayıcı hata üretir.

## services/karar_gecmisi.py

`_parametre_sutunu_var(baglanti)` şema kontrolü yapar. `karari_kaydet(kaynak, plan, su_rezervi, ihtiyac_degisim_yuzdesi, parametreler=…)` planı ve girdileri JSON olarak saklar, gerekli şema uyarlamasını aynı işlemde yapar ve kayıt kimliğini döndürür. `kararlari_listele()` kayıt özetlerini en yeniden eskiye sıralar. `karar_planini_getir(karar_id)` tarla satırlarını, `karar_parametrelerini_getir(karar_id)` ise parametre sözlüğünü veya eski kayıtlarda boş sonucu döndürür.

## utils/bicimlendirme.py

Streamlit ekranları bu dosyayı kullanır. Model değerleri hesaplama boyunca sayısal olarak kalır.

| İşlev | Girdi ve çıktı |
| --- | --- |
| `sayiyi_bicimlendir(deger, ondalik=2, sabit=False)` | Sayıyı Türkçe binlik ve ondalık ayırıcılarla metne çevirir. `sabit` açıksa ondalık basamakları tamamlar. |
| `su_hacmini_bicimlendir(hacim)` | Sayısal su hacminden m³ birimli metin üretir. |
| `tarihi_bicimlendir(deger, saat=False)` | ISO tarihini `GG.AA.YYYY` biçimine çevirir. Saat dilimi bulunan zamanları Türkiye saatine dönüştürür ve istenirse saati ekler. |
| `gostergeyi_bicimlendir(baslik, deger, bos_metin=…)` | Ölçü birimi ve sütun başlığına göre uygun sayı biçimini veya boş değer açıklamasını seçer. |
| `tabloyu_bicimlendir(veri, bos_metinler=None, ara_hesap=False)` | Verinin bir kopyasını kullanarak Streamlit’e biçimlendirilmiş Pandas Styler nesnesi verir. Sayısal sütunlar mümkün olduğunda sayısal sıralamayı korur. |

## utils/csv_aktarimi.py

`_hucre_metnini_koru(deger)` formül gibi yorumlanabilecek metinleri apostrof ile işaretler. Sayısal değerler aynı türde kalır. `excel_csv(tablo)` başlıkları koruyarak bir dışa aktarma kopyası üretir ve UTF-8 BOM, noktalı virgül ve ondalık virgül kullanan baytları döndürür.

## tests/__init__.py

Test klasörünün Python paketi olarak içe aktarılmasını sağlar. Sınıf veya işlev tanımlamaz.

## tests/destek.py

`tarla_bilgileri(ad=…)` sentetik girdilerle örnek bir form sözlüğü döndürür. `sayfaya_git(uygulama, sayfa)` AppTest menüsünde ilgili grubu seçip uygulamayı tekrar çalıştırır. `GeciciVeritabaniTesti.setUp()` her test için ayrı bir dizin oluşturup tarla ve karar yollarını geçici kopyalara yönlendirir. Test bitince bu dizin temizlenir.

## tests/test_modeller.py

`TopsisTesti` sıralamayı, eşitlikleri, tek veya boş tabloyu ve hatalı ölçütleri inceler. `OptimizasyonTesti` 900 m³ örneğini, farklı rezervleri ve kısıtları doğrular. `SenaryoTesti` ihtiyaç artışı, azalışı, sıfırlanması ve geçersiz senaryoyu test eder. Test işlevleri sentetik tabloyu model işlevlerine verir ve beklenen sayılarla karşılaştırır.

## tests/test_karar_motoru.py

`DinamikTopsisTesti` varsayılan ve özel ağırlıkları, normalizasyonu ve ara matrisleri kontrol eder. `ButceliTahsisTesti` sıfır, düşük ve yeterli bütçeyi, sıfır maliyetli tarlayı, eşit puanı ve iki aşamalı çözümü dener. `ParametreKaydiTesti` geçici SQLite dosyasında eski şemadan geçişi, kaydedilen girdilerle planı yeniden üretmeyi ve eski kaydı korumayı denetler.

## tests/test_servisler.py

`TarlaDeposuTesti` aktarım, eşzamanlı ilk kurulum, geçersiz girdi, düzenleme ve silmeyi geçici veri tabanında çalıştırır. `KararGecmisiTesti` SQLite kaydı, okuma ve önceki JSON biçimini kontrol eder. `HavaServisiTesti` dış ağ yerine taklit HTTP yanıtı veya hatası kullanır. Testlerin çıktısı unittest başarı, hata veya başarısızlık sonucudur.

## tests/test_senaryo_duyarlilik.py

`SenaryoModeliTesti` hazır ve özel varsayımlar, birikmeme, sıfır kaynak, maliyet ve yağış farkı ve CSV metni denetimlerini yapar. `DuyarlilikModeliTesti` ağırlık oranlarını, eşit liderleri, örneklemeyi ve normal modelle uyumu kontrol eder. `AsamaDortArayuzTesti` sayfaları açar, göstergeleri ve oturum CSV çıktısını okur, filtreleri ve geçici karar kayıtlarını sınar. `csv_oku(veri)` BOM’u denetleyip CSV baytlarını tablo olarak döndürür.

## tests/test_uygulama.py

`UygulamaTesti`, geçici veri tabanlarıyla Streamlit uygulamasını başlatır. `sayfayi_ac(sayfa)`, `dugme(etiket)`, `secim(etiket)` ve `arama_alani()` testlerin menü veya bileşenlere ulaşmasını sağlar. `optimizasyonu_kontrol_et(...)` tablodaki ve kartlardaki hesaplanmış değerleri beklenen sonuçlarla karşılaştırır. Test işlevleri sekiz sayfayı, tarla işlemlerini, geçmişi, tarihli tahmin seçimini ve karar ayarlarını sınar. `test_tablo_gosterimi_ve_ihtiyaci_olmayan_tarla()` sıfır ihtiyacı olan geçici bir tarla ekleyip gizlenen sütunları, ham birim maliyeti ve kullanıcıya gösterilen değerleri karşılaştırır.

## Algoritmayı sözlü olarak izlemek

İlk olarak `models/topsis.py` içindeki ham, normalize ve ağırlıklı tabloları açıklayın. Sonra `models/optimizasyon.py` içinde bu puanların nasıl amaç katsayılarına dönüştüğünü gösterin. Son olarak `models/senaryo.py` ile `models/analiz.py` dosyalarında aynı hesapların başka girdilerle nasıl yeniden çağrıldığını izleyin. [Sayısal örnek](MATEMATIKSEL_MODELLER.md)
