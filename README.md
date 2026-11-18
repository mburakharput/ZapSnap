# ZapSnap v0.5.10

Windows TV kanal listesi düzenleyicisi. Çalışma kopyalarında sıralama, filtreleme, sınıflandırma ve desteklenen formatlardan içe aktarma işlevleri sağlar. **Cihaz yedeklerini değiştirmez veya cihaz üzerinde geri yükleme yapmaz.**

## Kaynaktan çalıştırma

Python 3.13 ve Windows önerilir.

```powershell
python -m pip install -r requirements.txt
python zapsnap_app.py
```

Ana giriş dosyası `zapsnap_app.py` olarak adlandırılmıştır. `zapsnap_legacy_v04.py` yalnızca v0.4 biçim uyumluluğunu doğrulayan regresyon testlerinde kullanılır; dağıtım EXE’sine dahil edilmez.

## Windows uygulaması derleme

```powershell
.\build-windows.ps1 -Version 0.5.10
```

Bu komut bağımlılıkları hazırlar, sabitlenmiş test örneklerini edinir, testleri çalıştırır ve kurulum yapılabilir **uygulama dosyalarını** `dist\` kökünde üretir. Inno Setup ve Setup EXE üretimi bu işlemde **yoktur**. Ana çalıştırılabilir dosya `windows-build.json` içindeki `executable` alanında belirtilmiştir. Derleme sürümü uygulama arayüzüne ve EXE Windows ürün sürümüne aktarılır.

Kurulum/yayın/güncelleme süreci: [RELEASE.md](RELEASE.md). Desteklenen dosya biçimleri: [DESTEKLENEN-BICIMLER.md](DESTEKLENEN-BICIMLER.md). Sınıflandırma kuralları: [CLASSIFICATION.md](CLASSIFICATION.md).

## Güvenlik ve doğrulama

Uygulama yalnızca önceden güvenilen Ed25519 açık anahtarıyla doğrulanmış yayın manifestindeki kurulum dosyasını indirir. Manifest ve kurulum dosyası için SHA-256, boyut, sürüm, etiket ve uygulama kimliği kontrolleri bulunur. Yerel cihaz yedekleri, veritabanları ve imza özel anahtarları derleme paketine alınmaz.

## Devam eden güvenlik ve düzenleme çalışmaları

Bu kaynak paketi yayımlanmamış geliştirme tabanıdır; yeni bir Windows sürümü değildir.
Yapılanlar, tamamlanmayan özellikler ve Windows kabul gereksinimleri:
[docs/GELISTIRME_DURUMU.md](docs/GELISTIRME_DURUMU.md).

## Geliştirme paketi: oturum kurtarma

Kaydedilmemiş kanal düzenlemeleri için yerel kurtarma dosyası (`~/.zapsnap/unfinished-session.json`) düzenlemelerden sonra otomatik hazırlanır. Program tekrar açıldığında kullanıcı **kurtar / sil / koru** arasında seçim yapar. Kurtarılan liste hiçbir zaman kaynak cihaz dosyasının üzerine yazılmaz; ayrı bir çalışma çıktısı olarak kaydedilmelidir. Kurtarma dosyası kişisel kanal bilgileri içerebilir ve dışarı gönderilmez. Kurtarma kaydını koruyup yeni çalışmaya devam ederseniz önceki kaydın üzerine yazmamak için yeni oturumun otomatik kurtarması devre dışı kalır. Ayrıntılı sınırlar: `docs/GELISTIRME_DURUMU.md`.

## Kanal yönetimi — geliştirme aşaması 3 (kaynak önizlemesi)

- **Seçili Kanallar > Toplu Düzenle…**: Seçili kanallara kategori, ad öneki/soneki, favori durumu ve HTTP(S) logo adresi uygulanabilir. Boş alanlar korunur; değişiklikler önce onay ekranında gösterilir. Uygulama özgün kaynak dosyayı değiştirmez; tek Ctrl+Z adımıyla geri alınır.
- **Sıralama > Akıllı Sıralama…**: TV, haber, aile/çocuk, favoriler önce, alfabetik ve yalnızca bu işlem için özel kategori sırası. Sıralama kararlıdır; kategorisi tanınmayan kanalların göreli sırası korunur.
- **Alan bazlı arama**: `ad:TRT`, `kategori:Haber`, `kalite:HD`, `ülke:Türkiye`, `uydu:Türksat`, `şifre:Şifresiz`, `favori:evet`, `kapsam:Ulusal`, `id:...`, `url:...`, `frekans:...` alanları kullanılabilir. Birden fazla koşul birlikte aranır; başına `-` eklemek koşulu dışlar, çok sözcüklü değerleri tırnak içine alın: `ad:"TRT Haber" -kategori:Spor`. Bilinmeyen alanlar açık hata verir. Arama yalnızca görünümü filtreler.

Bu özellikler **0.5.10 geliştirme kaynağına** eklenmiştir; henüz gerçek Windows arayüz/kurulum kabulü yapılmamıştır. Favori **grupları** yöneticisi, çakışma çözüm ekranı ve cihaz bazlı dışa aktarma bu teslimatın kapsamı dışındadır.

## Çoklu favoriler ve yeni listeyle karşılaştırma

Seçili kanalların özel favori listelerine alınması **Seçili Kanallar > Çoklu Favori Listeleri** menüsünden yapılır. Bu listeler mevcut ★ Favoriler işaretini değiştirmez. Özel liste etiketleri ZapSnap JSON/CSV ve genişletilmiş M3U ile taşınır; başka cihazların bunları işlemesi garanti edilmez.

**Dosya İşlemleri > Yeni Listeyle Karşılaştır** artık yinelenen/belirsiz kanal kimliklerini inceleme penceresinde gösterir. Her çakışmada 'mevcut kayıtları koru' veya 'yenileri ayrı ekle' kararı verilir. Özgün kaynak dosya değiştirilmez, değişiklikler önce bellekte uygulanır ve geri alınabilir.
