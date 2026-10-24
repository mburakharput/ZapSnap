# Kanal-i-zasyon: GitHub merkezli sürüm hazırlığı

Kaynak özel repoda kalır; kurulumlar `mburakharput/uygulama-guncellemeleri` içinde yayımlanır. Aday sürüm: 0.5.6.

Windows akışı önce testleri çalıştırır, PyInstaller ile uygulamayı ve Inno Setup ile kullanıcı başına kurulumu oluşturur. Sonuç yalnız GitHub Actions artifact olarak saklanır. Bu akış release yayımlamaz; token veya yayınlama yetkisi istemez.

## Etkinleştirme için kalan doğrulamalar

1. Yardımcı araç gerektiren uygulamalarda `build-dependency.json` ile eşleşen ZIP'i erişilebilir bir GitHub release asset konumuna koyup `BUILD_BUNDLE_URL` repo değişkenini ayarlayın. Yerel hazırlıkta araç ZIP'leri ayrı üretilmiştir. Kaynak kod deposuna ikili araç kopyalamayın.
2. Temiz Windows hesabında açılış, dosya yolları ve eski sürüm üzerine kurulum/kaldırma testi yapın; kişisel ayar ve katalogların korunduğunu doğrulayın. Gerçek kişisel arşivle test yapmayın.
3. Kurulum dosyasını Windows tarafından güvenilen yayıncı sertifikasıyla imzalayın. İzin verilen sertifika parmak izlerini `update_config.py` ve `release-config.json` içinde aynı tutun. Boş liste veya geçersiz imza otomatik indirme/kurulumu engeller. İmzalama anahtarı kaynak kodda veya pakette tutulmaz.
4. İmzalamadan sonra SHA-256 özetini yeniden hesaplayın. İlk kez güncelleyici içeren sürüm mevcut eski EXE'lere kendiliğinden eklenmez; bir defa kurulum gerekir.
5. Yalnız incelenmiş Setup EXE, SHA-256 ve kişisel bilgi içermeyen sürüm notlarını açık repoda `Kanal-i-zasyon-v0.5.6` etiketiyle release taslağına ekleyin. Asset adı `Kanal-i-zasyon-0.5.6-Setup-x64.exe` olmalıdır. Taslak/yayımlanmamış sürümler uygulamada görünmez. Manuel onaydan sonra yayımlayın.

Güncelleyici uygulamaya özgü etiketleri süzer, sürüm düşürmez, HTTPS adresini ve dosya boyutunu doğrular, SHA-256 ile Windows yayıncı imzasını kontrol eder. Kullanıcının Güncelleştir onayından sonra doğrulanmış kurulum hazırlanır. Uygulama mevcut kaydetme/kapatma korumaları üzerinden kapanır; bağımsız kurulum yardımcısı eski işlemin gerçekten bitmesini bekler, SHA-256 ve yayıncı imzasını tekrar doğrular, kullanıcıya ait aynı kurulum dizinini sessizce günceller ve uygulamayı yeniden açar. Devam eden işlem veya iptal edilmiş kapatma durumunda kurulum başlamaz. Taşınabilir/kaynaktan çalışan kopyalar sessizce kurulu uygulamaya dönüştürülmez; ilk Setup kurulumu gerekir. Ayar/katalog/oturum dosyaları kurulum paketine alınmaz. Mevcut veri konumları korunmuştur.

## Otomatik inceleme taslağı

`Prepare reviewed release draft` akışı yalnız main üzerinde elle başlatılır. Bu commit'in başarılı main-push derlemesinin run ID'sini ister; başka commit, PR derlemesi veya başarısız çıktı reddedilir. Artifact adı, uygulama, sürüm, commit ve SHA-256 yeniden doğrulanır. Mevcut release'in üzerine yazılmaz; yalnız Setup EXE, SHA-256 ve yapılandırılmış derleme kaydı açık dağıtım reposunda **yayımlanmamış taslağa** eklenir. Akış hiçbir zaman yayımlama işlemi yapmaz.

Bunun için özel kaynak reposunun Actions secrets alanına `PUBLIC_RELEASE_TOKEN` adıyla, yalnız `mburakharput/uygulama-guncellemeleri` reposunda Contents okuma/yazma yetkisi olan bir dağıtım yetkisi kullanıcı tarafından tanımlanmalıdır. Bu oturumda yeni erişim anahtarı oluşturulmadı. Anahtar uygulamaya, kaynak dosyalara veya sohbet mesajına konmaz. Kaynak deposunun varsayılan iş tokenı salt okunur kalır.

## Ana menü ve yeni sürüm bildirimi

Kurulu uygulama açılıştan kısa süre sonra ve açık kaldığı sürece altı saatte bir arka planda sürüm denetler. Aynı yeni sürüm oturum başına yalnız bir kez bildirilir; ana menüde Güncellemeler → Güncelleştir görünür. İnternet hatası veya yeni sürüm olmaması otomatik kontrolde ileti kutusu açmaz. Elle Güncellemeleri kontrol et seçeneği sonucu kullanıcıya gösterir. Kaynak/test çalıştırmalarında kendiliğinden ağ isteği başlatılmaz.
