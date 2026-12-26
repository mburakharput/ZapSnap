# ZapSnap Qt geçişi — aşama 5

- `Başlat.bat` çift tıklamayla **deneysel PySide6 arayüzünü** açar. Python veya PySide6 yoksa bilgi verir; paketleri sadece kullanıcı onaylarsa kurar.
- `İşlem Geçmişi` ekranı mevcut oturumun geri al/ileri al adım sayısını gösterir; kalıcı denetim günlüğü değildir.
- `Ayarlar` bölümüne kanal tablosu yoğunluğu ve yayın adresi sütunu görünürlüğü eklendi. Qt ayarları `QSettings` içinde saklanır.
- Eski Tkinter başlangıç dosyası korunur; cihaz biçimlerine geri yazma açılmadı.
- Windows ve PackPilot derlemeleri bu ortamda doğrulanamadı.
