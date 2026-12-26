# PySide6 Geçişi — Aşama 13

- Kanal Düzenleyiciye kapatılabilir/taşınabilir **salt okunur Kanal Ayrıntıları** paneli eklendi.
- Seçilen kanalın standart ve özgün cihaza ait `attrs` alanları gösterilir. Qt `QTreeWidgetItem` düz metin kullanır; hiçbir kanal dosyası değiştirilmez.
- `Ctrl+D` ayrıntı panelini açar/kapatır; tercih `QSettings` ile saklanır.
- Düzenleyici sütun genişlikleri ve sıralaması sonraki açılışta hatırlanır; geçersiz eski ayarlar dikkate alınmaz.
- Önceki Qt ekranları ve `Başlat.bat` korunur.

## Doğrulama sınırları

Bu aşama kaynak kodu ve otomatik testlerle kontrol edilmiştir. Gerçek Windows açılışı/PackPilot derlemesi bu ortamda yapılmadı. Dünyanın tüm güncel frekanslarının veya tüm ChanSort formatlarının tamamlandığı iddia edilmez.
