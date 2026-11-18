# ZapSnap — Geliştirme durumu

Bu paket **0.5.10 tabanlı, henüz yayımlanmamış geliştirme çalışmasıdır**. Sürüm numarası 0.5.11'e yükseltilmedi; Windows kabul testlerinden sonra sürüm belirlenecek.

## Bu çalışma paketinde gerçekten uygulananlar

- `zapsnap_data_migration.py`: eski klasördeki *ayarları* salt okunur envanterleme; yalnızca açık programatik onayla, hedefin üzerine yazmadan yeni `.zapsnap` klasörüne kopyalama. Uygulama açılırken otomatik geçiş başlatılmaz. Kanal listeleri, veritabanları, logolar ve özel dosyalar taşınmaz.
- `zapsnap_history.py`: derin kopyalı, sınırlandırılmış undo/redo veri modeli. Uygulamada kanal taşıma, sürükle-bırak, favori işareti, otomatik gruplama, sıralama ve liste birleştirme gibi yalnızca bellek üzerinde çalışan işlemlere ilk bağlantılar eklendi. Ayar dosyalarını da değiştiren işlemler henüz undo/redo kapsamına alınmadı.
- `zapsnap_analysis.py`: çift kayıt adayları ve iki kanal listesi arasındaki ekleme/silme/taşıma/değişiklikleri değerlendiren salt okunur yardımcılar. Arayüz rapor ekranına henüz bağlanmadı.
- `save_file`: geçici dosyanın yazılan içerikle ve yeniden okunan kanal temsiliyle doğrulanması; başarısızlıkta mevcut hedefin korunması. M3U favori alanları için uyarı.
- Çıkış veya başka dosya açmadan önce Kaydet / Kaydetmeden Devam / İptal seçenekleri.
- 12 yeni bağımsız birim testi; mevcut güvenlik testleriyle birlikte 59 test bulundu.

## Kalan işler — öncelik sırasıyla

### 0.5.11 marka/veri güvenliği
- [ ] Veri geçişi için kullanıcıya önizleme ve açık onay sunan GUI, ayar yolu seçimi ve geri alma.
- [ ] Windows üzerinde eski kurulumdan yeni kimliğe gerçek yükseltme/kaldırma kabul testi.
- [ ] EXE kaynakları, Setup, Başlat menüsü, kaldırıcı, imzalı manifest ve yayın kanalı entegrasyon testi.

### 0.6.x veri modeli ve kurtarma
- [ ] Her mutasyon için tek komut yolu; ayarları diske yazan işlemlerin de geri alma güvenliği.
- [ ] Düzenleme oturumunu otomatik kurtarma alanına güvenli, atomik ve izin kontrollü kaydetme.
- [ ] Beklenmedik kapanış sonrası kurtarma önizlemesi; değişiklik geçmişinin testleri.
- [ ] Kaydetme öncesi alan kaybı raporu, dosya sistemi kesinti senaryoları ve cihaz kaynakları için read-only garantileri.

### 0.7.x kanal işlemleri
- [ ] Çift kayıt ve liste farkı analizini GUI'ye bağlama; kimlik belirsizliği incelemesi.
- [ ] Toplu kanal düzenleyici, güvenli sürükle-bırak, şablonlu sıralama, favori grupları.
- [ ] Gelişmiş alan filtreleri ve çatışma çözme önizlemeli liste birleştirme.

### 0.8.x arayüz ve erişilebilirlik
- [ ] Ortak tasarım sistemi, koyu/açık/sistem teması, üç panelli düzen, yerleşim saklama.
- [ ] Klavye erişimi, odak sırası, yüksek DPI ve erişilebilirlik testleri.

### 0.9.x cihaz uyumluluğu
- [ ] Ayrıntılı biçim doğrulama raporu ve destek/uyumluluk matrisi.
- [ ] Doğrulanmış Samsung/LG/Vestel/Philips/Panasonic/Enigma2 örnekleriyle okuyucular.
- [ ] Gerçek cihaz geri yükleme testi geçmeden hiçbir cihaz yazıcısını açmama.

### 1.0 kalite ve yayın
- [ ] Kişisel veri içermeyen, kullanıcı tarafından dışa aktarılabilen tanılama.
- [ ] Başsız ve gerçek Windows GUI/CI testleri, EXE açılışı, eski sürüm geçişi, iptal ve geri alma.
- [ ] CI, PR inceleme ve açık yayın onayı tamamlanmadan üretim yayını yapmama.

## Bilinen sınırlamalar

- Bu ortamda `tkinterdnd2` ve haricî cihaz testi örnekleri bulunmuyor; grafik ve cihaz entegrasyon testleri koşmadı.
- Windows kurulum/yükseltme, gerçek imzalı yayın ve kullanıcı ayar geçişi arayüzü henüz doğrulanmadı.
- Bu dosyalar kurulu uygulamaya, kullanıcı klasörlerine veya GitHub'a uygulanmadı.

## Devam paketi — otomatik oturum kurtarma ve işlem geçmişi bağlantıları

- `zapsnap_recovery.py`: bağımsız, sürümlü (`schema=1`) ve boyut/kanal sayısı sınırlı yerel kurtarma kaydı. Yalnızca `.zapsnap/unfinished-session.json` yazılır; kaynak cihaz dosyası, yedek ve kurulu uygulama değişmez. Yazma geçici dosya ve atomik değiştirme kullanır; sembolik bağlantılar reddedilir.
- Arayüz: düzenlemeden sonra gecikmeli kurtarma kaydı, açılışta **kurtar / sil / koru** seçenekleri. Kurtarılan liste dosyaya otomatik kaydedilmez; kullanıcı açıkça yeni çıktı seçer.
- Eski kurtarma kaydını korumak isteyen kullanıcının kaydı yeni oturum tarafından ezilmez; bu durumda yeni oturumun otomatik kurtarmasının kapalı olduğu açıklanır.
- Ayrıntı düzenleme, toplu kategori değişikliği ve seçili kanallara logo eşleştirme işlemleri kanal listesi geçmişine bağlandı.
- Kurtarma için 6 bağımsız regresyon testi eklendi (okuma/yazma, atomik hata, geçersiz şema, sembolik bağlantı ve veri sınırı).

### Bilinen sınırlar (devam)

- Kullanıcı tercih dosyalarına uygulama içinden hemen yazılan kategori/ülke/kapsam/doğrulama ayarları **geri alma sistemine dahil değildir**. Kanal verisi geri alınabilir ancak bu ayarların disk geçmişi geri alınmaz. Bu davranış sonraki aşamada işlem tabanlı ayar saklamaya dönüştürülmelidir.
- Kurtarma yalnızca **mevcut kanal listesinin son anlık görüntüsünü** korur; tüm undo/redo adımlarını yeniden oluşturmaz. Büyük (>16 MiB) çalışma durumları bilinçli olarak reddedilir ve kullanıcıya elle kaydetmesi bildirilir.
- Gerçek Windows GUI, güncelleyici kurulumu ve başsız ortamda çalışmayan Tk testleri hâlâ ayrıca doğrulanmalıdır.
- Kod henüz yayımlanmadı; kaynak sürümü 0.5.10 olarak bırakıldı.

