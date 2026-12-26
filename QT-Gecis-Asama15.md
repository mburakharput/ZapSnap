# ZapSnap — Qt geçişi / Aşama 15: İşlem geçmişi ve veri güvenliği

Bu paket Aşama 14 kaynakları üzerine uygulanmıştır. Varsayılan Tkinter uygulaması, cihaz okuyucuları, güncelleme imza doğrulaması ve kullanıcı verileri değiştirilmemiştir.

## Değişiklikler

- Qt işlem geçmişi artık yalnızca sayaç değil, gerçek **geri alınabilir ve ileri alınabilir işlem adlarını** gösterir.
- Kanal adı/alan düzenlemeleri, silmeler, toplu düzenleme, favori işlemleri, sıralama ve sınıflandırma tek tek veya toplu işlemler olarak adlandırılır.
- Geri alındığında işlem adı ileri al listesine geçer; yeni bir düzenleme yapıldığında ileri al listesi temizlenir.
- Tam kanal listesinin her işlemde saklandığı geçmiş **en fazla 40 adım** ile sınırlandırıldı. Bu, çok büyük listelerde sınırsız RAM büyümesini önler. Başka bir dosya açılınca geçmiş temizlenir.
- Geçmiş ekranındaki Geri Al / İleri Al düğmeleri kullanılabilir işlem yoksa devre dışı kalır.
- Beş yeni otomatik regresyon testi eklendi.

## Test ve kısıtlar

- Qt odaklı 47 test çalıştırıldı; 43 geçti, 4 test PySide6 bağımlılığı bulunmadığı için atlandı.
- Tam unittest keşfi: 350 test; 6 grafik ekranı bağlantı hatası ve 27 atlama. Tkinter'ın X ekranı gerektiren testleri bu Linux ortamında tamamlanamadı.
- Python dosyaları `compileall` ile doğrulandı.
- Windows, gerçek Qt pencere açılışı ve PackPilot EXE kurulumu bu ortamda doğrulanmadı.

**Not:** İşlem geçmişi oturum içindir, kalıcı denetim günlüğü değildir. Başlat.bat hâlâ deneysel Qt arayüzünü açar. Qt'nin mevcut Tkinter ile tam işlev eşdeğerliği henüz kanıtlanmadı. Yeni cihaz formatları ve dünya uydu veri sağlayıcıları bu aşamada eklenmedi.
