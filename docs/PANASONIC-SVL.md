# Panasonic SVL — salt okunur desteğin sınırları

Aşama 18, daha önce yalnız byte denetimi yapılabilen iki gerçek SVL yedeğini okumaya açar.

| Sabitlenmiş örnek | Dijital kanal | Radyo (servis türü 2) | Diğer dijital | Favori |
|---|---:|---:|---:|---:|
| svl-cable.db | 465 | 161 | 304 | 0 |
| svl-sat.db | 1.187 | 159 | 1.028 | 0 |

Her dosyada 100 boş analog anten yer tutucusu vardır; bunlar kanal listesine alınmaz. Gerçek analog kayıt, tanınmayan ağ türü, eksik/çakışan transponder, bozuk şema ve CRC hatası reddedilir. Uydu örneğindeki 15 boş kanal adı özgün haliyle korunur; uydurma kanal adı verilmez.

## Okuma sözleşmesi

- Zarf imzası, CRC-32/MPEG-2 (bozuk giriş reddi), SQLite başlığı ve sayfa boyutu/sayısı doğrulanır. 8 MiB giriş sınırı vardır. Açılmış görüntü yalnız RAM'de bulunur.
- SVL/TSL tablo sütunları ve dört parçalı transponder anahtarı doğrulanır. İndeks onarılmaz; tablolar salt okunur taranır. SQLite çıktısına da yalnız bu doğrulanmış şema ile izin verilir.
- Cihaz kanal numarası, servis ve ağ kimlikleri, frekans (MHz), radyo türü, şifreleme bayrağı ve pozitif profil favori konumları ayrıştırılır. Özgün alanlar kaynak kayıtlarında korunur. Frekans birimleri doğrulanmış DVB-S/C örneklerine özeldir.
- Ad kodlaması ortak DVB okuyucusuyla çözümlenir; karmaşık üretici kodlamaları için tüm adların kusursuz görüneceği garanti edilmez.
- Sembol oranı, polarizasyon ve orbital pozisyon için değişken ikili delivery alanı yorumlanmaz; tahmin edilmez.
- PSDB başlıklı diğer zarf, DVB-T, gerçek analog, IP, Freesat, farklı frekans birimleri, cihaz geri yazımı ve tüm Panasonic modelleri kapsam dışıdır.

## Doğrulama

Kullanıcının yerel format-research arşivindeki iki dosyanın SHA-256 değerleri mevcut sabit manifestle eşleşti. Referans olarak sabitlenmiş [ChanSort Panasonic format açıklaması ve testleri](https://github.com/PredatH0r/ChanSort/tree/8f9bb2069b3a08f9f3ee09c3d09421fe22b8e987/source/ChanSort.Loader.Panasonic) ve [örnek kanal sayısı testleri](https://github.com/PredatH0r/ChanSort/blob/8f9bb2069b3a08f9f3ee09c3d09421fe22b8e987/source/Test.Loader.Panasonic/PanasonicSvlTest.cs) kullanıldı. ZapSnap okuyucusu Python ve mevcut RAM SQLite altyapısıyla bağımsız uygulanmıştır. Üçüncü taraf örnek veya kaynak kodu depoya eklenmez.

`python -m scripts.regression.zapsnap_real_fixture_regression --root format-research` komutu sabit sayım, radyo sayısı ve favori sayısı beklentilerini; girişlerin işlem öncesi ve sonrasındaki SHA-256 değerlerini kontrol eder.