## Sonraki geliştirme paketi — analiz ekranları ve kategori şablonu geçmişi

- `Araçlar > Değişiklikleri İncele`: liste ilk açıldığında veya son kaydedildiğinde tutulan bellek içi başlangıç görüntüsü ile mevcut kanalların **eklenen, çıkarılan, taşınan, bilgisi değişen ve belirsiz** kayıtlarını karşılaştırır. Liste ve kaynak dosyalar değişmez. Yeni dosya açma, örnek liste yükleme, kaydetme ve kurtarma yolları başlangıç noktasını ayrı ayrı yönetir.
- `Araçlar > Çift Kayıt Adayları`: servis kimliği, yayın URL'si veya kanal adını delil olarak gösteren, yalnızca okunur inceleme raporu. En fazla 300 çift işlenir; büyük listelerde işlemin aşırı büyümesi önlenir. Aynı ad otomatik silme nedeni değildir.
- Raporlar kaydırılabilir pencere içinde gösterilir; yalnızca kullanıcı istediğinde panoya kopyalanır. Hiçbir rapor disk veya kullanıcı ayarlarına yazmaz.
- `Kategoriler > Şablon Değişikliğini Geri Al / İleri Al`: kategori şablonu değişiklikleri ayrı ve sınırlı geçmişte tutulur. Her geri/ileri alma tek bir atomik kategori şablonu dosyası yazımı kullanır. Yazma hatasında geçmiş imleci geri alınır; kanal listesi veya diğer ayar dosyaları değiştirilmez.
- Başsız ortamda bağımsız analiz, geçmiş, kapasite ve arayüz sözleşmesi testleri eklendi.

### Son test sonuçları

- `python -m unittest discover -s update_tests -q`: **69 test; 61 başarılı, 8 atlandı, 0 başarısız**. Atlanan testler Tk görüntü oturumu veya Windows ortamı gerektiriyor.
- `python -m unittest discover -p 'test_*.py' -q`: **tamamlanamadı**; cihaz örnekleri `format-research` dizininde mevcut olmadığından 21 testte 17 başarısızlık, 6 hata görüldü. Bunlar bu çalışma oturumunda elde edilmeyen dış örneklere bağlıdır.
- Gerçek Windows kurulumu/EXE doğrulaması henüz gerçekleştirilmedi.

### Kalan kritik iş

- Kategori/ülke/kapsam ve doğrulama dosyalarını birden fazla dosya arasında tutarlı olacak şekilde işleyen, geri alınabilir *işlem tabanlı ayar saklama* mekanizması henüz tamamlanmadı. Bu turda yalnızca tek dosyalı kategori şablonu geçmişi güvenle uygulanmıştır.
- Kurtarma geçmişinin tam undo/redo adımlarını saklaması, gerçek Tk arayüz testleri, Windows dağıtım doğrulaması ve diğer geliştirme aşamaları sıradadır.

## Devam paketi — kalıcı ayarların işlem tabanlı geçmişi

- `zapsnap_preferences.py`: kategori, ülke, yayın kapsamı ve doğrulama tercihlerinin dört dosyaya yazılmasını önceki dosya içeriklerini saklayan geri alma günlüğüyle yönetir. Geçici dosyalar ve atomik değiştirme kullanılır; dosya sembolik bağlantıları reddedilir. Uygulama beklenmedik şekilde kapanıp günlük kalırsa, tercihler okunmadan önce eski dosyalar geri yüklenir. Bozuk günlük **silinmez** ve uygulama güvenli şekilde açılışı durdurur.
- `zapsnap_app.py`: ayrıntı kaydı, toplu kategori değişikliği ve seçilen kanalları doğrulama yollarında önce tercih dosyaları güvenle kaydedilir; işlem başarısız olursa kanal veri modeli değiştirilmez.
- Kategoriler menüsüne **Tercih Değişikliğini Geri Al / İleri Al** eklendi. Kanal geçmişiyle karışmayan ayrı, oturum içi bir tercih geçmişi kullanılır. Tercihlerin geri alınması diskteki dört tercih dosyasına yansır; yazma başarısızsa geçmiş imleci geri alınır.
- Oturum kurtarma kaydı ile tercih günlüğünün birbirinden bağımsızlığı, yazma kesintisi, sembolik bağlantı ve bozuk günlük testleri yapıldı. Testler kullanıcı dizinlerini kullanmaz.

### Kalan sınırlar

- **Kanal verisi Ctrl+Z/Ctrl+Y geçmişi ile kalıcı tercih geçmişi henüz aynı birleşik işlem geçmişi değildir.** Kullanıcı kanal alanını ve kalıcı tercihini aynı anda değiştirdiyse iki geri alma türü ayrı ayrı uygulanabilir; tek Ctrl+Z ile her ikisinin birlikte tersine çevrilmesi sonraki aşamanın konusudur.
- Sınıflandırma şablonu `kategori_sablonu.json` bağımsız şablon geçmişinde kalır; diğer dört dosyanın işlem günlüğüne dahil edilmedi.
- Çoklu Windows süreci eşzamanlı çalışırken ayar dosyaları için süreçler arası kilit henüz yoktur. Aynı kullanıcı profilinde birden fazla ZapSnap oturumunda eşzamanlı ayar değişimi engellenmelidir.
- Otomatik kurtarma kaydı yalnızca son kanal listesini saklar, geçmiş basamaklarını değil; gerçek GUI, Windows kurulum/yükseltme ve cihaz örnekleri ile uçtan uca doğrulama henüz yapılmadı.
- Bu kaynak paketinde sürüm **0.5.10** korunur, yayınlanmış ürün/kurulum değiştirilmedi.

## Devam paketi — kanal ve kalıcı tercihlerin birleşik geri alma geçmişi

- `zapsnap_unified_history.py`: tek zaman çizelgesinde kanal listesi + dört kalıcı tercih grubunun derin kopyalı, en fazla 50 işlem tutan anlık görüntüleri. Yalnızca **başarılı dosya kaydından sonra** geçmiş imleci ilerletilir; geri/ileri alma önizlemesi salt okunurdur.
- `zapsnap_app.py`: Ctrl+Z/Ctrl+Y birleşik geçmişe bağlandı. Ayrıntı kaydı ve toplu kategori değişikliği gibi birlikte kanal+tercih değiştiren iki işlem tek adım olarak kaydediliyor. Tercih-only doğrulama tek adım olarak tutuluyor. Yeni liste açma, örnek liste açma, dışa aktarma ve oturum kurtarmada geçmiş sıfırlanır.
- Arayüzde kategori menüsündeki genel geri/ileri alma seçenekleri artık aynı birleşik geçmişi kullanıyor. Kanal verisini değiştirmeyen kalıcı tercih işlemlerinde kanal kurtarma kaydı gereksiz yere üretilmez.
- `update_tests/test_unified_history.py`: değişmez durum kopyası, karma işlem, başarısız kayıt halinde imlecin değişmemesi, yeni dal açıldığında redo'nun silinmesi, geçmiş kapasitesi ve GUI bağlantı sözleşmesi için testler.

