# PySide6 Aşama 10 — Güvenli raporlama ve panoya kopyalama

- Kanal düzenleyicide seçilen kanallar sekmeyle ayrılmış tablo hâlinde panoya kopyalanabilir (`Ctrl+Shift+C`).
- Arama, filtre ve görsel sıralamaya uyan **görünür** kanallar CSV raporu olarak kaydedilebilir.
- CSV/TSV hücrelerinde formül enjeksiyonuna karşı özel karakter başları korunur.
- CSV raporları oynatıcı veya TV'ye geri yükleme dosyası değildir; mevcut M3U/CSV/JSON dışa aktarma yolu korunur.
- Yerel kanal listesi ve cihaz yedeklerine yazılmaz. Rapor yalnız kullanıcının seçtiği hedefte oluşturulur.
- Qt pencere testi ve Windows/PackPilot derlemesi henüz yapılmadı.
