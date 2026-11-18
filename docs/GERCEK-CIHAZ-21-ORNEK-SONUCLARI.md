# Gerçek cihaz örnekleriyle salt okunur kabul (18 Kasım 2026)

Kullanıcının sağladığı `format-research.rar` arşivinde 21 cihaz örneği vardı. Dosyalar yalnızca çalışma ortamında açılarak incelendi; kaynak ZIP'e **eklenmedi**. `real-device-regression.json` her örneğin bayt boyutunu, SHA-256 değerini ve beklenen sonucu tutar. `python -m zapsnap_real_fixture_regression --root <format-research yolu>` dosyaları tekrar sınar; aynı komut Windows'ta `ZapSnap-Gercek-Cihaz-Regresyon.bat` ile çağrılabilir.

- 15 mevcut üretici örneği (Samsung 2, LG 4, Sony 3, Sharp 3, Hisense 1, TCL 1, VDR 1): **15/15 başarılı gerçek ayrıştırma**.
- Philips ChannelMap 125 `MtkChannelList.xml`: **382 kanal**, belirli XML şemasında başarıyla okundu.
- Philips ChannelMap 30 `tv.db`: **1246 kanal**, `channels` tablosunun belirli Android TV şemasında başarıyla okundu.
- Philips `Favorite.xml` ve `list.db`: kanal listesinden ayrı tamamlayıcı veri dosyaları; **tek başına bağımsız kanal okuyucusu yok**. Bu iki dosyanın reddedilmesi beklenir; üyelik ve sıralama uyumu henüz doğrulanmadı.
- Panasonic `svl-cable.db` ve `svl-sat.db`: SQLite olmayan özel ikili yapı; **okuyucu yok**, bilinçli biçimde reddediliyor. Yapısı anlaşılmadan kayıt tahmini yapılmaz.

**Toplam:** 21 dosyanın bütünlüğü doğrulandı, 17 dosyadan kanal okundu, kalan 4 dosya bilinçli biçimde reddedildi. Gerçek örnek regresyonu **21/21 beklenen sonuç** verdi. Bu rakam 21 desteklenen cihaz formatı anlamına gelmez.

## Koruma ve sınırlar

- Bütün okuyucular **salt okunur**; `device_export_supported = False` kalır.
- Kaynak dosyaları değiştirilmedi; regresyon önce SHA-256 eşitliğini denetler ve beklenmeyen veriyi ayrıştırıcıya vermez.
- Kanal isimleri, yayın adresleri, ham veriler ve gerçek örnek baytları kaynağa/GitHub'a eklenmez; rapor yalnız dosya adı ve kanal sayısı içerir.
- Destek marka geneli değildir, yalnızca test edilen şemadır. Windows GUI/EXE ve fiziksel televizyona geri yükleme kabulü **yapılmadı**.
- Gerçek örneklerin üçüncü taraf lisansları ayrıca incelenmeden kaynak paketine ve açık depoya dağıtımı yapılmamalıdır.