### Bilinen sınırlar

- **Kategori şablonu** ayrı dosya ve ayrı geri alma geçmişi olarak kalır; dört tercih dosyasının geri alma günlüğüne katılmadı. Bunları tek kalıcı işlem içinde birleştirmek için kesinti güvenli, çoklu dosyayı kapsayan ek bir işlem protokolü gereklidir.
- Birleşik geçmiş bellekte tutulur; çökme kurtarması hâlâ yalnızca son kanal listesini saklar. Kurtarma kaydından geçmiş basamakları geri getirilemez.
- Çoklu süreç aynı ayar klasörüne yazarsa eşzamanlı işlem kilidi henüz yoktur.
- Başsız Linux testleri gerçek Windows GUI, kurulum/yükseltme veya cihaz örnekleriyle yapılan kabul testlerinin yerine geçmez. Sürüm 0.5.10 korunur, yayın yapılmadı.


## Devam paketi — süreçler arası tercih ve şablon kilidi

- `zapsnap_file_lock.py`: Windows `msvcrt.locking`, Unix `fcntl.flock` kullanan, dosya kaldırma yarışını engellemek için kalıcı bırakılan ortak ayar klasörü kilidi. İşlem sonlanırsa kilidi işletim sistemi serbest bırakır. Bekleme süresi dolduğunda değişiklik yapmadan hata döner.
- `zapsnap_preferences.py`: dört tercih dosyasının `commit()` ve `recover()` çağrıları aynı kilit altında; iç geri alma yordamları kilidi ikinci kez almadan çalışır. Böylece farklı ZapSnap süreçleri birbirinin geri alma günlüğünü aynı anda kullanmaz.
- `zapsnap_app.py`: kategori şablonunun kaydı da aynı ayar klasörü kilidini kullanır; sembolik bağlantıya yazma reddedilir. Şablonun mevcut tek-dosyalı atomik yazması korunur.
- `update_tests/test_interprocess_lock.py`: ayrı alt süreçte kilit çakışması, kilit bırakma, hata sonrası serbest kalma ve symlink koruması sınanır. Kullanıcı profilindeki gerçek dosyalara dokunulmaz.

### Sınırlar

- Kilit yalnızca aynı protokolü kullanan uygulama işlemlerini eşzamanlar; başka bir programın doğrudan JSON dosyalarını yazmasını engelleyemez.
- Kategori şablonu aynı **kilidi** kullansa da dört tercih dosyasının **tek geri alma günlüğüne dahil değildir**. Birleştirme ve tam geçmiş kurtarma ayrı çalışmadır.
- Windows işletim sistemi altında gerçek çoklu-uygulama kabul testi, GUI ve Setup yükseltme testleri henüz yapılmadı. Sürüm 0.5.10 olarak korunur; yayın yapılmadı.

## Devam paketi — Oturum kurtarmada güvenli kanal geçmişi

- `zapsnap_recovery.py`: eski şema 1 dosyalarını okumayı sürdürür; isteğe bağlı `history` alanıyla şema 2 kayıtlarını kabul eder. Geçmiş en fazla 51 durum içerir; geçersiz imleç, etkin kanallarla uyuşmayan geçmiş ve aşırı büyük kayıtlar reddedilir. Geçersiz kayıtlar değiştirilmez. Kurtarma yalnızca `.zapsnap/unfinished-session.json` dosyasına atomik olarak yazılır.
- `zapsnap_unified_history.py`: **yalnızca bütün geçmiş durumlarında kalıcı tercihler aynı kaldığında** kanal durumlarını kurtarma dosyasına aktarır. Kalıcı tercih değişiklikleri bulunan geçmiş otomatik olarak kurtarılmaz; son kanal durumu korunur. Bu koruma yanlışlıkla eski ülke/kategori/doğrulama ayarlarının diske geri yazılmasını önlemek içindir.
- `zapsnap_app.py`: kurtarılan şema 2 kayıtlarında kanal geri al/ileri al geçmişini yeniden oluşturur; özgün kaynak dosya hâlâ otomatik kaydedilmez.
- `update_tests/test_recovery_timeline.py`: şema 1 uyumu, Ctrl+Z/Ctrl+Y geçmişinin dönmesi, kalıcı tercih değişikliğinde geçmişin devre dışı kalması, bozuk imleç ve bozuk geçmiş reddi için 6 test.

### Kabul ve kalan sınırlar

- `python -m unittest discover -s update_tests -q`: 95 test; **87 başarılı, 8 ortam nedeniyle atlandı, 0 hata** (başsız Linux / Windows gerektiren testler).
- Kategori şablonunun dört tercih dosyasıyla tek kesinti-güvenli işlemde güncellenmesi **henüz yapılmadı**. Tek bir birleşik geçmişe eklenmeden önce aynı geri alma günlüğünde ele alınmalı.
- Tercih değişikliği içeren **tüm** birleşik geçmişi çökme sonrası geri getirme **henüz desteklenmiyor**. Bunu yapmak için diskteki tercih sürümünü kilit altında doğrulayan tutarlı işlem protokolü gerekli.
- Gerçek Windows grafik arayüzü, EXE derlemesi, kurulum/yükseltme ve harici cihaz örnekleri ile kabul testi **yapılmadı**. Sürüm 0.5.10, GitHub ve kullanıcı verileri değiştirilmedi.


## Devam paketi — Kategori şablonunun ortak işlem günlüğüne alınması

- `zapsnap_preferences.py`: artık isteğe bağlı beşinci `template` dosyasını aynı klasörde, aynı süreç kilidi ve **şema 2 geri alma günlüğü** altında yönetir. Dört dosyalı eski şema 1 geri alma günlükleri desteklenir; bozuk kayıt korunur ve yazma durdurulur.
- Şablon listesi boş, tekrarlı veya aşırı uzun olamaz. Kaydetme sırasında hata olursa beş dosyanın önceden var olan baytları geri yüklenir.
- `zapsnap_app.py`: kategori şablonu değişiklikleri artık ayrı bir `template_history` yerine birleşik Ctrl+Z/Ctrl+Y geçmişine kaydedilir. Eski bağımsız şablon yazıcı kaldırılmıştır. Kurtarma günlüğü işlendikten sonra şablon tekrar okunur.
- `update_tests/test_template_transaction.py`: beş dosyada atomik işlem, şablonda hata, kesinti kurtarması, eski dört dosyalı günlük uyumu, bozuk günlük, geçersiz şablon ve birleşik geçmiş testleri eklendi.
- `python -m unittest discover -s update_tests -q`: 103 test, 95 başarılı, 8 ortam nedeniyle atlandı, 0 başarısız.

### Bilinen sınırlar

