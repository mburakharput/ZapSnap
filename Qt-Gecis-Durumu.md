# ZapSnap Qt geçişi — güncel durum (Aşama 30, 27.12.2026)

- `Başlat.bat` çift tıklamayla **PySide6 arayüzünü** açar. Python veya PySide6 yoksa bilgi verir; paketleri sadece kullanıcı onaylarsa kurar.
- `Cihaz Formatları` sayfasındaki uyumluluk matrisi (`src/devices/zapsnap_device_matrix.py`), [docs/CIHAZ-DESTEK-TABLOSU.md](docs/CIHAZ-DESTEK-TABLOSU.md) ile senkronize edildi.
- Qt `QSortFilterProxyModel.invalidateFilter()` kullanımından kaynaklanan deprecation uyarıları, Qt 6.9+ uyumlu `beginFilterChange()` / `endFilterChange()` yardımcısıyla giderildi.
- `İşlem Geçmişi` ekranı geri al/ileri al geçmişini gösterir. `Ayarlar` bölümünde kanal tablosu yoğunluğu ve yayın adresi sütunu görünürlüğü `QSettings` içinde saklanır.
- Eski Tkinter başlangıç dosyası (`zapsnap_app.py`) ve varsayılan paketleme korunur; cihaz biçimlerine geri yazma tüm ailelerde kapalıdır.
- PySide6 ve offscreen Qt smoke testi bu Windows ortamında geçti; görsel/etkileşimli masaüstü kabul testi ve Windows installer derlemesi ayrı adımdır.
