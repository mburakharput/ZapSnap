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

## Aşama 30 güncellemesi (27.12.2026)

- Cihaz uyumluluk matrisi ([`src/devices/zapsnap_device_matrix.py`](../src/devices/zapsnap_device_matrix.py)) [CIHAZ-DESTEK-TABLOSU.md](CIHAZ-DESTEK-TABLOSU.md) ile eşitlendi (`Arçelik / Beko`, `Xiaomi` ve `Next/NextStar, Hiremco, Goldmaster, Redline` doğrulanmamış olarak eklendi) ve regresyon testi eklendi.
- `src/devices/zapsnap_schema_probe.py` salt okunur başlık tanılamasına `SatcoDX 103/105`, `Philips ChannelMap 30` ikili manifest, `LG GlobalClone XML`, `Sony SdbXml` ve `Philips ChannelMap XML` imzaları eklendi (tümü `verified_reader=False`).
- `src/ui/qt_app.py` içindeki `QSortFilterProxyModel.invalidateFilter()` deprecation uyarıları `beginFilterChange()` / `endFilterChange()` yardımcısıyla giderildi.
- `DESTEKLENEN-BICIMLER.md` (v0.5.10 / Aşama 30) ve `ZapSnap.spec` (`hiddenimports`) güncellendi.

## Bitmiş gibi gösterilmeyen eksikler

- Eski Tkinter ile Qt'nin tüm özellikleri arasında doğrulanmış tam eşdeğerlik yoktur.
- PySide6 kurulumu ve `tests/ui/test_qt_window_smoke.py` bu Windows ortamında geçti; etkileşimli masaüstü görsel kabul testi ve Windows installer derlemesi henüz yapılmadı.
- Dünya genelindeki TV servis adları/kimlikleri için yeniden dağıtım izni ve güncellik güvencesi bulunan üretim veri akışı **tanımlı değil** (OpenPLi `satellites.xml` yalnızca RF/transponder kataloğudur).
- ChanSort'un tüm cihaz formatları uygulanmadı; gerçek format örnekleri ve şema doğrulama testleri olmadan destekleniyor ilan edilmez.
- Tkinter varsayılan uygulaması ve paketleme hedefi (`zapsnap_app.py`) korunmuştur; cihaza geri yazma tüm ailelerde kapalıdır.

## Çalıştırma

Windows üzerinde ZIP içindeki `Başlat.bat` dosyasını açın; PySide6 eksikse kurulumu onayınızla yapabilir. Orijinal cihaz verilerinin yedeğini saklayın. Bu kod doğrulanmamış Qt geçiş sürümüdür.
