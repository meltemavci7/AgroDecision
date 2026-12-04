# AgroDecision Son Teknik Doğrulama

**Tarih** · 4 Aralık 2026  
**Ortam** · Windows, Python 3.14.3, Streamlit 1.68.0, SQLite 3.50.4

## Otomatik testler

Son görsel iyileştirmeleri içeren kaynakta 70 test çalıştırıldı. 70 test başarılı oldu. Başarısız, hatalı ve atlanan test sayısı sıfırdır.

| Test dosyası | Sayı | Beklenen sonuç | Gerçekleşen sonuç |
| --- | ---: | --- | --- |
| `test_modeller.py` | 14 | Temel puanlar, sıra, 900 m³ tahsis, kısıtlar ve temel senaryolar tutarlı çalışır. Boş ve geçersiz girdiler yakalanır. | 14 başarılı |
| `test_karar_motoru.py` | 13 | Ağırlıklar ve ara matrisler tutarlıdır. Bütçeli çözüm sınırları korur. Eski SQLite şeması ve kayıtlar okunur. | 13 başarılı |
| `test_servisler.py` | 15 | Tarla işlemleri, tekrar açılış ve eşzamanlı başlangıç güvenlidir. HTTP hatası, zaman aşımı, bozuk yanıt ve sayısal taşma yakalanır. | 15 başarılı |
| `test_uygulama.py` | 11 | Sekiz sayfa, formlar, ayarlar, geçmiş ve boş veri durumu çalışır. Sıralama grafiği eşit liderleri korur, ilerleme çubuğu model oranını alır ve sayılar doğru biçimde gösterilir. | 11 başarılı |
| `test_senaryo_duyarlilik.py` | 17 | Hazır ve özel senaryo, dört duyarlılık türü, filtreler, geçmiş ve CSV içeriği beklenen sonuçları verir. | 17 başarılı |

Testler geçici SQLite dosyaları ve taklit HTTP yanıtlarıyla çalışır. AppTest, bileşenlere iletilen değerleri ve Plotly eksen ayarını kontrol eder. Varsayılan ilerleme çubuğu %85,71 metnini gösterir. Yeni görünüm regresyonu, birim maliyetin hesap için 2,1254 olarak kaldığını ve tabloya 2,13 olarak iletildiğini, sıfır su ihtiyacında karşılama oranının Uygulanamaz olduğunu ve teknik tarla sütunlarının ana görünümden çıkarıldığını doğrular.

## Bağımsız teknik kontroller

| Kontrol | Beklenen | Gerçekleşen |
| --- | --- | --- |
| Bağımlılık denetimi | `pip check` çakışma veya eksik paket bildirmez. | Sorun bildirmedi. |
| TOPSIS | Elle kurulan karar sütunlarından hesaplanan uzaklık ve puanlar modelle eşleşir. | Beş puan bağımsız matematik hesabıyla eşleşti. |
| Doğrusal programlama | Çözümler rezerv, ihtiyaç ve etkin bütçeye uyar; amaç optimumdur. | Dört örnek için bağımsız köşe taraması aynı amaç değerlerini ve ikinci amaçta aynı toplam tahsisi doğruladı. |
| Varsayılan regresyon | 1.050 m³ ihtiyaç, 900 m³ tahsis, 150 m³ açık, 2.054,75 TL maliyet. | Dört değer eşleşti. |
| 1.000 TL bütçe | Maliyet bütçeyi aşmaz. Rezervin tamamını kullanmak zorunlu değildir. | 434,761905 m³ tahsis ve 1.000 TL maliyet. |
| What-if ve duyarlılık | Her girdi değişiminde gerçek model çağrılır. Temel veri korunur. | Kuraklıkta 630 m³ tahsis ve 630 m³ açık. Yağışlı dönemde 840 m³ tahsis ve sıfır açık. Duyarlılık örnekleri aynı modelle eşleşti. |
| SQLite dosya bütünlüğü | Var olan her iki veri tabanında `PRAGMA integrity_check` değeri `ok` olur. | İki sonuç da `ok`. Karar kayıtları 1 ve 2 salt okunur incelemede yerindeydi. |
| Kullanıcı verilerinin korunması | CSV ve iki gerçek SQLite dosyası aynı içerikte kalır. | Kontrol öncesi ve sonrası SHA-256 özetleri eşleşti. |
| Kaynak incelemesi | Ekran sonuçları model ve veri kaynağından gelir. | 900 m³ bir varsayılan giriş. Örnek sonuçlar belgelerde ve testlerde yer alır. Uygulamadaki sonuç kartları güncel model çıktısını okur. |
| CSV içeriği | Türkçe karakterler, UTF-8 BOM, ondalık virgül ve negatif sayılar korunur. | Baytlar ve geri okunan değerler doğrulandı. Formül benzeri metin hücresi dışa aktarılan kopyada işaretlendi. |

## Kaynak incelemesi ve önceki düzeltmeler

Güncel Python dosyalarında AST tabanlı import taraması ve ekranların çağrı akışı incelendi. Kullanılmayan import adayı, sabitlenmiş ekran sonucu veya düzeltme gerektiren yeni kod tekrarı bulunmadı. Son doğrulamada dokümantasyon ve teslim paketi güncellendi.

- Önceki doğrulamada duyarlılık ekranından kullanılmayan Pandas içe aktarımı kaldırıldı.
- Tarla tablosunun şeması eksik olduğunda Pandas okuma hatası, uygulama ekranında açıklayıcı Türkçe mesaja dönüştürülüyor.
- Open-Meteo yanıtındaki sayısal taşma, geçersiz yanıt olarak işleniyor.
- Tarla adı ve benzeri metinlerin elektronik tabloda formül gibi yorumlanma riski dışa aktarılan hücrede azaltıldı. Negatif sayısal farklar sayı olarak kalır. [OWASP CSV güvenlik rehberi](https://cornucopia.owasp.org/taxonomy/asvs-5.0/01-encoding-and-sanitization/02-injection-prevention)

## Doğrulanmayanlar ve sınırlar

Bu aşamada gerçek tarayıcıda geniş ve dar ekran düzeni, klavye odağı, CSS ve LaTeX çizimi ve indirme etkileşimi sınanmadı. Microsoft Excel’de elle açma ve yeniden kaydetme sonrası CSV davranışı ayrıca sınanmadı. Open-Meteo canlı bağlantısı bu aşamada yeniden denenmedi. API testlerinde kontrollü yanıtlar kullanıldı. Saha doğrulaması yapılmadı. [Mimari ve sınırlılıklar](PROJE_MIMARISI.md)

## Tekrar çalıştırma

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B -m pip check
```