- Yalnızca kanal bilgisi içeren Ctrl+Z/Ctrl+Y geçmişi çökme kurtarmasına taşınır; kalıcı tercih değişikliklerini içeren geçmiş otomatik uygulanmaz.
- Beş dosya işlemi yalnızca ZapSnap'in ortak kilit protokolüne uyan yazarlar arasında seri hale gelir. Haricî uygulamaların doğrudan dosya değiştirmesi engellenmez.
- Gerçek Windows GUI, kurucu/yükseltme ve donanım örnek testleri bu Linux oturumunda tamamlanmadı. Kaynak sürüm 0.5.10, yayın yok.

## Devam paketi — Tercih parmak izi ve onaylı eski ayar geçişi

- Aktif ZapSnap tercihleri ve logo önbelleği `~/.zapsnap/` altında tutulur; eski `.tv_kanal_duzenleyici` dizini kendiliğinden değiştirilmez. Önceki `~/.zapsnap/` dosyaları üzerine yazılmaz.
- **Araçlar > Eski Ayarları Aktar** mevcut uygun dosyaları listeler, yalnızca kullanıcı açıkça onaylarsa eski beş ayar dosyasını (varsa) kopyalar. Kaydedilmemiş kanal düzenlemeleri sırasında aktarma reddedilir. Sembolik bağlantı kaynakları reddedilir; işlem ZapSnap ayar kilidi altında çalışır. Aktarım yeni ayar görünümünü yükler, geri alma geçmişini sıfırlar. Eski logo önbelleği ve cihaz yedekleri aktarılmaz.
- `zapsnap_recovery.py`: Kurtarma şeması 3, isteğe bağlı kanal-only geri al/ileri al geçmişini ve beş **diskteki** tercih dosyasının SHA-256 parmak izini saklar. Tercih içerikleri kurtarma dosyasına kopyalanmaz. Ayarlar değişirse yalnızca kanal çalışma kopyası kurtarılır ve geçmiş sıfırlanır. Eski şema 1/2 kurtarma kayıtları okunur; şema 2 geçmişi yeni disk kimliği denetimi olmadığı için otomatik geri yüklenmez.
- `update_tests/test_recovery_preference_identity.py` ve `test_migration_ui_contract.py`: Disk tercih değişikliği, eski kayıt uyumu, geçersiz parmak izi ve açık onaylı taşıma bağlantıları test edilir.
- `python -m unittest discover -s update_tests -q`: 110 test; 102 başarılı, 8 Windows/Tk ortamı nedeniyle atlandı.

### Kalan sınırlamalar

- Tam birleşik geçmişte kalıcı tercihleri otomatik yeniden uygulayan çökme kurtarma bilerek devre dışıdır. Gerçek Windows ve GUI üzerinde kullanıcı kabul testi yapılmalıdır.
- Eski logo önbelleği henüz aktarılmıyor. Yerel veri klasörü davranışı Windows'ta doğrulanmalı; eski kurulumun kaldırılması veya sessiz ayar taşınması yoktur.
- Sürüm 0.5.10 geliştirme kaynağıdır; yeni yayın veya GitHub PR oluşturulmadı.


## Aşama 3 toplu geliştirme — arama, düzenleme, sıralama

- `zapsnap_channel_tools.py`: yan etkisiz arama ayrıştırıcısı, yeni liste kopyası üreten çok alanlı toplu düzenleme ve kararlı sıralama şablonları.
- Arama alanları ad, kategori, servis kimliği, URL, logo, kalite, ülke, uydu, frekans, şifre, favori, kapsam. Tırnaklı değer, çok koşullu AND ve negatif koşul destekleniyor. 512 karakter/24 koşul sınırı var; bilinmeyen alanlar reddediliyor.
- **Seçili Kanallar > Toplu Düzenle…**: kategori, ad öneki/soneki, favori üç durum ve logo bağlantısı için onaylı işlem. İlgili kalıcı kategori/ülke/kapsam tercihleri beşli işlem günlüğü üzerinden kaydedilir. Başarısız tercih kaydı kanal listesini değiştirmez; başarılı düzenleme birleşik geçmişe tek adım yazılır. Eski kanal adına bağlı tercih anahtarları diğer benzer kayıtları korumak için silinmez.
- **Sıralama > Akıllı Sıralama…**: TV, haber, aile, favoriler, alfabetik ve özel kategori sırası; önizleme onayı ve tek adım Ctrl+Z desteği. Bilinmeyen kategoriler kendi aralarında stabil kalır.
- `update_tests/test_channel_tools.py` içinde 15 bağımsız regresyon testi eklenmiştir.
- **Doğrulama:** `python -m unittest discover -s update_tests -q`: 125 test, 117 başarılı, 8 ortam (Windows/Tk) nedeniyle atlandı; `compileall` başarılı.
- **Genel cihaz testleri:** `python -m unittest discover -p 'test_*.py' -q`: 21 test, 17 başarısız/6 hata; arşivde haricî `format-research` cihaz örnekleri bulunmadığından tamamlanamadı. Bu koşu geçerli cihaz uyumluluğu kanıtı değildir.
- **Kalan:** Gerçek Windows GUI testi, çoklu favori grupları, liste birleştirmede çakışma çözüm ekranı, cihaz geri yükleme yazıcıları, erişilebilirlik ve yayın testi. GitHub'a yazılmadı; sürüm 0.5.10 korundu.


## Aşama 3 — Çoklu favoriler ve incelemeli liste birleştirme (2026-11-18)

- `zapsnap_favorites.py`: kullanıcı tanımlı favori listeleri; tek kanal birden çok listeye ait olabilir; en fazla 16 liste/kanal ve ad doğrulaması. Üyelikler kanal `attrs` alanına metin olarak kaydedilir, mevcut `favorite` alanı korunur.
- `Seçili Kanallar > Çoklu Favori Listeleri`: seçilileri listeye ekleme/çıkarma, mevcut listeyi yeniden adlandırma ve salt-okunur içerik raporu. Onaylanan veri değişiklikleri ortak geri alma geçmişine kaydedilir.
- `zapsnap_merge.py`: kimliği çoğalan yeni/eski kanal kayıtları ön incelemeyle belirlenir. Kullanıcı her belirsiz kimlik için 'koru' veya 'ayrı ekle' kararı verir; varsayılan korumadır. Eski kayıtları otomatik silme, cihaz yedeğine yazma yoktur. En fazla 200 belirsiz kimlik incelemeye açılır.
- Dosya karşılaştırmasında tekil ve güvenli eşleşmelerde URL/logo güncellemesi devam eder; eski ad, sıra ve favori bilgileri saklanır. Birleştirme tek geçmiş adımı olarak geri alınabilir.
- Özel favori alanı ZapSnap JSON/CSV ve genişletilmiş M3U kaydet-yeniden aç testlerinden geçer. Standart cihazların özel M3U alanını kabul etmesi veya uygulama favori bayrağını koruması garanti değildir; kullanıcıya uyarı gösterilir.
- Kullanıcı başına ayrı, boş ve kalıcı liste kataloğu veya özel favori listelerini doğrudan panelde filtreleme henüz yapılmadı.
- Linux ortamında `python -m unittest discover -s update_tests -q`: 131 test, 123 başarılı, 8 atlandı. Windows gerçek GUI, derleme, cihaz dosyaları ve kurulum testi gereklidir.

