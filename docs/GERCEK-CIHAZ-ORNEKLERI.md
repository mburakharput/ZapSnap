# Aşama 18 güncellemesi

Aşağıdaki ilk aday incelemesi tarihsel nottur. Güncel doğrulama kaynağı `data/real-device-regression.json`: 21 sabit SHA-256 örnek, Panasonic SVL kablo/uydu dahil 19 okunabilir ana dosya ve 2 bağımsız açılamayan Philips yardımcı dosyası. Örnekler kaynak depoya eklenmez. Ayrıntı: [Panasonic SVL](PANASONIC-SVL.md).

# Kamuya açık cihaz örnekleri — inceleme ve test durumu

Güncelleme: 18 Kasım 2026. Kaynak: https://github.com/PredatH0r/ChanSort .

**Dosya bulunması ≠ ZapSnap okuyucu uyumluluğu veya cihaza güvenli geri yazma.** Gerçek cihaz kaynakları da model/yazılım sürümüne göre değişebilir. Örnekler özel kullanıcı yedeklerinden alınmaz.

## Mevcut test altyapısı

- `test-fixtures.json`: 15 daha önce tanımlanmış, sabit commit URL + SHA-256 değerli **etkin regresyon hedefi**. Bu çalışma ortamında indirmeler mümkün olmadığından burada hiçbir örnek fiilen doğrulanamadı (`fixture_audit.py`: 0/15).
- `device-fixture-candidates.json`: Panasonic için 2, Philips için 4 **yeni aday**. Bunların GitHub API üzerinden belirli commit'teki yolu, byte boyutu ve Git blob SHA-1'i doğrulandı. **Dosya baytları indirilmediği için SHA-256 değerleri henüz bilinmiyor.** Adaylar etkin fixture/okuyucu olarak işaretlenmedi.
- Varyantlar: Panasonic SVL cable/sat DB; Philips ChannelMap 125 (MtkChannelList.xml, Favorite.xml); Philips ChannelMap 30 (list.db, tv.db).
- `python packaging/fixture_candidates.py`: 6 adayın commit ve metadata kontrolü; ağ/dosya yazımı yok.
- `python packaging/fixture_candidates.py --download`: **isteğe bağlı**, yalnızca `format-research/candidate-fixtures/` altında indirir; boyut ve Git blob içeriğini doğrular, SHA-256 üretir. Var olan adayın üzerine yazmaz. Ağ erişimi olan güvenilir çalışma ortamında çalıştırılmalıdır.
- `python packaging/test_fixtures.py` ve `python packaging/fixture_audit.py`: eski etkin 15 örneğin mevcut sıkı SHA-256 doğrulamasını korur. Adayların eklenmesi bunların beklentilerini değiştirmez.

## Adayı etkin teste terfi ettirme koşulları

1. Gerçek dosya byte'ları sabit committen alınacak; Git blob ve SHA-256 doğrulanacak.
2. Test verisinin **yeniden dağıtım lisansı ve kişisel kanal bilgisi riski** incelenecek. Lisansı belirsiz ikili yedekler kaynak arşivine veya GitHub'a eklenmeyecek.
3. Okuyucu gerçekten bu **spesifik şemayı** tanıyıp salt okunur okuyabiliyorsa kanal sayısı, alanlar, beklenen hata davranışları ve kaynak bütünlüğü kaydedilecek. Okuyucu yoksa aday, yanlış pozitiften kaçınmak için "desteklenmiyor" kalacak.
4. Sonrasında manifestte SHA-256, sabit yol ve beklentiler ile açık test eklenecek; Windows CI bütün örnekleri zorunlu doğrulayacak.
5. Fiziksel cihaza geri yazma yalnızca ayrı ve gerçek cihaz üzerinde doğrulanmış kabul testlerinden sonra değerlendirilecek.

GitHub kaynak metadata'sı doğrulanmıştır; gerçek baytların indirildiği veya söz konusu dosyaların ZapSnap tarafından başarıyla ayrıştırıldığı **iddia edilmez**.

## 18 Kasım — güvenli edinme ve çevrimdışı denetim

- `python packaging/fixture_candidates.py --audit`: internet veya yazma gerektirmeden adayların durumunu gösterir. `missing`, `invalid_or_unsafe` ve `byte_verified_not_parser_validated` durumları birbirinden ayrıdır. Son durum **cihaz uyumluluğunu kanıtlamaz**.
- `python packaging/fixture_candidates.py --import-dir <kaynak-dizin>`: ağ erişimi olmayan ortamlarda, dosyaları katalogdaki **aynı göreli yolda** bulunan yerel bir klasörden SHA-1 Git blob, byte uzunluğu ve SHA-256 kontrolleriyle ayrı araştırma klasörüne alır. Kaynak dosyalara yazmaz.
- `--download`: sabit committen mevcut adayları indirme seçeneğidir. İndirilen içerik hedefe ancak doğrulamadan sonra geçici dosyada `fsync` uygulanarak, var olan dosyaların üzerine yazmadan atomik yayımlanır.
- Sembolik bağlantılı klasörler, hedef çakışmaları, kısa/bozuk dosyalar reddedilir. Testler sentetik byte dizileriyle yapılmıştır; gerçek cihaz içeriği veya kişisel bilgiler kaynak paketine eklenmemiştir.
- Bu çalışma ortamında `raw.githubusercontent.com` ağ adı çözümlenemediği için dosya byte'ları elde edilemedi. **0/6 yeni aday gerçekte indirilip doğrulanmıştır.** Yeni okuyucu desteği, başarılı ayrıştırma ya da cihaz geri yazma iddiası yoktur.
- Çalıştırılan test paketi (o tarihte): `python -m unittest discover -s update_tests -q` → 220 test, 8 atlanan, 0 başarısız. Güncel yapı için `python -m unittest discover -s tests -v` kullanın. Gerçek cihaz entegrasyonu ve Windows GUI/kurulum testleri kapsam dışıdır.

## 18 Kasım — Salt okunur okuyucu denetimi ve etkin fikstür koruması

- `python packaging/fixture_candidates.py --probe` artık **yalnızca Git blob kimliği ve boyutu doğrulanmış** adayları ilgili ZapSnap okuyucusunda salt okunur açmayı dener. Başarılıysa sadece şema ailesi ve kanal sayısı raporlanır. Kanal isimleri, servis kimlikleri, URL'ler ve ayrıştırıcı hata metinleri raporlanmaz. Bu bir cihaz geri yazma doğrulaması değildir.
- Örnekler hiç indirilmemişse sonuç `missing` / `not_tested` olur; bu **başarılı test anlamına gelmez**. Bu ortamda 6 adayın tamamı eksik. Ağ erişimi DNS nedeniyle başarısızdır; baytların edinildiği iddia edilmez.
- Etkin 15 fikstürün indiricisi artık daha önce mevcut fakat SHA-256 değeri uyuşmayan dosyaların **üzerine yazmaz**; olağan yönlendirmeyi de reddeder. Dosyaları değiştirip hatayı maskelemez. `--probe` yalnızca aday araştırma klasörünü inceler, kurulu ZapSnap'i veya kullanıcı yedeklerini incelemez.
- Yeni güvenlik testleri: eksik/geçersiz adayların okuyucuya gönderilmemesi, ayrıştırıcı hata metni gizliliği, etkin fikstürün üzerine yazılmaması, yönlendirme reddi ve sentetik CSV'nin **gerçek ayrıştırıcıyla** salt okunur açılması.
