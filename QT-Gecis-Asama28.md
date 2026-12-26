# Aşama 28 — Philips ChannelMap 30 bütün yedek

Orijinal `chanLst.bin` dosyasını açın veya aynı ChannelList yapısını ZIP olarak seçin.
Okuyucu yalnız doğrulanan 30.1 profilinde `CableDb.bin`, `SatelliteDb.bin`,
boş `TerrestrialDb.bin`, üç ChannelMaps SQLite tablosu, `tv.db` ve `list.db`
dosyalarını bellekte salt okunur birleştirir. Birleşik yedek SHA-256 bilgisi korunur.

- 449 DVB-C, 454 DVB-S, 343 DVB-S2 (1.246 toplam), 224 radyo, 26 favori.
- İkili kayıt kimliği ile Android _id, program numarası, yayın türü, ONID/TSID/SID ve
  hizmet türü bire bir eşleştirilir. Kablo haritasının frekans ve sırası da doğrulanır.
  Favori üyelikleri doğru yayın listesine ait olmalı, sıra değerleri sonlu ve benzersiz olmalıdır.
- Gerçek örnekte `tv.db` CRC manifestle uyuşmaz. Bu tek istisna açıkça raporlanır;
  ikili ve Android servis kimlikleri/sıraları/türleri bire bir eşleşmediğinde yedek reddedilir.
  Diğer gerekli manifestli veritabanlarının CRC kontrolü zorunludur.
  Manifest ikili servis dosyaları için CRC içermez; yapısal ve çapraz kontroller uygulanır.
- İki Android gösterim adı farkı, altı kablo haritası gösterim adı farkı ve yalnız haritada
  bulunan bir kayıt raporlanır; ikili aktif kanal listesi temel alınır, fazladan kayıt üretilmez.
  Ham Android adı ayrı saklanır. Favoriler Android/list.db eşleştirmesinden alınır.
- Dolu karasal, analog, dolu uydu eşlikçi haritası ve 2.x/11/25/45 sürümleri hâlâ doğrulanmadı.
  Tekil CableDb.bin/SatelliteDb.bin açıldığında favori bilinmez. Cihaz geri yazması kapalıdır.

## Gerçek örnek

ChanSort test korpusu, commit `8f9bb2069b3a08f9f3ee09c3d09421fe22b8e987`,
`source/Test.Loader.Philips/TestFiles/ChannelMap_30/ChannelList`.
Dokuz orijinal üyenin Git blob SHA değerleri doğrulandı. Dosyalar depoya eklenmez.
`data/philips-map30-bundle-regression.json` manifesti üyelerin ve oluşturulan ZIP'in
SHA-256 değerlerini içerir. ZIP_STORED ve Python ZipInfo varsayılan 1980-01-01
tarihi, manifestteki üye sırası ve ChannelList/ öneki kullanılır.

```sh
python -m zapsnap_real_fixture_regression --root PATH --philips-map30-bundle
python -m unittest tests.devices.test_philips_map30_bundle -v
```

Yerel sonuç: 64/64 cihaz regresyonu, 4/4 yeni birim testi, doğrudan manifest/üye
hashleri/uyumluluk raporu/DVB-S2 referans sayıları başarılı. Dünya kataloğu
209 uydu/bant ve 3.293 transponder. Genel test 435: 419 başarılı, 10 atlandı,
6 önceki Tk ekran ortamı hatası. Windows/PySide6 gerçek pencere testi yapılmadı.
