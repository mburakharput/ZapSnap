<p align="center">
  <img src="assets/zapsnap-256.png" alt="ZapSnap Logo" width="96" height="96" />
</p>

<h1 align="center">ZapSnap</h1>

<p align="center">
  <strong>Windows için TV kanal listesi düzenleme, akıllı sınıflandırma, filtreleme ve desteklenen cihaz formatlarından içe aktarma aracı.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white" alt="Python 3.13" />
  <img src="https://img.shields.io/badge/Security-Ed25519%20%2B%20SHA256-16A34A" alt="Ed25519 Signed" />
  <img src="https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white" alt="Windows" />
  <img src="https://img.shields.io/badge/License-MIT-indigo" alt="MIT License" />
</p>

---

## Öne Çıkan Özellikler

- **Kanal Listesi Düzenleme & Sürükle-Bırak:** Çalışma kopyaları üzerinde hızlı sıralama, filtreleme, toplu seçim ve düzenleme (`tkinterdnd2`).
- **Otomatik Kanal Sınıflandırma:** Türksat 42°E kayıtları ve öncelik kurallarıyla kanal kategorileme ve ülke incelemesi ([CLASSIFICATION.md](CLASSIFICATION.md)).
- **Çoklu Cihaz Formatı İçe Aktarma:** Dreamstar ve diğer desteklenen TV/uydu alıcı kanal listesi formatlarını okuma ([DESTEKLENEN-BICIMLER.md](DESTEKLENEN-BICIMLER.md)).
- **Cihaz Güvenliği:** Yalnızca çalışma kopyaları üzerinde çalışır; orijinal cihaz yedeklerini değiştirmez.
- **İmzalı Güncelleme Doğrulaması:** Ed25519 açık anahtar ve SHA-256 doğrulamalı güvenli sürüm kontrolü.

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

---

## Proje Yapısı

```text
ZapSnap/
├── device_import.py        # Cihaz kanal listesi içe aktarma motoru
├── dreamstar_import.py     # Dreamstar uydu alıcı format desteği
├── release_updater.py      # Ed25519/SHA-256 doğrulamalı güncelleyici
├── CLASSIFICATION.md       # Kanal sınıflandırma kuralları
├── DESTEKLENEN-BICIMLER.md # Desteklenen dosya biçimleri
├── build-windows.ps1       # Windows derleme ve test betiği
└── test_*.py               # Sınıflandırma, düzen ve içe aktarma testleri
```

---

## İndirme

Hazır Windows sürümleri [Software Releases](https://github.com/mburakharput/Software-Releases) deposunda yayımlanmaktadır.

---

## Lisans

Bu proje [MIT Lisansı](LICENSE) altında lisanslanmıştır.
