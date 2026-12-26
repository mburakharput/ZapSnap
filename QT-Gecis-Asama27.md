# Aşama 27 — Philips ChannelMap 1.1 ikili yedekleri

- Doğrulanan Repair/ChannelList profili: orijinal `chanLst.bin` dosyasını seçin veya aynı yapıdaki dosyaları ZIP olarak açın. Okuyucu 1.1 manifesti, sabit kayıt boyutları ve CRC16-Modbus (ilk 24 KiB), tam uydu tablo CRC32, kablo kayıt CRC ve preset eşlemesini doğrular. Favori zinciri çift yönlü ve çevrimli olmalıdır.
- Gerçek örnek 1: 4.975 DVB-S + 179 DVB-C = 5.154 aktif dijital servis; 3 kablo favorisi.
- Gerçek örnek 2: 1.326 DVB-S, 3 sıralı uydu favorisi; 15 analog kayıt alınmaz, uyumluluk raporunda sayısı gösterilir.
- Uydu servisleri transponder/uydu referansları, frekans, sembol oranı, polarizasyon, servis kimliği, kilit ve şifreleme bayraklarıyla alınır. Servis ve transponder ONID/TSID farklı olabildiğinden ikisi ayrı korunur. Ham uydu derecesi tam sayı olarak saklanır; hassas yörünge ve TV/radyo sınıfı tahmin edilmez. Kablo favori üyeliği bilinir, ayrı favori sırası bilinmez.
- Analog/karasal kayıtlar, ChannelMap 2.x/11/25/45 ve fiziksel cihaza geri yazma doğrulanmadı. 1.1 için yalnız doğrulanan dijital alt küme desteklenmektedir. Dosyaya yazılmaz; iki içe aktarma yolunda da kaynak dosya hashleri ve birleşik yedek hash bilgisi korunur. Manifestteki ilgisiz/backup dosyaları okunmaz.

## Gerçek örnek regresyonu

ChanSort test korpusu, sabit commit `8f9bb2069b3a08f9f3ee09c3d09421fe22b8e987`. `Test.Loader.Philips/TestFiles1/Repair/ChannelList` ve `TestFiles2/Repair/ChannelList` dizinlerinin manifestte belirtilen orijinal dosyaları kullanılmıştır. Örnekler depoya eklenmez.

`data/philips-legacy-regression.json` dosyasında iki deterministik ZIP ve üye SHA-256 değerleri bulunur. Yeniden oluştururken Python `zipfile.ZipInfo` ile varsayılan tarih (1980-01-01), ZIP_STORED, manifestteki sıra ve `Repair/ChannelList/` öneki korunmalıdır. Dosya içeriği değiştirilmez.

```sh
python -m zapsnap_real_fixture_regression --root PATH --philips-legacy
python -m unittest tests.devices.test_philips_legacy_binary -v
```

Yerel sonuç: 63/63 cihaz regresyonu, 4/4 yeni birim testi, iki gerçek doğrudan manifest ve bağımsız alan referansı kontrolü başarılı. Dünya uydu kataloğu: 209 uydu/bant, 3.293 transponder. Genel test 431: 415 başarılı, 10 atlandı, 6 önceki Tk ekran ortamı hatası. Windows/PySide6 gerçek pencere testi yapılmadı.