## Aşama 3 / Aşama 4 başlangıcı — Favori paneli ve kanal tablosu (2026-11-18)

- `zapsnap_workspace.py`: salt-okunur kategori/özel favori gezinti girdileri, güvenli görünüm eşleştirme ve yalnızca özel favori üyelerinin yerlerini alfabetik A–Z / Z–A sıralayan kopya tabanlı işlem. Üye olmayan kanallar kendi indekslerinde kalır. Mevcut varsayılan ★ Favoriler davranışı değişmez.
- `zapsnap_app.py`: sol panelde Kategoriler, ★ Favoriler ve üye içeren özel favori listeleri gösterilir; özel liste seçilince kanal tablosu filtrelenir. Sol panelde favori yönetimi ve **Favori Listesini Sırala…** bulunur. Sıralama kullanıcı onayıyla ve tek geri alma adımıyla uygulanır. Yeni liste adları/üyelikler değiştikçe panel yeniden hesaplanır.
- Kullanılabilirlik: Ctrl+F aramaya odaklanır; üç panel başlıkları ve durum çubuğu tutarlı stillere kavuştu; görünen ve seçilen kanal sayısı durum satırında bulunur. Sürükleyerek taşıma filtreli/aranmış görünümde engellenir; yanlışlıkla sürükleme için 8 piksel hareket eşiği eklendi.
- `update_tests/test_workspace_favorites.py` ve `test_workspace_ui_contract.py`: yan etkisiz görünüm/sıralama ve başsız ortamda arayüz bağlantısı regresyonu.
- `python -m unittest discover -s update_tests -q`: 139 test; **131 başarılı, 8 atlandı**, başarısız yok. `compileall` kontrolü başarılı.

### Bilinen sınırlar

- Favori listeleri ayrı boş katalog olarak kalıcı değil: liste bir kanala üyeliğini kaybettiğinde sol panelden kaybolur. Kalıcı kullanıcı tanımlı boş liste kataloğu sonraki aşamadır.
- Sıralama yalnızca özel favori üyelerinin mevcut konumlarında yapılır; diğer liste ve ana sıra koruması için bilinçli tercih. Özel favori listelerinin cihaz formatına dışa aktarılması garanti değildir.
- Modern arayüz için sadece ilk tipografi/stil ve navigasyon iyileştirmeleri yapıldı. Koyu/açık/sistem tema, erişilebilirlik testleri, Windows GUI, EXE, cihaz ve kurulum/yükseltme kabul testleri yapılmadı. GitHub'a commit/PR gönderilmedi. Sürüm 0.5.10 korunur.

## Aşama 4 başlangıcı — favori kataloğu ve görünüm seçenekleri (18.11.2026)

- `zapsnap_ui_settings.py` yeni: `.zapsnap/ui_preferences.json` için boyut sınırlı okuma, veri doğrulama, atomik kayıt, sembolik bağlantı reddi.
- **Boş özel favori listeleri:** Listeye kanal eklemeden ad oluşturulabilir, boş olduğu sürece silinebilir, sol panelde `0` sayısıyla gösterilir. Boş liste adları uygulama arayüz ayarlarında tutulur; başka bilgisayara yalnızca kanal dosyası taşınırsa boş adlar **taşınmaz**. Dolu listelerin üyelikleri önceki kanal dosyası metadata sistemiyle korunur.
- **Açık/koyu/sistem görünümü:** Görünüm menüsünden seçilir. Sistem modu Windows'un AppsUseLightTheme ayarını açılışta veya tema seçildiğinde okur; işletim sisteminin değişikliklerini canlı takip etmez. Bazı sistem pencereleri, yazı/etiketler ve güncelleyici dış bileşenleri henüz baştan sona tema denetiminden geçmedi.
- **Panel genişlikleri:** Geniş düzende kullanıcı ayarladığı iki bölme boyutunu uygulama ayarlarına kaydeder, yeniden açılışta uygular ve sıfırlama komutuyla varsayılana döner. Dar düzende sekmeli görünüm korunur.
- Testler: `python -m unittest discover -s update_tests -q` → 146 çalıştı, 138 başarılı, 8 ortam nedeniyle atlandı. Gerçek Windows arayüzü, DPI, ekran okuyucu ve kurulum kabul testi **yapılmadı**.
- Bu ZIP geliştirme kaynağıdır; Windows sürümü yayımlanmadı. GitHub deposuna gönderilmedi.

## Aşama 4 devamı — tablo sütunları, klavye ve ekran ölçeği (18.11.2026)

- `zapsnap_columns.py`: 13 sütunun görünürlüğü ve sırası için saf doğrulama/taşıma yardımcıları. Kanal adı gizlenemez; geçersiz/tekrarlı sütun ve eksik sıra reddedilir.
- `zapsnap_ui_settings.py`: mevcut ayarları bozmadan `column_visible` ve `column_order` alanları; önceki JSON ayarları varsayılan sütunlarla okunur. Tercihler atomik kaydedilir, geçersiz güncelleme mevcut dosyayı değiştirmez.
- `zapsnap_app.py`: başlığa sağ tıklayarak görünür sütunları seçme, başlık sütununu sola/sağa taşıma, sütunları varsayılana döndürme; yeniden başlatınca sütun düzeni korunur. Mevcut yatay/dikey kaydırma ve kayıt formatları değiştirilmez.
- Klavye: F6 ile kategori/kanal/ayrıntı alanları arasında odağı değiştirir; dar sekmeli düzende ilgili sekmeyi açar. Tablo üzerinde Home/End ilk/son görünen kanalı seçer; arama alanında Esc aramayı temizler ve tabloya geçer.
- `zapsnap_layout.py`: ilk pencere boyutunu mevcut ekranın ölçülerine uyarlar; tablo satır yüksekliğini Tk ölçeklemesine göre sınırlı şekilde ayarlar. Gerçek Windows yüksek-DPI ve ekran okuyucu kabul testi gereklidir.
- `update_tests/test_column_layout_accessibility.py`: 12 yeni test. `python -m unittest discover -s update_tests -q` → 158 test; 150 başarılı, 8 ortam nedeniyle atlandı; derleme başarılı.
- Henüz gerçek Windows GUI, DPI, tema ve EXE kurulum kabul testleri yoktur. Kaynak ZIP çalışma paketidir, yayın değildir; GitHub'a gönderilmedi. Sürüm `0.5.10` korunur.

## Aşama 4 devamı — tema bütünlüğü, panel odağı ve klavye yardımı (18.11.2026)

