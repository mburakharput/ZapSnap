# PySide6 modernleştirme — doğrulanmış durum (2026-12-26)

Bu paketin temeli `ZapSnap-PySide6-Asama6-Tam-Modern-Arayuz.zip` arşividir. Önceki 6 aşamanın kodları korunmuştur.

## Bu turda gerçekten yapılanlar

- Sol menü için uyumlu 24px SVG çizim simgeleri; sistem stok simgelerinin yerine tutarlı vektör ikonları.
- Genel bakış istatistik kartları dar ekranlar için iki sütun × iki satır düzenine alındı.
- Uydu kataloğu için ayrı, Qt bağımsız `src/satellites/catalog.py` modülü geliştirildi.
- JSON şema doğrulaması, kullanıcı klasöründe atomik önbellek, arka planda HTTP kontrolü, varsayılanı kapalı 24 saatlik yenileme, manuel JSON içe aktarma ve güvenli CSV aktarımı eklendi.
- Güncellenen katalogla açık kanal listesindeki **benzersiz isim + uydu** eşleşmelerinin frekans farklılıkları yalnızca raporlanır; kanal dosyasına otomatik yazma yoktur.
- Katalog verisi için otomatik yeniden yönlendirme engeli, en fazla 32 MiB, kaynak alanı ve frekans doğrulaması, CSV formül içeriği koruması eklendi.
- Yeni altı katalog ve bir CSV testi eklendi; kaynak sözdizimi denetlendi.

## Bitmiş gibi gösterilmeyen eksikler

- Eski Tkinter ile Qt'nin tüm özellikleri arasında doğrulanmış tam eşdeğerlik yoktur.
- Qt yerel pencere ve Windows/PackPilot kabul testleri bu çalıştırma ortamında gerçekleştirilemedi; PySide6 burada kurulu değil.
- Dünya genelindeki TV frekansları için yeniden dağıtım izni ve güncellik güvencesi bulunan üretim veri akışı **tanımlı değil**.
- ChanSort'un tüm cihaz formatları uygulanmadı; gerçek format örnekleri ve şema doğrulama testleri olmadan bunu destekleniyor ilan etmek güvenli değil.
- Tkinter varsayılan uygulaması kaldırılmadı ve herhangi bir Github dağıtımı değiştirilmedi.

## Çalıştırma

Windows üzerinde ZIP içindeki `Başlat.bat` dosyasını açın; PySide6 eksikse kurulumu onayınızla yapabilir. Orijinal cihaz verilerinin yedeğini saklayın. Bu kod doğrulanmamış Qt geçiş sürümüdür.
