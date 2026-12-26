# ZapSnap — PySide6 modern arayüz, aşama 6

Bu paket, kullanıcı tarafından son bildirilen `ZapSnap-PySide6-Asama5-TkinterDnD-Hata-Duzeltmesi.zip` kaynakları üzerinden geliştirilmiştir. GitHub'daki `ZapSnap` main dalının doğrudan yerine geçirilmemiştir.

## Arayüz güncellemeleri

- Qt Widgets için **tek tasarım sistemi**: koyu/açık palet, Segoe UI, tutarlı bileşen boşlukları, tablolarda başlık/scrollbar/selection, klavye odağı, belirgin birincil ve tehlikeli eylemler.
- Markalı gezinme alanı, yerel logo, simgeli sayfalar, Ctrl+1 / Ctrl+2 navigasyonu.
- Yeni **Genel Bakış**: kanal, favori, kategori ve filtrelenmiş kayıt sayıları; çalışma dosyası ve kaydedilmemiş değişiklik durumu; gerçek eylemlere bağlanan kısayollar.
- Kanal tablosu iyileştirildi: gelişmiş satır seçimi, tablo yoğunluğu korundu, gereksiz grid kapatıldı, arama temizleme düğmesi ve kaynak bilgisi eklendi.
- Uydu Kataloğu ve Cihaz Formatları ekranları ortak başlık/alt açıklama stiline taşındı.
- Mevcut sınıflandırma, favoriler, karşılaştırma, analiz, kurtarma, güncelleme, işlem geçmişi ve ayarlar korundu.

## Güvenlik ve kapsam

- Önceki Tkinter uygulaması korunur, `Başlat.bat` yalnızca `zapsnap_qt.py` açar.
- Qt, `tkinterdnd2` veya `zapsnap_app` yüklemez.
- Cihazların özgün dosyasına geri yazma hâlâ kapalıdır. Otomatik dünya frekans güncellemesi bu pakette **yoktur**.
- Veri içe/dışa aktarma altyapısı değiştirilmedi; otomatik cihaz dosyası modifikasyonu eklenmedi.
- Mevcut sürüm numarası ve imzalı güncelleme mekanizması değiştirilmedi.

## Deneme

Windows'ta ZIP'i ayrı klasöre çıkartıp `Başlat.bat` dosyasını çalıştırın. Gerekirse Python 3 ve `requirements-qt.txt` bağımlılıklarını kurmayı onaylayın. Arayüz açıldığında Genel Bakış > Kanal listesi aç düğmesiyle yalnızca *kopya* dosya yükleyin; listeleri düzenleyip M3U/CSV/JSON olarak dışa aktarın.

## Doğrulama sınırları

Bu çalışma ortamında PySide6 paketi kurulamadığı için gerçek GUI açılışı, ekran görüntüsü, Windows/PackPilot derlemesi doğrulanamadı. Statik ve Python birim testleri çalıştırılabilir; Windows'taki kabul testi ayrıca gereklidir. `Başlat.bat` için otomatik bağımlılık yüklemesi yapılmaz; kullanıcı onayı alınır.