- `zapsnap_theme.py`: açık ve koyu mod için tek kaynaklı renk paleti; geçersiz mod reddi ve panellerin alt bileşeninden gerçek paneli saptayan saf yardımcı.
- Ana ekranın ttk teması ile uygulama içi Tk `Text`, `Listbox`, `Canvas` ve `Menu` alanları tema değişikliğinde uyumlu güncellenir. Açılan uygulama içi pencerelerdeki native alanlar da oluşturulduktan sonra aynı renk şemasıyla biçimlendirilir. İşletim sisteminin kendi yerel dosya/mesaj kutularının görünümü uygulamanın kontrolünde değildir.
- `Görünüm > Sistem Temasını Yeniden Algıla` komutu Windows'un mevcut açık/koyu tercihini yeniden okur. Otomatik canlı Windows tema dinleyicisi yoktur.
- `F6` artık odak panelin içindeki bir giriş alanındayken de doğru sonraki panele geçer; `Shift+F6` önceki panele gider. `F1` ve Yardım menüsü kısayol listesini sunar.
- Yeni saf yardımcılar ve arayüz bağlantıları için `update_tests/test_workspace_theme_focus.py` eklendi. Linux başsız ortamda `python -m unittest discover -s update_tests -q`: **163 test, 155 başarılı, 8 ortam nedeniyle atlandı**. Python derleme kontrolü başarılı.
- **Açık kalanlar:** Windows GUI/DPI/ekran okuyucu kabul testleri, sistem temasının canlı izlenmesi, bazı işletim sistemi mesaj kutularının kontrastı ve gerçek cihaz örnekleri. Bu ZIP yayın değildir; sürüm 0.5.10 korunur.

## Aşama 5 — Salt okunur cihaz doğrulama, uyumluluk matrisi ve Enigma2 sağlamlaştırması (18.11.2026)

- `zapsnap_device_report.py`: **Dosya İşlemleri > Dosya Uyumluluğunu İncele…** komutu için kaynak dosyaya dokunmayan doğrulama. Destek ancak mevcut kanal okuyucusu girdiyi gerçekten ayrıştırabiliyorsa doğrulanmış sayılır. Rapor dosya adı, boyut, SHA-256, biçim ailesi, kanal sayısı, salt okunur kullanım sınırı ve genel veri kaybı uyarılarını içerir. Kanal adı, yayın URL'si veya kanal içeriği rapora kopyalanmaz.
- `zapsnap_device_matrix.py`: **Dosya İşlemleri > Cihaz Uyumluluk Matrisi** salt okunur raporu. Samsung Tizen SQLite, LG belirli XML TLL, TCL DtvData, Hisense belirli DB, Sony SdbXml, Sharp başlıklı CSV, VDR ve Enigma2 lamedb v4 gibi yalnızca mevcut okuyucuların tanıdığı **şemalar** işaretlidir. Vestel/Regal/SEG, Panasonic, Philips ve Samsung SCM gibi doğrulanmamış biçimler destekleniyor olarak gösterilmez.
- `dreamstar_import.py`: Enigma2 `lamedb v4` için 16 MiB kaynak, 50.000 servis ve 30.000 transponder sınırları, eksik transponder/servis satırları için hatalı girdiyi güvenle reddetme. Cihaz geri yazımı kapalı kalır; lamedb v5 desteklendiği iddia edilmez.
- Hatalı ZIP/SQLite/XML biçimleriyle uyumluluk incelemesinde güvenli olumsuz rapor sunulur; özgün dosya değiştirilmez. Cihazın kendi geri yükleme biçimine yazma veya otomatik onarma uygulanmaz.
- Yeni birim testleri `update_tests/test_device_report.py`; genel koşu: **175 test, 167 başarılı, 8 Windows/grafik ekran koşulu nedeniyle atlandı, 0 başarısız**.
- **Açık sınırlar:** Gerçek cihaz örnekleri bu kaynak ZIP'de yoktur; bütün marka/model aileleri için format desteği, gerçek Windows GUI ve cihaz geri yükleme testi yapılmadı. Arayüz komutları başsız sözleşme testlerinden geçti; fiziksel Windows kontrolü gereklidir.

## Aşama 5 devamı — Enigma2 bouquet dizini ve ayrıntılı tanılama (18.11.2026)

- `dreamstar_import.py`: Salt okunur Enigma2 TAR incelemesinde isteğe bağlı `enigma_db/bouquets.tv` ve `enigma_db/bouquets.radio` dosyaları, yalnızca desteklenen standart `FROM BOUQUET "userbouquet.*" ORDER BY bouquet` referanslarıyla doğrulanır. Dizindeki hedef dosya arşivde bulunmazsa içe aktarma **reddedilir**; bilinmeyen referans türleri destekleniyor diye gösterilmez.
- Bouquet metninde satır uzunluğu ve servis sayısı, lamedb içinde satır uzunluğu ve `end` sonrası gereksiz kayıt denetimi eklendi. Favori servis referansları alan sayısı ve sayı sınırlarını doğrular. Kaynağa yazma yoktur.
- Bir bouquet dizininin bulunması **bütün favorilerin bilindiği** anlamına gelmez: eşleşmeyen kanalların favori durumu `unknown` kalır; eksik dizin için uyarı gösterilir.
- `zapsnap_device_report.py`: Dreamstar TAR uyumluluk raporunda yalnızca toplu transponder/bouquet/eşleşen favori sayıları ve bouquet dizini varlığı gösterilir. Kanal adları veya servis URL'leri rapora eklenmez.
- `update_tests/test_enigma_bouquet_indexes.py`: sentetik TAR yedekleri üzerinden dizin eşleşmesi, eksik hedef, güvensiz referans, kayıtsız dizin, uzun satır, eksik servis alanı ve kaynak dosyanın değişmemesi regresyonları.
- Testler: `python -m unittest discover -s update_tests -q` → **181 test, 173 başarılı, 8 atlandı, 0 başarısız**. Cihaz geri yazımı kapalı; Windows gerçek cihaz ve EXE testleri bu ortamda yapılmadı. Bu ZIP geliştirme kaynağıdır, yayın değildir; sürüm 0.5.10 korunur.


## Aşama 5 devam — açık okuyucu yönlendirmesi ve salt okunur önizleme

