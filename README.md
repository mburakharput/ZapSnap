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
### PySide6 önizleme — son kaynakla uyumlu

Qt önizlemesi güncel `ZapSnap-Son.zip` kaynak yapısına entegre edildi. Gelişmiş arama, kategori ve favori görünümü filtreleri, onaylı toplu düzenleme ve sıralama ile yerel Türksat frekans sütunları eklendi. Varsayılan Windows sürümü hâlâ Tk arayüzünü kullanıyor; ayrıntılar için [Qt geçiş notları](docs/QT-GECIS-ASAMA-1.md).

### Qt geçişi — kanal analizi önizlemesi

Deneysel `py zapsnap_qt.py` başlatıcısında **Kanal Analizi**, olası mükerrerleri salt okunur inceleme, `Ctrl+I` / `Ctrl+F`, pencere konumu kaydı ve eşzamanlı tema seçimleri eklendi. Windows GUI doğrulaması ve tam Tk özellik eşdeğerliği tamamlanmadığından varsayılan başlatıcı değiştirilmedi. Ayrıntılar: [Qt geçiş notları](docs/QT-GECIS-ASAMA-1.md).


## Deneysel PySide6 arayüzü ve uydu kataloğu

`Başlat.bat` yeni Qt arayüzünü açar (gereksinimler: `requirements-qt.txt`).
Katalog JSON biçimi, periyodik güncelleme ayarları, veri güvenliği ve açık eksikler için
[Uydu kataloğu güncelleme rehberine](docs/UYDU-KATALOG-GUNCELLEME.md)
ve [Qt geçiş durumuna](docs/QT-TAMAMLAMA-DURUMU.md) bakınız.
Kullanıcının kanal dosyası güncellemede otomatik değiştirilmez. Dünya RF transponderleri
OpenPLi üzerinden ayrı görüntülenir; küresel TV/radyo hizmet adları için yetkili üretim kaynağı henüz bağlı değildir.

### Aşama 17 — Güvenli oturum kurtarma

Qt önizlemesi, düzenlenmiş kanal listesini ve boyut sınırına sığan geri/ileri
alma adımlarını ayrı bir yerel kurtarma kaydında korur. Eski Tk kaydı değiştirilmez.
Dışa aktarımda etkin özgün dosyanın üzerine yazma engellenir.
[Değişiklikler ve test kapsamı](QT-Gecis-Asama17.md).

### Aşama 18 — Panasonic SVL ve dosya uyumluluğu

İki gerçek Panasonic DVB-S/C SVL örneği doğrulandı. Qt Cihaz Formatları
sayfasında dosya içeriğinin salt okunur ön incelemesi bulunur; kanal adı önizlemesi
isteğe bağlıdır. [Biçim desteği ve sınırlar](docs/PANASONIC-SVL.md).

### Aşama 19 — Dünya uydu transponderleri ve Hisense ServiceList

OpenPLi Enigma2 XML kataloğu ayrı bir salt okunur görünümde yüklenebilir;
TV/radyo kanal adları için yetkili dünya verisi henüz bağlı değildir. Hisense/Loewe
ServiceList 2017 DVB-S ve 2021 DVB-T/T2 okuyucuları iki gerçek örnekle doğrulandı.
[Aşama 19](QT-Gecis-Asama19.md) · [Kalan cihaz biçimleri](docs/CIHAZ-BICIMLERI-YOL-HARITASI.md).

### Aşama 20 — Samsung SCM ve LG ikili TLL

7 gerçek SCM 1201 ve 5 gerçek LG ikili ACT örneği salt okunur doğrulandı.
[Desteklenen alt kümeler ve sınırlar](QT-Gecis-Asama20.md).

### Aşama 21 — SatcoDX, CDX JSON ve Grundig CONFIG

5 dolu ve 1 boş gerçek SDX/CONFIG örneği; 2.539 etkin kanal kaydı.
[Destek kapsamı](QT-Gecis-Asama21.md).

### Aşama 22 — LG DVB-S TLL ve analog CMDB

5 LG TLL ile 2 Grundig/ChangHong CMDB örneği salt okunur doğrulandı. [Ayrıntılar](QT-Gecis-Asama22.md).

### Aşama 23 — Dünya uydu kataloğu

Kaynak ve tarih bilgisi, uydu/bant, sistem, polarizasyon ve metin filtreleri,
filtrelenmiş CSV, isteğe bağlı 24 saatlik kontrol ve eski/eksik çevrimiçi katalog koruması.
[Doğrulama ve sınırlar](QT-Gecis-Asama23.md).

### Aşama 24 — CHMAX, Philips ve Toshiba

CHMAX v1, Philips Setup/Broadcast XML ve Toshiba chmgt ZIP okuyucuları: 6 gerçek örnek regresyonu. [Ayrıntılar](QT-Gecis-Asama24.md).

### Aşama 25 — Sony KDL, Bravia ve Toshiba settingsDB

KDL CRC, MediaTek Sony/Philips ayrımı ve Toshiba salt okunur settingsDB; 4 yeni gerçek örnek. [Ayrıntılar](QT-Gecis-Asama25.md).

### Aşama 26 — Philips ChannelMap 30 ikili

CableDb.bin (DVB-C) ve SatelliteDb.bin (DVB-S): 1.246 gerçek kayıt, 3 örnek regresyonu (biri boş karasal). [Ayrıntılar](QT-Gecis-Asama26.md).

### Aşama 27 — Philips ChannelMap 1.1

Repair/ChannelList ikili yedeklerinde DVB-S/C, CRC kontrolleri, uydu favori zinciri; 6.480 gerçek dijital servis. [Ayrıntılar](QT-Gecis-Asama27.md).

### Aşama 28 — Philips ChannelMap 30 bütün yedek

1.246 aktif servis ve 26 favori, ikili/Android/kablo haritası tutarlılık kontrolü. [Ayrıntılar](QT-Gecis-Asama28.md).

### Aşama 29 — LG eski ACT TLL

Altı eski LG modelinde 2.262 gerçek kanal; bağımsız CSV kimlik, sıra, favori ve durum referansları. [Ayrıntılar](QT-Gecis-Asama29.md).

### Aşama 30 — Dünya uydu frekans denetimi

[Mevcut ve kalan cihaz destekleri](docs/CIHAZ-DESTEK-TABLOSU.md). Fiziksel yörünge, band, FEC/modülasyon, MIS/PLS/T2-MI ve açık kanal listesi için salt okunur RF karşılaştırması. [Ayrıntılar](QT-Gecis-Asama30.md).
