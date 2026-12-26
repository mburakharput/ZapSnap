# ZapSnap · PySide6 Aşama 14 — Son dosyalar ve hızlı erişim

- Sol menüye erişilebilir **Son Açılan Dosyalar** açılır menüsü eklendi.
- Son 8 başarılı dosya açılışı yalnızca kullanıcının yerel Qt `QSettings` alanına yazılır.
- Aynı dosya yeniden açıldığında liste başına taşınır; kaybolmuş dosyalar listeden elenir.
- Dosyaları listeden tekrar açmak, mevcut kaydedilmemiş değişiklik onayını atlamaz.
- **Geçmişi temizle**, yalnızca geçmiş tercihlerini siler; dosyaları değiştirmez.
- Mevcut `Başlat.bat`, güvenli içe/dışa aktarma, kanal işlemleri ve eski Tkinter uygulaması korunmuştur.

## Doğrulama sınırı

Kaynak kodu, yeni birim testleri ve sözdizimi Linux ortamında denetlenmiştir.
PySide6 bu ortamda kurulu olmadığından görsel Windows açılış testi ve PackPilot derlemesi doğrulanmamıştır.