- `zapsnap_device_readers.py`: yalnızca uygulamanın kendi güvenilir okuyucularını kullanabilen açık `Reader` kayıt yapısı ve tekil şema eşleşmesi. Eşleşme yoksa veya birden fazla okuyucu seçilirse işlem durur; cihaz dosyalarının kendi kodunu yükleyen bir eklenti sistemi **değildir**.
- `device_import.py`: mevcut Samsung/TCL/Hisense SQLite, LG/Sony XML ve Sharp/VDR metin ayrıştırıcıları, şema deliline göre seçilen kayıt katmanından çağrılır. Diğer arşiv yolları ve mevcut okuyucular korunur. Cihaza geri yazma desteklenmez.
- `Dosya İşlemleri > Dosya Kanal Önizlemesi…`: seçilen kaynağı salt okunur doğrular ve ilk 12 kanal adını (en fazla 80 görünür karakter) gösterir. Kontrol karakterleri ve yön değiştiren Unicode kontrol işaretleri temizlenir; URL, servis kimliği ve kaynak ham alanları gösterilmez.
- Gizlilik: normal uyumluluk raporu kanal isimlerini **göstermez**; kanal önizlemesi yalnızca açık kullanıcı eylemiyle etkinleşir. Rapordan çıktı otomatik kaydedilmez.
- Doğrulama: `python -m unittest discover -s update_tests -q` — 191 test, 183 başarılı, 8 ortam nedeniyle atlandı. Bilinmeyen SQLite, tanınmayan Sony sürümü, doğru Sharp CSV, belirsiz eşleşmeler ve veri değişmezliği senaryoları ayrıca test edildi.
- Kalan sınırlar: takılabilir üçüncü taraf okuyucular yoktur (güvenlik gereği); yalnızca doğrulanmış şemalar okunur. Windows GUI, cihaz örnekleri, kurulum ve yüksek DPI testleri ayrıca gereklidir.

## Aşama 5 devam — Enigma2 şema sürümü ve gizlilik korumalı tanılama (18.11.2026)

- `zapsnap_schema_probe.py`: yalnızca dosya başlığının ilk 128 baytını inceleyen salt okunur şema ipucu katmanı. `eDVB services /4/` ve `/5/` tanınır; dosya uzantısı cihaz uyumluluğu delili olarak kullanılmaz. SQLite/ZIP başlığı tek başına doğrulanmış cihaz okuyucusu anlamına gelmez.
- `zapsnap_app.py`: v5 başlığı genel ikili dosya gibi yönlendirilmez; Enigma2 ailesi olarak algılanır, ancak desteklenmeyen sürüm ayrıştırılmaya zorlanmaz.
- `dreamstar_import.py`: v5 veya diğer geçerli sürüm başlıkları açıkça reddedilir. Bu, **v5 okuma desteği değildir**. v4 ayrıştırıcısı korunur.
- `zapsnap_device_report.py`: tanılama kodu (`VERIFIED_READ`, `UNSUPPORTED_SCHEMA_VERSION`, `INVALID_ARCHIVE`, `SCHEMA_NOT_VERIFIED`) ve tanınan şema sürümü rapora eklendi. Bir kanal adı, yayın adresi veya cihaz ham kayıtları otomatik rapora alınmaz. Kodlar kullanıcıya destek sınırını söyler; düzeltme/geri yazma işlemi yapmaz.
- `update_tests/test_schema_version_diagnostics.py`: yanlış başlık eşleştirmesi, v5'in kesin reddi, v4 doğrulaması, gizlilik ve kaynak değişmezliği için 4 test.
- Testler: `python -m unittest discover -s update_tests -q` → **195 test; 187 başarılı, 8 Windows/grafik koşulu nedeniyle atlandı, 0 başarısız**. Windows GUI, örnek cihazlar ve EXE kabul testleri hâlâ gereklidir. Bu ZIP yayın değildir, sürüm 0.5.10 korunur.

## Aşama 5 devam — Enigma2 lamedb v5 uydu alt kümesi (18.11.2026)

- `dreamstar_import.py`: Kamuya açık Enigma2 v5 satır yapısına dayalı, sınırlandırılmış **DVB-S/S2-only** okuyucu eklendi. `t:` transponder ve `s:` servis kayıtları ile CSV kurallarına uygun tırnak içindeki virgüllü kanal adları ayrıştırılır. Kimlik alanları, yinelenen servis/transponder, eksik transponder ve kayıt uzunlukları doğrulanır. `lamedb v4` mevcut okuyucusu korunur.
- Enigma2 TAR yedekleri `enigma_db/lamedb5` veya `enigma_db/lamedb` dosyalarından **tam olarak birini** içeriyorsa okunur. İkisini birden içeren belirsiz yedek reddedilir. Desteklenen standart bouquet eşleştirmesi v5 servisleri için de çalışır; favori durumu eksikse `unknown` kalır.
- DVB-T/DVB-C veya tanınmayan v5 kayıtları içeren dosyalar içe aktarılmaz; `UNSUPPORTED_SCHEMA_VARIANT` tanılama kodu bu alt tür için sağlanır. V5'in tüm olası üretici/sürüm varyantları veya fiziksel cihaza yazma **desteklenmez**.
- `zapsnap_app.py`, `device_import.py`, `zapsnap_device_report.py`, `zapsnap_device_matrix.py`, `zapsnap_schema_probe.py` bağımsız v5 ve TAR yönlendirmesini kullanır. Başlığı tanımak tek başına doğrulanmış destek anlamına gelmez; gerçek okuma başarılı olmalıdır.
- `update_tests/test_enigma_v5_satellite.py`: sentetik v5 DVB-S/S2, tek başına dosya, TAR + bouquet, yinelenen kayıt, eksik transponder, desteklenmeyen tuner türü, gizlilik ve kaynak değişmezliği testleri eklendi. Eski v5 genel reddi testi, eksik kanal içeren v5 verisinin güvenli reddini doğrulayacak şekilde güncellendi.
- `python -m unittest discover -s update_tests -q`: **202 test, 194 başarılı, 8 ortam nedeniyle atlandı, 0 başarısız**. Python derleme kontrolü başarılı.
- **Kabul sınırları:** Açık kaynak format belgesine göre sentetik kayıtlar sınanmıştır; bu paket gerçek cihazdan alınmış v5 yedekleriyle, Windows GUI/DPI ile veya EXE/kurulumla doğrulanmamıştır. Cihaza geri yazma kapalıdır; sürüm `0.5.10` geliştirme kaynağıdır ve henüz GitHub'a gönderilmemiştir.


## Aşama 5 — gerçek cihaz örneği / CI güvenilirliği (18.11.2026)

- `test_device_import.py`: Haricî gerçek cihaz örnekleri yerelde yoksa test `skip` gerekçesini açık gösterir. **Windows CI `ZAPSNAP_REQUIRE_DEVICE_FIXTURES=1` ile çalışır; örnek yoksa başarısızlık olarak durur.** Örnek eksikliği bir ayrıştırıcı başarısızlığına dönüştürülmez.
- `packaging/test_fixtures.py`: yalnızca manifestte belirtilen **sabit commit ve tam URL** kabul edilir; yol kaçışı ve symlink reddi, 64 MiB sınırı, SHA-256 doğrulaması ve atomik yazma kullanılır. İndirme işlemi açıkça çağrıldığında gerçekleşir; modülü içe aktarmak indirmeyi tetiklemez.
- `packaging/fixture_audit.py`: ağ erişimi olmadan manifestteki örneklerin eksik / doğrulanmış / özeti uyuşmayan durumlarını raporlar. Gerçek kanal içeriklerini veya kişisel dosyaları göstermez. Windows CI'da genel regresyon testinden önce zorunlu olarak çalışır.
- `update_tests/test_fixture_provenance.py`, `update_tests/test_fixture_audit.py`: ağsız sentetik testlerle güvenli yol, sabit kaynak, SHA-256, içerik sınırı, mevcut dosyanın korunması, katı CI davranışı ve denetim testi eklendi.
- Bu ortamda `python -m unittest discover -s update_tests -q`: **210 test, 202 başarılı, 8 ortam nedeniyle atlandı, 0 başarısız**. Genel GUI testleri `tkinterdnd2` eksikliği nedeniyle yüklenemiyor; fiziksel cihaz, Windows GUI/EXE/kurulum testleri bu ZIP'te doğrulanmadı. `fixture_audit.py` beklenen şekilde mevcut olmayan kamuya açık örnekler için exit code 1 döner.
- Geliştirmeler yalnızca kaynağa uygulanmıştır; cihaza geri yazma hâlâ yoktur. 0.5.10 sürümü korunur.

