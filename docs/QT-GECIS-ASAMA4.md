# ZapSnap Qt geçişi — Aşama 4

Bu aşamada mevcut Qt arayüzüne iki yeni sayfa eklendi:

- **Sınıflandırma:** Mevcut sınıflandırma motorunu kullanır; salt okunur öneriler, eşleşme gerekçeleri ve UTF-8 BOM CSV dışa aktarımı sunar. Kanal listesi kullanıcı onayı olmadan değiştirilmez.
- **Güncellemeler:** Var olan imzalı yayımlama doğrulamasını kullanır. GitHub ağ sorgusu ve doğrulanmış kurulum indirmesi GUI iş parçacığının dışında çalışır. Kontrol otomatik olarak dosya indirmez, kurulum ayrı kullanıcı onayına tabidir.

Kısayol: **Ctrl+Shift+I** sınıflandırma ekranını açar.

## Kurulum ve çalıştırma

```powershell
py -m pip install -r requirements-qt.txt
py zapsnap_qt.py
```

## Test komutları

```powershell
py -m unittest tests.ui.test_qt_classification tests.ui.test_qt_window_smoke -v
py -m unittest discover -s tests -p "test_*.py" -q
```

## Kısıtlar

- Qt arayüzü henüz Tkinter sürümüyle tam işlev eşdeğerliğinde değildir.
- Varsayılan başlangıç ve mevcut Windows paketleme sistemi değiştirilmedi.
- Windows/PackPilot kurulumu ve tam Qt GUI testi ayrı bir Windows ortamında doğrulanmalıdır.
- Çevrimiçi dünya uydu kataloğu ve ek cihaz formatları bu aşamanın kapsamında değildir.
- Güncellemeler penceresinde yapılan imza/bütünlük denetimi, mevcut `release_updater` kodunu kullanır. Şifreleme anahtarları değiştirilmedi.
