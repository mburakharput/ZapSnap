# Philips favorileri ve Panasonic SVL ön incelemesi

## Kapsam ve güvenlik

Bu çalışma yalnızca **okuma** içindir. Dosyalara, kurulu uygulamaya ve gerçek televizyona yazma yapılmaz. Kaynak ZIP gerçek kullanıcı/cihaz örneklerini içermez.

## Philips ChannelMap 125 (gerçek dosya)

- Ana kaynak: `MtkChannelList.xml` → **382 kanal**.
- Aynı dizindeki `Favorite.xml` yalnızca geçerli `FavoriteListMAP` şemasıyla okunur.
- Bu doğrulanmış örnekte `UniqueID = <record_id son sayısal bölüm> + "2"` eşleşmesi **207 / 207** favori kaydında sağlanır. Bu **genel Philips standardı** olarak kabul edilmez.
- Liste isimleri UTF-16LE hex kodlarından çözülür, sıra `FavNumber` alanından korunur, boş listeler kaynakta mevcut olabilir.
- Referans eşleşmezse içe alma durur; favori verisi tahmin edilmez.

## Philips ChannelMap 30 (gerçek dosya)

- Ana kaynak: `tv.db` → **1.246 kanal**.
- Aynı dizindeki `list.db` yalnızca doğrulanmış `List`, `TList1-4`, `CList1-4`, `SList1-4` şemasına göre okunur.
- Bu örnekte liste kimlikleri `1–4` anten, `5–8` kablo, `9–12` uydu gruplarını belirtir.
- `channel_id` ile `tv.db.channels._id` eşleştirilir. **26 kanal** favori listelerine bağlıdır.
- Eksik/bozuk veya uyuşmayan eşleştirme güvenli biçimde reddedilir.
- Yan dosya yoksa `favorite_state=unknown` kalır.

## Panasonic SVL (henüz desteklenmiyor)

- `svl-cable.db`: 222.212 bayt, SHA-256 `fad7bc288fb902e1452dfbfce4a59f240a60475f9a0446a8f3612f69ffdaf2a4`.
- `svl-sat.db`: 441.348 bayt, SHA-256 `aea880768feb29da22395cabee8812d709f658c62ca5ae24ed6a914617be903e`.
- Her iki dosya da aynı 16 baytlık başlangıca (`50 cb 7d a0 14 92 ae 43 d3 21 87 e0 6d 90 74 de`) sahip. SQLite değil; mevcut içerik ile alan semantiği ispatlanmadı.
- Bu nedenle Panasonic için kanal isimleri, sayı ve frekans çözümlemesi **yapılmıyor**. İkili dosyadan tahmini kayıt çıkaran okuyucu eklenmedi.

## Doğrulama

`python -m unittest discover -s update_tests -q`

`python -m zapsnap_real_fixture_regression --root <yerel format-research yolu>`

Gerçek cihaz örnekleri yalnızca yerel çalışma/test ortamında tutulur. Cihaza geri yazma bütün bu şemalarda kapalıdır.
