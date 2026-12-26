# PySide6 Aşama 12 — Modern kaydırma ve erişilebilir içerik

- Koyu ve açık tema için tutarlı, yuvarlatılmış düşey/yatay kaydırma çubukları.
- Kaydırma tutamacı için üzerine gelme ve basma durumları; görünür ve erişilebilir tutamaç boyutu.
- Ana menüde daha ince kaydırma çubuğu; gereksiz yatay kaydırma kaldırıldı.
- Kanal tablosunda piksel tabanlı daha akıcı tekerlek/kaydırma davranışı.
- Genel Bakış, Favoriler, Karşılaştırma, Analiz, Sınıflandırma, Güncellemeler, Kurtarma, İşlem Geçmişi ve Ayarlar ekranları ayrı kaydırılabilir sayfa alanlarında.
- Menü ve başlık bölümleri kaydırma sırasında yerinde kalır.
- Mevcut kaynak dosyası, güncelleme imzası, cihaz formatı ve kullanıcı kayıt davranışları değiştirilmedi.

## Kontroller

`python -m unittest discover -s tests/ui -p 'test_qt_scrollbars_contract.py' -v`

Gerçek Windows GUI, fare tekerleği ve PackPilot doğrulaması ayrıca gereklidir. PySide6 bulunmayan ortamlarda statik testler yeterli kabul edilmemelidir.