## Aşama 5 — Panasonic / Philips gerçek örnek adaylarının sabitlenmesi (18.11.2026)

- GitHub ChanSort deposunun `8f9bb2069b3a08f9f3ee09c3d09421fe22b8e987` commit'inde iki Panasonic ve dört Philips dosyasının yol, boyut ve Git blob SHA-1 meta verileri kontrol edildi.
- `device-fixture-candidates.json`: bu altı örnek **inceleme adayı** olarak eklendi. Byte'lar indirilmedi; SHA-256'ları bilinmiyor, aktif test/kullanıcı desteği değiller.
- `packaging/fixture_candidates.py`: commit/yol/metadata doğrulama; kullanıcı tarafından açıkça `--download` denirse örneği yalnızca izole araştırma dizinine alma, Git blob + SHA-256 denetimi, var olan dosyanın üzerine yazmama. Gizli dosya veya kurulu uygulama değişikliği yapılmaz.
- `update_tests/test_fixture_candidates.py`: sentetik baytlarla sabit kaynak, yol kaçışı, Git blob doğrulama, üzerine yazmama ve başarısız indirmede dosya oluşturmama senaryoları.
- Windows CI'ya **ağsız aday metadata kontrolü** eklendi. Mevcut 15 doğrulanmış SHA-256'lı fixture için katı CI denetimi değiştirilmedi.
- İndirme erişimi bu ortamda mevcut değil; 15 aktif örnek de yerelde yok. Gerçek cihaz ayrıştırma / Windows kabul / lisans incelemesi hâlâ açık. Bkz. `docs/GERCEK-CIHAZ-ORNEKLERI.md`.

### Cihaz adayları için güvenli alma/denetleme (18 Kasım 2026)

Panasonic SVL ve Philips ChannelMap adayları için çevrimdışı `--import-dir` ve salt okunur `--audit` eklendi. İndirme/kopyalama hedefleri atomik, üzerine yazmayan yöntemle yayımlanır. Gerçek upstream binary verilerine bu ortamda ağ bağlantısı kurulamadığı için adayların hiçbiri aktif fixture'a terfi ettirilmedi; 220 güncelleme testi: 212 başarılı, 8 atlandı. Cihaz uyumluluğu, Windows GUI ve EXE/kurulum testleri henüz doğrulanmadı.

### 18 Kasım — gerçek cihaz örnekleri: güvenli ayrıştırıcı denetimi
- `packaging/fixture_candidates.py --probe` komutu eklendi: yalnızca bayt düzeyinde doğrulanmış adaylar açılır; sonuçlar kanal ismi ve URL içermez. Sürüm/şema başarısı yalnızca fiilen okunan aday için geçerlidir, marka geneli için değildir.
- `packaging/test_fixtures.py` mevcut bozuk örnekleri indirmeyle ezmez; beklenmeyen URL yönlendirmesini reddeder. Ağ/dosya koruma ve gerçek Sharp CSV ayrıştırıcısını kullanan sentetik testler eklendi.
- Bu çalışma ortamında adayların gerçek baytları halen mevcut değil; 6/6 `missing`, hiçbir yeni Panasonic/Philips uyumluluğu iddia edilmez. Windows gerçek cihaz ve CI kabul testleri halen açık.

### 18 Kasım — Gerçek 21 cihaz örneğiyle uygulamalı regresyon
- Kullanıcının `format-research.rar` arşivinden 21 gerçek örnek ayrı çalışma alanına alındı; içerik baytları dağıtım paketine eklenmedi.
- Philips ChannelMap 125 XML (382 kanal) ve ChannelMap 30 Android TV SQLite (1246 kanal) için yeni salt okunur okuyucular eklendi.
- Mevcut 15 cihaz örneğinin hepsi tekrar açıldı. `real-device-regression.json` SHA-256 ve beklenen sonuçları sabitler; `zapsnap_real_fixture_regression.py` güvenilir örnekler mevcutsa 21/21 doğrular.
- Philips yardımcı `Favorite.xml`/`list.db` ve Panasonic özel ikili `svl-*.db` tekil kanal kaynağı olarak reddedilmeye devam ediyor. Cihazlara geri yazma kapalı.
- Ayrıntılı rapor: `docs/GERCEK-CIHAZ-21-ORNEK-SONUCLARI.md`.


## Philips favori eşleştirmesi ve Panasonic SVL incelemesi

- Philips ChannelMap 125 ve 30 için aynı klasördeki yardımcı favori dosyaları salt okunur ve şema kontrollü eşleştirildi.
- Gerçek örneklerde favori kanal sayıları 207 ve 26 olarak doğrulandı; 21 örnek regresyonuna sabitlendi.
- Panasonic özel ikili başlığı incelendi, ancak alan semantiği doğrulanmadan okuyucu açılmadı.
- Ayrıntılar: `docs/PHILIPS-FAVORILER-PANASONIC-INCELEME.md`.

## Panasonic ikili örnek denetimi ve Windows CI gerçek şema kapısı (18.11.2026)

- `packaging/panasonic_svl_audit.py` eklendi: iki **kamuya açık** Panasonic SVL örneğinin SHA-256/boyutunu salt okunur kontrol eder. Ham veri, kanal adı ve dosya yolu raporlamaz. **Panasonic okuyucusu değildir**; destek durumu değişmedi.
- Kullanım: `python packaging/panasonic_svl_audit.py --cable <svl-cable.db> --sat <svl-sat.db>`.
- Windows CI şimdi sabitlenmiş 15 aktif örnek + 6 Philips/Panasonic adayını indirip **21 örnek için gerçek ayrıştırıcı regresyonunu** derleme öncesinde zorunlu çalıştıracak. SHA-256 doğrulaması tek başına geçme nedeni sayılmaz; hata varsa aday oluşturulmaz.
- Bu CI değişikliğinin GitHub Actions üzerinde gerçekten geçtiği henüz doğrulanmadı. Yerel Linux güncelleme testleri gerçek Windows kurulum kabul testlerinin yerini tutmaz.
- Örnek dosya baytları kaynak paketine eklenmez; kişisel cihaz/yedek verileri kullanılmaz.
