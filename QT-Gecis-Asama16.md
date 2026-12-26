# PySide6 Geçişi — Aşama 16: Güvenli sürükle-bırak

Bu paket, Aşama 15 üzerine eklenmiştir; Qt arayüzünde **ana pencere ve kanal tablosu üzerinden dosya sürükleyip açma** işlemini düzenler.

- Tek mevcut yerel dosyayı kabul eder; cihaz biçimi doğrulaması yine mevcut `load_file` içindedir. Dosya uzantısı uyumluluk kanıtı sayılmaz.
- Birden fazla dosya bırakıldığında ilkini sessizce açmak yerine kullanıcıyı uyarır.
- Uzak URL ve klasörleri reddeder.
- Düzenlenmemiş dosyanın üzerine yazmaz; kaydedilmemiş değişikliklerde mevcut onay kutusunu kullanır.
- Kanal tablosunun `viewport` alanındaki sürükleme olayları da aynı güvenli yoldan geçer.
- `Başlat.bat` ve önceki arayüz özellikleri korunmuştur.

## Testler

- Temel Qt kaynak testleri: **47 test, 4 atlama** (değişiklik öncesi).
- Qt kaynak testleri: **51 test, 4 atlama** (değişiklik sonrası; 4 yeni test).
- Cihaz testleri: **67 test, 18 atlama**.
- Güvenlik testleri: **29 test, başarılı**.
- Paketleme testleri: **32 test, başarılı**.
- Genel birim testleri: **118 test; 2 hata, 8 atlama**. İki hata eski `zapsnap_app.py` içe aktarımında bu ortamda yüklü olmayan `tkinterdnd2` bağımlılığından kaynaklanıyor.
- Python sözdizimi kontrolü geçti.

**Sınırlar:** Bu ortamda PySide6 kurulu olmadığından gerçek Qt sürükle-bırak davranışı ve Windows/PackPilot derlemesi doğrulanmadı. GitHub'a gönderim yapılmadı. Önceki sürümlerin cihaz formatları ve dünya uydu katalog kapsamı bu aşamada genişletilmedi.
