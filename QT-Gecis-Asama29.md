# Aşama 29 — LG eski ACT TLL modelleri

Altı yeni salt okunur ikili profil: firmware uzunluğu ve imzası, kanal kayıt boyutu,
blok düzeni ve model son eki doğrulanır. Analog kablo ve DVB-C aktif servisleri alınır.
Kanal numarası, DVB servis/taşıma/ağ kimlikleri, TV/radyo türü, favori üyeliği,
kilit, atlama ve gizleme bayrakları okunur. Dijital frekans kHz'den MHz'ye çevrilir.
PN6500 için video PID alanı doğrulanmadığından eklenmez. LT380H'nin 72 baytlık
otel TV ek kayıtları yalnızca yapı/boyut bakımından doğrulanır, kanal olarak alınmaz.

| Gerçek profil | Analog | DVB-C | Radyo (DVB-C içinde) | Favori |
|---|---:|---:|---:|---:|
| LK450 | 34 | 438 | 128 | 200 |
| LT380H | 30 | 339 | 104 | 0 |
| LW4500 | 31 | 432 | 94 | 0 |
| LX9500 | 37 | 512 | 151 | 0 |
| PN6500 | 0 | 223 | 19 | 0 |
| PT353 | 50 | 136 | 13 | 38 |
| Toplam | 182 | 2080 | 509 | 238 |

2.262 etkin kayıt doğrulandı. ChanSort test korpusu, sabit commit
`8f9bb2069b3a08f9f3ee09c3d09421fe22b8e987`, `source/Test.Loader.LG/Binary`.
Her TLL ve eşleşen bağımsız CSV referansının Git blob SHA değeri doğrulandı.
Referans karşılaştırması birleşik kanal numarası, yayın türü, DVB kimlikleri,
favori üyeliği ve kilit/atlama/gizleme bayraklarını içerir; kaynak dosya baytları değişmez.
Kanal adı kodlaması ve analog frekans bağımsız karşılaştırmanın kapsamı değildir.
Bu profillerde dolu DVB-T/S, favori sırası, şifreleme, firmware CRC doğrulaması
ve cihaza geri yazma doğrulanmadı. Başka firmware'ler destekleniyormuş gibi gösterilmez.

Sabit örnek manifesti: `data/lg-act-extra-regression.json`. Örneklerin kendileri
depoya eklenmez. Manifestteki TLL ve CSV adlarını aynı yerel klasörde koruyun:

```sh
python -m zapsnap_real_fixture_regression --root PATH --lg-act-extra
python -m unittest tests.devices.test_lg_act_extra -v
```

Yerel sonuç: 70/70 cihaz örnek regresyonu, 6/6 yeni gerçek TLL+CSV karşılaştırması,
5/5 yeni birim testi. Dünya kataloğu: 209 uydu/bant ve 3.293 transponder.
Genel test 440: 424 başarılı, 10 atlandı, 6 önceki Tk ekran ortamı hatası.
Windows/PySide6 gerçek pencere testi yapılmadı.
