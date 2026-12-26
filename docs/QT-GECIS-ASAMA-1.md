# ZapSnap PySide6 geçişi — Son kaynakla uyumlu önizleme (Aşama 1.1)

**Durum:** Deneysel, isteğe bağlı önizleme; mevcut Tk arayüzü ve varsayılan derleme korunur.

## Başlatma

```powershell
py -m pip install -r requirements-qt.txt
py zapsnap_qt.py
```

## Eklenenler

- PySide6 / Qt Widgets ile sol gezinme, koyu/açık tema, kanal tablosu, sıralama ve arama.
- Kanal adı/grup/adres/TVG kimliği düzenleme ve favori kutusu.
- Mevcut çekirdeğin `parse_search` ve `matches_query` kurallarını kullanan alanlı/olumsuz arama (ör. `ad:haber -kategori:spor`). Geçersiz arama, son geçerli filtreyi korur.
- Kategori, genel favori ve mevcut özel favori listeleri için görünüm filtreleri (özel liste üyeliğini salt okunur gösterir).
- Mevcut `bulk_preview` ile önizlenip onaylanan toplu favori/kategori değişikliği; tek adımda geri alınabilir.
- Mevcut `sort_preview` ile kanal adına veya favoriye göre onaylı sıralama.
- Seçili kanalları silme, geri alma/ileri alma ve değişiklik uyarısı.
- Var olan kanal okuyucularıyla dosya açma; mevcut güvenli dışa aktarma üzerinden M3U/CSV/JSON kaydetme.
- Yerel Türksat JSON kataloğunun uydu, frekans, polarizasyon, sembol oranı, FEC ve şifreleme alanlarıyla **salt okunur** önizlemesi (canlı güncelleme **yok**).
- Dosya sürükle-bırak ile açma; uygulama logosu.
- `ChannelState` için bağımsız unit testleri (6 test).

## Henüz taşınmayan işlevler

Otomatik kategori/ülke/şifreleme sınıflandırması, özel favori üyeliğini düzenleme, düzenleme geçmişinin kalıcı tutulması, kurtarma, tercih depoları, karşılaştırma, logo indirme, otomatik güncelleme UI'sı ve özgün cihaz formatına yazma. Bunlar mevcut Tk uygulamasında korunur. Qt önizlemesi, üretim sürümünün yerini **almaz**.

## Teknik borç ve sınırlar

- İlk aşama, biçim motorunu tekrar yazmamak için `zapsnap_app` modülünden salt veri/fonksiyon seviyesinde yararlanır; Tk penceresi açılmaz. Sonraki aşamada saf dosya işlemleri bağımsız `src/channels` modülüne taşınmalıdır.
- Qt önizlemesinin Windows/PyInstaller/PackPilot paketi henüz hazırlanmadı.
- Cihaz dosyaları içe aktarılabilir; dışa aktarma yalnız M3U, CSV veya JSON biçimindedir.
- Frekans verileri yerel ve statiktir, güncel küresel katalog değildir.
- PySide6 olmayan ortamlarda Qt GUI testi çalışmaz.

## Mevcut kaynakla birleştirme ve test notları

- Bu paket, kullanıcının yüklediği `ZapSnap-Son.zip` temel alınarak oluşturulmuştur. Önceki Qt aşamasından yalnızca Qt dosyaları, Qt gereksinimleri, ilgili test ve belgeler aktarılmıştır; güncel Tk işlevleri, kaynak okuyucuları ve paketleme dosyaları değiştirilmemiştir.
- Yerel Python sözdizimi ve 6 Qt durum testi geçti.
- Tüm regresyonlar bu Linux ortamında 287 test; 6 Tk sürükle-bırak ortam hatası, 20 atlanan test. Bu hatalar `drop_target_register` eksikliği nedeniyledir; Windows testleri yapılmadı.
- PySide6 burada kurulu olmadığından Qt penceresinin açılması, tema ve etkileşimleri henüz gerçek GUI çalıştırmasıyla doğrulanamadı.
- Windows kurulum paketi hâlâ Tk tabanlıdır; Qt başlatıcısı isteğe bağlıdır. GitHub'a kod gönderilmedi.

## Devam paketi — ek Qt sayfaları

Bu kaynak paketinde PySide6 arayüzüne **özel favori listelerini düzenleme**, **başka bir dosyayla salt okunur kanal karşılaştırması**, **cihaz şema uyumluluk matrisi**, **kurtarma kaydını kullanıcı onayıyla yükleme/silme** ve **Qt teması için ayrı yerel ayar** ekranları eklendi. Kanal karşılaştırması yinelenen kimlikleri de sayar. Düzenlemeler `ChannelState` üzerinden geri alınabilir; cihaz biçimlerine geri yazma açılmadı.

**Eksik / henüz doğrulanmamış:** Qt'nin çalışma zamanında açılışı ve Windows paketlemesi (bu ortamda PySide6 kurulu değil); tam Tkinter özellik eşdeğerliği, özellikle gelişmiş sınıflandırma/analiz, tercih formları, güncelleme arabirimi ve cihaz bazlı yazma. Dolayısıyla eski Tkinter başlatıcısı ve testleri korunur; yeni GUI ayrı `zapsnap_qt.py` ile başlatılır.

Kurtarma yalnızca çalışma kopyasını kaydeder; kaydetme işlemi M3U/CSV/JSON ile sınırlıdır. Kurtarma için varsayılan kullanıcı dizinindeki mevcut ZapSnap kurtarma sistemi kullanılır. Dosya karşılaştırması yalnızca okur ve kullanıcı kanallarını değiştirmez.

## Devam paketi — kanal analizi ve kullanım iyileştirmeleri (Aşama 3)

- Yeni **Kanal Analizi** sayfası: kanal, favori, boş ad, kategorisiz kayıt, kategori dağılımı ve olası mükerrerler. Mevcut `zapsnap_analysis.duplicate_candidates` mantığı tekrar kullanılır. Eşleşmeler yalnız inceleme amaçlıdır, otomatik silme/birleştirme yapılmaz.
- **Ctrl+I** analiz sayfasını açıp raporu yeniler, **Ctrl+F** kanal aramasına odaklanır.
- Pencere geometrisi Qt'ye özgü `QSettings` üzerinden saklanır; Tk ayarları değiştirilmez.
- Durum çubuğu ile ayarlar ekranındaki tema seçicileri eşzamanlı tutulur.
- `src/ui/qt_insights.py` Qt bağımlılığı olmayan analiz sunum katmanıdır; `tests/ui/test_qt_insights.py` 3 yeni test içerir.
- Yerel test sonucu: Python sözdizimi geçti; 11 ilgili Qt-bağımsız test geçti. Tüm regresyonlarda 292 testin 6'sı Linux görüntü ortamında Tk nedeniyle hata verdi, 26 test atlandı; Windows ve gerçek PySide6 GUI kontrolü henüz yapılmadı.

**Kalan kapsam:** Otomatik sınıflandırma kullanıcı arayüzü, tüm eski Tk tercihleri ve güncelleyici ekranı, kalıcı geçmiş entegrasyonu, gerçek Windows arayüz testi ve paketleme. Qt varsayılan uygulama yapılmamıştır. Dünya uydu kataloğu hâlâ çevrimdışı Türksat önizlemesidir.
