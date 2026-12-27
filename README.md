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
  <a href="README.md"><img src="docs/readme-assets/tr.svg" width="24" height="16" alt="" />&nbsp; Türkçe</a> · <a href="README.en.md"><img src="docs/readme-assets/gb.svg" width="24" height="16" alt="" />&nbsp; English</a>
</p>

---

## Öne Çıkan Özellikler

- **Kanal Listesi Düzenleme & Sürükle-Bırak:** Çalışma kopyalarında hızlı sıralama, filtreleme, toplu seçim ve düzenleme (Qt / PySide6).
- **Otomatik Kanal Sınıflandırma:** Türksat 42°E kayıtları ve öncelik kurallarıyla kanal kategorileme ve ülke incelemesi ([Kanal sınıflandırma](docs/PROJE-REHBERI.md#kanal-siniflandirma)).
- **Çoklu Cihaz Formatı İçe Aktarma:** Dreamstar ve diğer desteklenen TV/uydu alıcı kanal listesi formatlarını okuma ([Desteklenen cihaz biçimleri](docs/PROJE-REHBERI.md#cihaz-bicimleri)).
- **Cihaz Güvenliği:** Yalnızca çalışma kopyalarında çalışır; orijinal cihaz yedeklerini değiştirmez.
- **İmzalı Güncelleme Doğrulaması:** Ed25519 açık anahtar ve SHA-256 doğrulamasıyla güvenli sürüm kontrolü; imza veya bütünlük hatasında güncelleme reddedilir.

---

## Kurulum & Çalıştırma

```powershell
git clone https://github.com/mburakharput/ZapSnap.git
cd ZapSnap
python -m pip install -r requirements.txt
python zapsnap_qt.py
```

Tüm çalışma ve Windows derleme bağımlılıkları tek `requirements.txt` dosyasından yüklenir.

### Windows Uygulama Derlemesi

```powershell
.\build-windows.ps1 -Version 0.5.10
```

`build-windows.ps1` testleri çalıştırır, ardından PyInstaller ile derlemeyi yapar ve sürüm metainfosunu günceller. `-Version` değeri `X.Y.Z` veya `X.Y.Z.W` biçiminde olmalıdır.

[Windows paketleme ve yayın güvenliği](docs/PROJE-REHBERI.md#yayin-ve-paketleme).

### Testler

```powershell
python -m unittest discover -s tests -v
```

Testler `tests/` altındaki paketlerde (`unit`, `devices`, `ui`, `security`, `packaging`) toplanmıştır. Gerçek cihaz örnekleri `format-research/upstream/source` altında bulunmadığında cihaz testleri atlanır; bu, normal bir çalıştırmada hata oluşmaz.

---

## Proje Yapısı

```text
ZapSnap/
|-- zapsnap_qt.py
|-- src/
|   |-- channels/
|   |-- devices/
|   |-- favorites/
|   |-- recovery/
|   |-- satellites/
|   |-- storage/
|   |-- ui/
|   |-- updates/
|-- legacy/
|-- scripts/regression/
|-- tests/
|-- data/
|-- packaging/
|-- assets/
|-- docs/
|-- Baslat.bat
|-- build-windows.ps1
|-- windows-build.json
|-- requirements.txt
```

---

## İndirme

Hazır Windows sürümleri [Software Releases](https://github.com/mburakharput/Software-Releases) deposunda yayımlanmaktadır.

---

## Lisans

Bu proje [MIT Lisansı](LICENSE) altında lisanslanmıştır.
### PySide6 önizleme — son kaynakla uyumlu

Qt önizlemesi güncel `ZapSnap-Son.zip` kaynak yapısına entegre edildi. Gelişmiş arama, kategori ve favori görünümü filtreleri, onaylı toplu düzenleme ve sıralama ile yerel Türksat frekans sütunları eklendi. Varsayılan Windows sürümü Qt arayüzünü kullanır; eski Tk uygulamasına `python -m legacy.zapsnap_app` ile erişilebilir; ayrıntılar için [Qt geçiş notları](docs/PROJE-REHBERI.md#guncel-durum).

### Qt geçişi — kanal analizi önizlemesi

Deneysel `py zapsnap_qt.py` başlatıcısında **Kanal Analizi**, olası mükerrerleri salt okunur inceleme, `Ctrl+I` / `Ctrl+F`, pencere konumu kaydı ve eşzamanlı tema seçimleri eklendi. Varsayılan Qt başlatıcı korunur; tam Tk özellik eşdeğerliği ve Windows görsel doğrulaması durum notlarında izlenir. Ayrıntılar: [Qt geçiş notları](docs/PROJE-REHBERI.md#guncel-durum).


## Deneysel PySide6 arayüzü ve uydu kataloğu

`Baslat.bat` yeni Qt arayüzünü açar (gereksinimler: `requirements.txt`).
Katalog JSON biçimi, periyodik güncelleme ayarları, veri güvenliği ve açık eksikler için
[Uydu kataloğu güncelleme rehberine](docs/UYDU-KATALOG-GUNCELLEME.md)
ve [Qt geçiş durumuna](docs/PROJE-REHBERI.md#guncel-durum) bakınız.
Kullanıcının kanal dosyası güncellemede otomatik değiştirilmez. Dünya RF transponderleri
OpenPLi üzerinden ayrı görüntülenir; küresel TV/radyo hizmet adları için yetkili üretim kaynağı henüz bağlı değildir.

### Aşama 17 — Güvenli oturum kurtarma

Qt önizlemesi, düzenlenmiş kanal listesini ve boyut sınırına sığan geri/ileri
alma adımlarını ayrı bir yerel kurtarma kaydında korur. Eski Tk kaydı değiştirilmez.
Dışa aktarımda etkin özgün dosyanın üzerine yazma engellenir.
[Değişiklikler ve test kapsamı](docs/PROJE-REHBERI.md#guncel-durum).

### Aşama 18 — Panasonic SVL ve dosya uyumluluğu

İki gerçek Panasonic DVB-S/C SVL örneği doğrulandı. Qt Cihaz Formatları
sayfasında dosya içeriğinin salt okunur ön incelemesi bulunur; kanal adı önizlemesi
isteğe bağlıdır. [Biçim desteği ve sınırlar](docs/PANASONIC-SVL.md).

### Aşama 19 — Dünya uydu transponderleri ve Hisense ServiceList

OpenPLi Enigma2 XML kataloğu ayrı bir salt okunur görünümde yüklenebilir;
TV/radyo kanal adları için yetkili dünya verisi henüz bağlı değildir. Hisense/Loewe
ServiceList 2017 DVB-S ve 2021 DVB-T/T2 okuyucuları iki gerçek örnekle doğrulandı.
[Aşama 19](docs/PROJE-REHBERI.md#guncel-durum) · [Kalan cihaz biçimleri](docs/CIHAZ-BICIMLERI-YOL-HARITASI.md).

### Aşama 20 — Samsung SCM ve LG ikili TLL

7 gerçek SCM 1201 ve 5 gerçek LG ikili ACT örneği salt okunur doğrulandı.
[Desteklenen alt kümeler ve sınırlar](docs/PROJE-REHBERI.md#guncel-durum).

### Aşama 21 — SatcoDX, CDX JSON ve Grundig CONFIG

5 dolu ve 1 boş gerçek SDX/CONFIG örneği; 2.539 etkin kanal kaydı.
[Destek kapsamı](docs/PROJE-REHBERI.md#guncel-durum).

### Aşama 22 — LG DVB-S TLL ve analog CMDB

5 LG TLL ile 2 Grundig/ChangHong CMDB örneği salt okunur doğrulandı. [Ayrıntılar](docs/PROJE-REHBERI.md#guncel-durum).

### Aşama 23 — Dünya uydu kataloğu

Kaynak ve tarih bilgisi, uydu/bant, sistem, polarizasyon ve metin filtreleri,
filtrelenmiş CSV, isteğe bağlı 24 saatlik kontrol ve eski/eksik çevrimiçi katalog koruması.
[Doğrulama ve sınırlar](docs/PROJE-REHBERI.md#guncel-durum).

### Aşama 24 — CHMAX, Philips ve Toshiba

CHMAX v1, Philips Setup/Broadcast XML ve Toshiba chmgt ZIP okuyucuları: 6 gerçek örnek regresyonu. [Ayrıntılar](docs/PROJE-REHBERI.md#guncel-durum).

### Aşama 25 — Sony KDL, Bravia ve Toshiba settingsDB

KDL CRC, MediaTek Sony/Philips ayrımı ve Toshiba salt okunur settingsDB; 4 yeni gerçek örnek. [Ayrıntılar](docs/PROJE-REHBERI.md#guncel-durum).

### Aşama 26 — Philips ChannelMap 30 ikili

CableDb.bin (DVB-C) ve SatelliteDb.bin (DVB-S): 1.246 gerçek kayıt, 3 örnek regresyonu (biri boş karasal). [Ayrıntılar](docs/PROJE-REHBERI.md#guncel-durum).

### Aşama 27 — Philips ChannelMap 1.1

Repair/ChannelList ikili yedeklerinde DVB-S/C, CRC kontrolleri, uydu favori zinciri; 6.480 gerçek dijital servis. [Ayrıntılar](docs/PROJE-REHBERI.md#guncel-durum).

### Aşama 28 — Philips ChannelMap 30 bütün yedek

1.246 aktif servis ve 26 favori, ikili/Android/kablo haritası tutarlılık kontrolü. [Ayrıntılar](docs/PROJE-REHBERI.md#guncel-durum).

### Aşama 29 — LG eski ACT TLL

Altı eski LG modelinde 2.262 gerçek kanal; bağımsız CSV kimlik, sıra, favori ve durum referansları. [Ayrıntılar](docs/PROJE-REHBERI.md#guncel-durum).

### Aşama 30 — Dünya uydu frekans denetimi

[Mevcut ve kalan cihaz destekleri](docs/CIHAZ-DESTEK-TABLOSU.md). Fiziksel yörünge, band, FEC/modülasyon, MIS/PLS/T2-MI ve açık kanal listesi için salt okunur RF karşılaştırması. [Ayrıntılar](docs/PROJE-REHBERI.md#guncel-durum).
