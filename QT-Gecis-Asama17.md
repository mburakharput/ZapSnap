# PySide6 geçişi — Aşama 17: Kalıcı güvenli oturum kurtarma

Aşama 16 çalışma kopyası, GitHub ana dalının d1b00e6d665e0ec2064c0abe30c8a333c728b8c4 commit'i ile karşılaştırıldı. Ortak çalıştırılabilir kaynaklar satır sonları dışında aynıydı. Önceki Qt aşamaları korunarak aşağıdakiler eklendi.

- Qt'nin kendi `unfinished-qt-session.json` dosyası kullanılır. Tk kurtarma ve tercih dosyalarına yazılmaz; eski kurtarma listesini açma seçeneği yalnız kanalları aktarır.
- En çok 40 geri/ileri adımı, güncel liste ve işlem etiketleriyle birlikte saklanır. 16 MiB sınırında önce güncel liste, ardından sığan en yakın geri/ileri adımları korunur. Sınır geçilirse kullanıcı bilgilendirilir.
- Kurtarılmış boş liste de kaydedilmemiş sayılır. Geri alma/ileri alma ve yeni düzenleme davranışı korunur.
- Atomik kayıt, süreçler arası kilit ve dosya özetiyle çakışma kontrolü vardır. Kabul edilmemiş bir kayıt başka bir oturum tarafından sessizce değiştirilmez; Kurtarma sayfasında yükleme/silme kararı verilebilir.
- Başarılı dışa aktarım, özgün duruma geri dönüş veya onaylı kapatma sonrası yalnız oturumun sahip olduğu kurtarma kaydı silinir.
- Beş Qt dışa aktarım yolunda etkin kaynak dosyanın üstüne yazma, sembolik bağlantılar ve kaynağa ait hard link'ler reddedilir.
- `Başlat.bat` korunmuştur. Varsayılan Windows derlemesi şimdilik Tk arayüzünü kullanmaya devam eder.

## Yerel doğrulama

- Qt test grubu: 66 test, 62 başarılı, 4 atlama (PySide6 veya uygun çalışma ortamı eksik).
- Eklenen 15 kurtarma ve kaynak koruma testi başarılı.
- Genel keşif: 369 test; 27 atlama (alt test atlamaları dahil), 6 eski Tk ekran hatası. Aynı ortamda Aşama 16: 354 test, aynı 27 atlama ve aynı 6 hata. Yeni regresyon gözlenmedi.
- Python sözdizimi kontrolü geçti.
- Gerçek Windows Qt penceresi, 21 gerçek cihaz örneği, PackPilot ve kurulum EXE'si bu ortamda doğrulanmadı. Cihaz biçimi kapsamı ve üretim uydu veri akışı genişletilmedi.
