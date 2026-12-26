# Aşama 20 — Samsung SCM 1201 ve LG ikili TLL

- Samsung SCM 1201: 64 bayt analog, 320 bayt DVB-C/T ve 168 bayt DVB-S kanal kayıtları. Kaynak CloneInfo, tablo geometrisi, etkin kayıt toplamı ve uydu/transponder referansları doğrulanır. Kullanıcı transponder tablosu varsa önceliklidir. Bilinen PTC frekansları okunur, eksik frekans tahmin edilmez. Analog favoriler bilinmiyor olarak kalır.
- LG ACT ikili TLL: LH3000, LH5000, DM, LD, LE için doğrulanmış beş firmware blok imzası ve 164/176 bayt kanal yapısı. DM yayın kaynağı belirsiz olduğu için DVB-C/T olarak tutulur. Silinmiş kayıtlar dışarıda tutulur. DVB-S, diğer firmware ve model aileleri bu aşamada kabul edilmez; LG dosya genelinde checksum doğrulanmış değildir.
- Ad alanı boş etkin hizmetler gerçek kanal adı uydurulmadan “Adsız servis #...” olarak işaretlenir. LG isim kodlaması DVB/UTF-8 ve Latin-1 yedek çözümü; tüm ulusal kodlamalar garanti edilmez.
- Cihaz uyumluluk matrisi ve dosya incelemesi yeni okuyucuları kullanır; cihaza yazma kapalıdır.
- 7 SCM kaynağında 6.375 etkin kayıt, 5 TLL kaynağında 1.034 etkin kayıt. 12/12 sabit SHA-256 örnek, kaynak baytları değişmedi. Beklenen SCM sayıları ham kayıt yuvalarının bağımsız sayımından; LG sayıları upstream CSV oracle ile ham silinmiş kayıtların çıkarılmasından doğrulandı.
- Teknik şema referansı: [ChanSort 8f9bb206](https://github.com/PredatH0r/ChanSort/tree/8f9bb2069b3a08f9f3ee09c3d09421fe22b8e987); kaynak cihaz örnekleri depoya eklenmez. Dosyaları yerelde tutarak çalıştırın:

```text
python -m zapsnap_real_fixture_regression --root /yerel/ornekler --binary
```

Kalan biçimler ve güvenli kabul ölçütleri: [yol haritası](docs/CIHAZ-BICIMLERI-YOL-HARITASI.md).
