# ZapSnap — Windows paketleme ve yayın güvenliği

## Uygulama derlemesi

Kaynak kökünden veya başka bir PowerShell çalışma dizininden:

```powershell
.\build-windows.ps1 -Version 0.5.10
```

Betinin çalışma kökü, betinin bulunduğu dizinden belirlenir. `-Version` zorunludur ve üç/dört sayısal parçadan oluşur. Bağımlılık hazırlığı, sabitlenmiş açık test örnekleri, uygulama ve güncelleme güvenlik testleri başarısızsa derleme durur. `dist\` her üretimde temizlenir ve Windows için ana EXE ile gereken tüm yan dosyaları içerir. `windows-build.json` içindeki `executable` ana EXE'yi bildirir.

**Burada Inno Setup çalıştırılmaz.** Kurulum adı, görünen ad, yayıncı, hedef klasör, simge, dil, bağlantılar ve sıkıştırma, bağımsız paketleme aşamasının sorumluluğudur. Tarihsel `packaging/setup.iss` ve veri koruma / yükseltme denetimleri paketleme aşaması için korunur; kurulum tarifinin AppId ve güven sınırları bilinçli olarak değiştirilmemelidir.

## İmzalı güncelleme

Mevcut dağıtım deposu: `mburakharput/Software-Releases`.

Manifest adı şu gelenekle bulunur: `ZapSnap-<version>-manifest.json`; imzasının aynı adın `.sig` uzantılı biçimidir. Yayın etiketi `ZapSnap-v<version>` biçimindedir.

Önce manifest ve imza indirilir; içerik önceden güvenilen Ed25519 açık anahtarla doğrulanır. Ancak bundan sonra manifestteki `app`, `version`, `tag`, `name`, `size`, `sha256` alanları denetlenir. `name` güvenli bir düz EXE adı olmalı ve GitHub yayınındaki **tek** asset ile birebir eşleşmelidir. Asset boyutu ve SHA-256 imzalı kayda eşit değilse indirilmez. İndirilen dosya kurulmadan önce SHA-256 ve boyut tekrar denetlenir. Mevcut kullanıcı onayı korunur. Güncelleme için paketleme aracına bağımlılık yoktur.

Yerel imzalama modülü `packaging/release_signing.py` geçerli yapılandırma sürümüyle çeşitli güvenli EXE adlarını destekler. **Özel anahtar kaynağı ağaçtan ve GitHub dışında tutulur.** Manifest adı kurulumun seçilen adından bağımsızdır.

## Kurulum ve yükseltme

Mevcut kurulum tarifi `packaging/setup.iss` içindedir. `packaging/smoke_windows.py` yalnızca uygulamayı açılır doğrular; `packaging/upgrade_windows.py` yalnızca geçici GitHub-hosted Windows ortamında kurulum, yükseltme, geri alma sınırları ve sentetik veri koruma denetimlerini içerir. Kurulum EXE'si üretilmediği için bu son test **ayrı paketleme aşamasında** çalıştırılmalıdır. Genel derleme betiğine kurucu üretimini eklemeyin.

Yayınlama ya da GitHub'da mevcut sürümü değiştirme işlemleri kullanıcı incelemesi ve açık onay olmadan yapılmaz.

## Yeniden markalama ve kurulum geçişi

Uygulama ürün kimliği ve AppId yeni marka için değiştirilmiştir. Bu değişiklik eski kurulumların aynı uygulama olarak yerinde yükseltilmesini **garanti etmez**; mevcut kurulu sürümden geçiş için ayrı bir Windows yükseltme testi ve veri koruma incelemesi gerekir. Önceki sürümün özel imza anahtarı değiştirilmemiştir; yeni marka için manifest ve etiket adları yeni kimliğe göre yayınlanmalıdır.