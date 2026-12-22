<p align="center">
  <img src="assets/zapsnap-256.png" alt="ZapSnap Logo" width="96" height="96" />
</p>

<h1 align="center">ZapSnap</h1>

<p align="center">
  <strong>Windows için TV kanal listesi düzenleme, akıllı sınıflandırma, filtreleme ve desteklenen cihaz formatlarından içe aktarma aracı.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12+" />
  <img src="https://img.shields.io/badge/Security-Ed25519%20%2B%20SHA256-16A34A?style=for-the-badge" alt="Ed25519 Signed" />
  <img src="https://img.shields.io/badge/Platform-Windows-0078D6?style=for-the-badge&logo=windows&logoColor=white" alt="Windows" />
  <img src="https://img.shields.io/badge/License-MIT-indigo?style=for-the-badge" alt="MIT License" />
</p>

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Dil-Türkçe-E30A17?style=for-the-badge" alt="Türkçe" /></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/Language-English-2563EB?style=for-the-badge" alt="English" /></a>
</p>

---

## Öne Çıkan Özellikler

- **Kanal Listesi Düzenleme & Sürükle-Bırak:** Çalışma kopyalarında hızlı sıralama, filtreleme, toplu seçim ve düzenleme (`tkinterdnd2`).
- **Otomatik Kanal Sınıflandırma:** Türksat 42°E kayıtları ve öncelik kurallarıyla kanal kategorileme ve ülke incelemesi ([CLASSIFICATION.md](CLASSIFICATION.md)).
- **Çoklu Cihaz Formatı İçe Aktarma:** Dreamstar ve diğer desteklenen TV/uydu alıcı kanal listesi formatlarını okuma ([DESTEKLENEN-BICIMLER.md](DESTEKLENEN-BICIMLER.md)).
- **Cihaz Güvenliği:** Yalnızca çalışma kopyalarında çalışır; orijinal cihaz yedeklerini değiştirmez.
- **İmzalı Güncelleme Doğrulaması:** Ed25519 açık anahtar ve SHA-256 doğrulamasıyla güvenli sürüm kontrolü; imza veya bütünlük hatasında güncelleme reddedilir.

---

## Kurulum & Çalıştırma

```powershell
git clone https://github.com/mburakharput/ZapSnap.git
cd ZapSnap
python -m pip install -r requirements.txt
python zapsnap_app.py
```

### Windows Uygulama Derlemesi

```powershell
.\build-windows.ps1 -Version 0.5.10
```

`build-windows.ps1` testleri çalıştırır, ardından PyInstaller ile derlemeyi yapar ve sürüm metainfosunu günceller. `-Version` değeri `X.Y.Z` veya `X.Y.Z.W` biçiminde olmalıdır.

### Testler

```powershell
python -m unittest discover -s tests -v
```

Testler `tests/` altındaki paketlerde (`unit`, `devices`, `ui`, `security`, `packaging`) toplanmıştır. Gerçek cihaz örnekleri `format-research/upstream/source` altında bulunmadığında cihaz testleri atlanır; bu, normal bir çalıştırmada hata oluşmaz.

---

## Proje Yapısı

```text
ZapSnap/
|-- zapsnap_app.py                        # Uygulama giriş noktası (kökte kalır)
|-- zapsnap_legacy_v04.py                 # Eski v04 düzenleyici (geriye dönük uyumluluk)
|-- zapsnap_real_fixture_regression.py    # Gerçek cihaz regresyon çalıştırıcısı
|-- src/
|   |-- channels/                         # Kanal analizi ve araçları
|   |-- devices/                          # Cihaz içe aktarma ve format okuyucuları
|   |-- favorites/                        # Favori birleştirme ve sentezleme
|   |-- storage/                          # Tercihler, veri migrasyonu ve kilitleri
|   |-- recovery/                         # Kurtarma ve geçmiş kayıtları
|   |-- updates/                          # İmzalı güncelleyici ve yapılandırma
|   |-- ui/                               # Tema, düzen, kolonlar ve workspace
|-- tests/
|   |-- unit/  devices/  ui/  security/  packaging/
|-- data/                                 # Sabitlenmiş test ve regresyon örnekleri
|-- packaging/                            # Derleme, kurulum ve test araçları
|-- assets/                               # Logo, ikon ve kaynak görseller
|-- build-windows.ps1                     # Windows derleme ve test betiği
|-- ZapSnap.spec                          # PyInstaller tanımı
|-- requirements.txt / requirements-build.txt
```

---

## İndirme

Hazır Windows sürümleri [Software Releases](https://github.com/mburakharput/Software-Releases) deposunda yayımlanmaktadır.

---

## Lisans

Bu proje [MIT Lisansı](LICENSE) altında lisanslanmıştır.