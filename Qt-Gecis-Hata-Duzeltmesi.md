# PySide6 açılış hatası düzeltmesi

`qt_app.py` ve `qt_classification.py` artık `zapsnap_app.py` içe aktarmaz.
Önceki sürümde `zapsnap_app.py` üzerinden `tkinterdnd2` zorunlu olarak yükleniyor,
Qt arayüzü başlamadan `ModuleNotFoundError` oluşuyordu.

Qt sürümü ortak kanal modeli, dosya okuma/yazma ve sınıflandırma işlevlerini
`src/channels/zapsnap_legacy_core.py` üzerinden alır. Eski Tkinter uygulaması
değiştirilmemiştir. Geçiş sırasında bu saf işlevlerin kopyası
bulunmaktadır; nihai aşamada iki arayüz aynı çekirdeğe bağlanmalıdır.

Windows: `Başlat.bat` dosyasını çalıştırın. `PySide6` bulunmuyorsa
başlatıcı kurulum için izin ister.
