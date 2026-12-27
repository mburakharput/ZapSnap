# ZapSnap — Proje rehberi

- [Güncel durum ve açık kalanlar](#guncel-durum)
- [Desteklenen cihaz biçimleri](#cihaz-bicimleri)
- [Kanal sınıflandırma kuralları](#kanal-siniflandirma)
- [Windows paketleme ve yayın güvenliği](#yayin-ve-paketleme)

<a name="guncel-durum"></a>

## ZapSnap — Güncel Durum Özeti (27.12.2026)

Bu bölüm, önceki aşama ve durum raporlarının 27.12.2026 tarihli özetidir; bağımlılık düzeni ve belge bağlantıları güncellenmiştir.

### Özet
- **Varsayılan arayüz ve paketleme:** `Baslat.bat` ve `packaging/build_windows.py` varsayılan olarak **PySide6 (Qt)** arayüzünü (`zapsnap_qt.py`) kullanır. Eski Tkinter arayüzü (`legacy/zapsnap_app.py`) `--ui tk` seçeneğiyle korunur.
- **Cihaz içe aktarma:** 22 marka/şema ailesi [Cihaz destek tablosu](CIHAZ-DESTEK-TABLOSU.md) ve `src/devices/zapsnap_device_matrix.py` içinde senkronize tutulur. **Tüm biçimler salt okunurdur; cihaza geri yazma tüm ailelerde kapalıdır.**
- **Son eklenen okuyucular ve düzeltmeler:**
  - `src/devices/dvbviewer_ini.py`: DVBViewer `Channel0..N` INI okuyucusu (iki gerçek DVB-T örneğinde doğrulandı: 100 + 94 kanal).
  - `src/devices/philips_repair_xml.py`: Philips Repair XML (`<ChannelMap>` / `<ECSM><ChannelMap>`) okuyucusu (iki gerçek örnekte doğrulandı: 1.023 DVB-S + 483 DVB-C/analog).
  - `src/devices/device_import.py`: `sharp_csv()` içinde eksik sütunlu satırlarda oluşan `NoneType` çökmesi düzeltildi.
  - `src/devices/grundig_config.py`: `name` alanında `None` değerine karşı güvenli boşluk temizleme eklendi.
  - `src/channels/reference_ordering.py`: ChanSort uyumlu metin/JSON/CSV/M3U referans listelerinden benzersiz `ONID:TSID:SID` veya kanal adı eşleştirme ile geri alınabilir sıralama motoru (belirsiz eşleşmeler atlanır).
  - `src/devices/dreamstar_import.py`: deneysel `export_lamedb_v4()` / `write_lamedb_v4()` (yalnız yeni dosya yoluna `'x'` modu ile yazar; round-trip testli, Qt `Cihaz Formatları` sayfasında `Deneysel lamedb v4 aktar` butonuyla açık uyarı ve `ensure_distinct_export_target` korumasına bağlı; `CAPABILITIES` matrisindeki `write_supported=False` korunur).
  - `src/ui/qt_app.py` / `zapsnap_qt.py`: Windows CI `packaging/smoke_windows.py` uyumluluğu için `--smoke-test <çıktı.json>` desteği eklendi.
  - `src/devices/zapsnap_schema_probe.py`: `SatcoDX 103/105`, `Philips ChannelMap 30 ikili manifest`, `LG GlobalClone XML`, `Sony SdbXml` ve `Philips ChannelMap XML` başlık imzaları eklendi (`verified_reader=False`).
- **Dünya uydu transponder kataloğu:**
  - İki doğrulanmış açık kaynak `satellites.xml` akışı desteklenir (`src/satellites/transponders.py`):
    - `openpli`: `OpenPLi/tuxbox-xml` — 209 uydu/bant, 3.293 transponder
    - `oe-alliance`: `oe-alliance/oe-alliance-tuxbox-common` — 209 uydu/bant, 3.325 transponder
  - Qt **Dünya Uydu Transponderleri** diyalogunda kaynak seçici, **yerel `.ini` transponder dosyası içe aktarma** (`parse_transponders_ini`, ağ bağlantısı yok), uydu/bant/sistem/polarizasyon filtreleri, RF denetimi ve CSV dışa aktarımı bulunur.
  - Bu kaynaklar yalnızca RF/transponder verisidir; TV/radyo kanal adları ve şifreleme bilgileri içermez.
- **Qt arayüzü ve tema:**
  - `src/ui/qt_design.py`: koyu ve açık temada menü çubuğu, açılır menü (`QMenu`), `QComboBox`, `QTabWidget`, `QCheckBox`, `QRadioButton`, `QProgressBar`, `QToolTip`, `QTableView`, scrollbar ve buton rolleri eksiksiz tanımlıdır.
  - `QListWidget:not(#mainNavigation)` (Qt QSS tarafından desteklenmeyen `:not()`) kaldırılarak stil dosyasının tamamının (`QTableView`, `QPushButton[role="primary"]`, `QComboBox`, `QTabBar`, `QScrollBar` vb.) eksiksiz uygulanması sağlandı ve offscreen ekran görüntüleriyle doğrulandı.
  - Koyu temada `QTableView` alternating row renginin beyaz görünmesi hatası `QPalette` (`AlternateBase` vb.) ve `::item:alternate` ile düzeltildi.
  - `src/ui/qt_app.py`: PySide6 6.9+ `invalidateFilter()` deprecation uyarıları `_refresh_filter()` (`beginFilterChange()` / `endFilterChange()`) ile giderildi.
  - `packaging/ZapSnap.spec`: tüm güncel `src.devices.*`, `src.satellites.*`, `src.channels.*` ve regresyon modülleri `hiddenimports` listesine eklendi.
  - `requirements.txt`: Qt, eski Tk arayüzü, imzalı güncelleme ve Windows derleme bağımlılıkları tek dosyada birleştirildi.

### Doğrulama
- `tests/devices`: **135/135 OK** (19 fixture'a bağlı atlama).
- `tests/unit` uydu/RF/matris testleri: **OK** (`test_transponder_catalog`, `test_satellite_catalog`, `test_rf_audit`, `test_device_capability_report`).
- `tests/ui` Qt sözleşme, tema ve offscreen smoke testleri: **OK (0 uyarı)**.
- `tests/packaging` (`test_build_contract`, `test_brand_consistency`): **OK**.
- Python kaynak sözdizimi (`compileall`): **OK**.

### Açık Kalanlar
- **Eksik cihaz örnekleri:** Samsung `SCM 1001/1101`, Vestel/Regal/SEG özgün BIN/DBM, Arçelik/Beko, Xiaomi, Next/NextStar/Hiremco/Goldmaster/Redline, ChangHong dijital CMDB (`dtv_cmdb_2.bin`), dolu DVB-T/analog ve LG LA691 dolu DVB-S.
- **Cihaza geri yazma:** Checksum/CRC ve fiziksel cihaz üzerinde geri yükleme testi olmadan kapalıdır.
- **Küresel TV/radyo servis kataloğu:** Açık lisanslı, yeniden dağıtıma uygun kanal adı/SID akışı tanımlı değildir (KingOfSat/LyngSat/SatBeams scraping kullanılmaz).
- **Yerel masaüstü kabul testi:** Gerçek Windows masaüstünde görsel kontrol ve tam sandbox dışı test/installer derlemesi kullanıcı ortamında tamamlanmalıdır.

### Ayrıntılı Belgeler
- Desteklenen biçimler: [Desteklenen cihaz biçimleri](#cihaz-bicimleri)
- Cihaz destek tablosu: [Cihaz destek tablosu](CIHAZ-DESTEK-TABLOSU.md)
- Cihaz yol haritası: [docs/CIHAZ-BICIMLERI-YOL-HARITASI.md](CIHAZ-BICIMLERI-YOL-HARITASI.md)
- Uydu katalog protokolü: [docs/UYDU-KATALOG-GUNCELLEME.md](UYDU-KATALOG-GUNCELLEME.md)
- Panasonic SVL notları: [docs/PANASONIC-SVL.md](PANASONIC-SVL.md)

---

<a name="cihaz-bicimleri"></a>

## ZapSnap v0.5.10 — desteklenen cihaz biçimleri (Aşama 30)

Bu sürüm yalnızca içe aktarır. Marka/modelin tamamı için uyumluluk taahhüdü yoktur; dosyanın iç yapısı belirleyicidir. Cihazın özgün dosyasına yazılmaz. JSON/CSV çıktıları cihaza yüklenebilir yedek değildir.

| Aile | Açılabilen yapı | Test örneği | Sınır |
|---|---|---:|---|
| Samsung | Tizen SQLite/ZIP; SCM 1201 (analog, DVB-C/T/S) | 2 ZIP + 7 SCM | SCM 1001/1101 ve diğer map/IP türleri kapsam dışı |
| LG | GlobalClone XML/JSON; ikili ACT TLL; LM340/611, LM620, LN5406 DVB-S TLL; LA691 ACT; LK450/LT380H/LW4500/LX9500/PN6500/PT353 ACT | 4 XML/JSON + 16 ikili TLL | Diğer firmware, LA691 dolu DVB-S ve polarizasyon doğrulanmadı; JSON favori eşlemesi henüz yok |
| TCL / Thomson | PrograminfoTbl/MuxInfoTbl/AtrributeTbl içeren DtvData.db; bu dosyayı içeren TAR | 1 TAR | Firmware başına şema değişebilir; cihaz CRC geri yazımı yok |
| Hisense / Loewe | svl_1..6 channel.db; ServiceList 2017 DVB-S ve 2021 DVB-T/T2 SQLite | 3 DB | Diğer ServiceList şemaları, HIS_DVB.BIN ve ikili SVL/TSL doğrulanmadı |
| Sony | FormateVer 1.1.0, CRC doğrulamalı KDL FormatVer 1.2.0 ve Bravia MediaTek DVB-C XML | 6 XML | MediaTek iç RF/favori verisi ve diğer sürümler kapsam dışı; KDL polarizasyon ham kod |
| Sharp / bazı Hisense, Grundig vb. | Channel Name ve Channel Number/LCN başlıklı DVB-S CSV | 3 CSV | LCN adlı alan bazı 3 sütunlu dosyalarda fiziksel indekstir; sıralama numarası varsayılmaz |
| SatcoDX (Vestel/Regal/SEG dahil uygun şemalar) | SATCODX103/105 sabit genişlikli SDX | 2 SDX | Silva-Schneider ve Telefunken gerçek örneği; Vestel marka/model testi henüz yok |
| SDX JSON / Izybox | CDX MSTDatabaseV1.00 nesne akışı | 1 SDX | Etkin favoriler ve diğer CDX sürümleri doğrulanmadı |
| Grundig | CONFIG XML (DVB-S/C ve analog C); CMDB analog C | 2 dolu + 1 boş XML; 1 CMDB | Dolu DVB-T, analog T ve dijital CMDB doğrulanmadı |
| ChangHong | CMDB analog kablo | 1 CMDB | Dijital CMDB ve analog frekans doğrulanmadı |
| Panasonic | CRC-32 doğrulamalı SVL zarfı; SVL/TSL SQLite DVB-S/C | 2 SVL DB (465 + 1.187 dijital kanal) | PSDB zarfı, DVB-T, IP, Freesat ve gerçek analog kayıtlar kapsam dışı; geri yazma yok |
| Philips | ChannelMap 125 MtkChannelList XML, 30 Android TV SQLite, 30 binary (CableDb.bin/SatelliteDb.bin) ve bütün yedek (chanLst.bin/ZIP, favoriler), 1.1 binary (chanLst.bin/ZIP DVB-S/C), eski Setup/Broadcast XML DVB-S/C/T | 9 dolu + 2 boş örnek + 1 bütün yedek | Tekil 30 ikili dosyada favori yok; 1.1/30 analog/karasal ve eski XML ayrı favori/polarizasyon doğrulanmadı; geri yazma yok |
| Toshiba | SL863G chmgt üç veritabanlı ZIP ve CLONE settingsDB SQLite DVB-S/analog | 1 ZIP + 1 SQLite | Dolu DVB-C/T, settingsDB uydu bağlantısı, favori ve şifreleme doğrulanmadı |
| Android uydu alıcıları | CHMAX v1 .chl | 1 CHL | Diğer sürüm/marka varyantları doğrulanmadı |
| Linux VDR | channels.conf, en az 13 alanlı satırlar | 1 CONF | Frekans birimleri kaynağa göre değişebilir; ham frekans korunur |
| Dreamstar Master 4K | enigma_db/lamedb v4 (ve v5 DVB-S/S2 alt kümesi) içeren TAR, bağımsız lamedb v4/v5 | Kullanıcının yedeği | v5 kablo/karasal, live_prog ve dolu favori grupları henüz desteklenmiyor |
| Genel listeler | M3U/M3U8, uygulamanın kanal JSON/CSV yapısı | Mevcut kontroller | Her JSON/CSV dosyası kanal listesi sayılmaz |

### Korunan bilgiler

Şema desteklediği ölçüde kanal adı, cihaz kanal numarası, servis kimlikleri, frekans, sembol oranı, şifreleme bayrağı ve favori üyeliği alınır. Cihaz kanal numarası attrs.device_program_number içinde ayrı tutulur. Listede görülen No uygulamanın satır sırasıdır. Farklı yayın kaynakları ayrı source_list bilgisiyle korunur.

Bilinmeyen favori/şifreleme alanları varsayımla doldurulmaz. Ham kayıtlar attrs.source_raw içinde, ikili alanlar hex olarak saklanır. Sony ve Hisense favori üyeliği alınır; cihazdaki favori listesi sıralamasının tamamı UI'ye yansıtılmaz. LG JSON ve Sharp dosyalarında favoriler belirsiz kalabilir. Bazı DVB isim kodlamalarında Latin-1 yedek çözümü kullanılır; özgün baytlar korunur, Türkçe karakterlerin her dosyada doğru göründüğü iddia edilmez.

Desteklenen SQLite dosyaları bellekte açılır ve query_only kullanılır. Bağımsız dışa aktarımların WAL başlık bayrakları yalnızca bellek kopyasında normalize edilir. WAL yan dosyası bulunan girdiler reddedilir. Tamamlanmış cihaz dışa aktarımı kullanın. Cihaz checksum/CRC doğrulaması bu ilk sürümde yapılmaz; bu yüzden okuma başarısı cihaza geri yükleme uyumluluğu anlamına gelmez.

### Kullanım

Dosyayı pencereye bırakın veya Aç düğmesine basın. Uzantıdan bağımsız tanınır. Desteklenen Biçimler düğmesi kısa özeti gösterir. Özgün elle sıralanmış referans listeniz üzerinde otomatik gruplama veya kaydetme yapılmamıştır.

### Henüz desteklenmeyen önemli aileler

Samsung SCM 1001/1101 ve diğer haritalar; LG diğer ikili TLL firmware şemaları; Hisense diğer ServiceList şemaları/HIS*.BIN; Panasonic/Toshiba’nın doğrulanmamış veritabanı ve ikili aileleri; Philips’in desteklenen ChannelMap şemaları dışındaki biçimleri; Vestel/Regal/SEG ve Arçelik/Beko/Grundig'in bu tabloda olmayan özel model biçimleri; Xiaomi'nin model başına dışa aktarım yapıları; Next/NextStar, Hiremco, Goldmaster, Redline ve diğer alıcıların çeşitli BIN/UDF/DBM/SDX yazılım aileleri. Bu uzantılara bakarak marka veya uyumluluk kararı verilemez.

### Salt okunur uyumluluk incelemesi (Aşama 5)

Uygulamada `Dosya İşlemleri > Dosya Uyumluluğunu İncele…` seçeneği bir dosyayı mevcut okuyucuyla doğrulamayı dener; yalnızca başarılı ayrıştırma destek göstergesidir. `Cihaz Uyumluluk Matrisi` yalnızca şeması bilinen biçimleri listeler. Bu raporlar kanal isimlerini ve yayın adreslerini dışa aktarmaz. Kaynak dosyası değiştirilmez; **cihaza geri yazma bütün ailelerde kapalıdır**. Doğrulanmamış SCM ve ikili TLL varyantları, Vestel/Regal/SEG, diğer Philips sürümleri, doğrulanmamış Panasonic varyantları ve diğer bilinmeyen formatları değiştirmeye veya açılıyormuş gibi göstermeye çalışmayın.

#### Enigma2 bouquet dizini (geliştirme kapsamı)

Salt okunur Dreamstar TAR yedeklerinde `enigma_db/bouquets.tv` ve `enigma_db/bouquets.radio` dizinleri bulunuyorsa tanınan standart `userbouquet.*` referansları kontrol edilir. Eksik hedef veya tanınmayan referans içe aktarma işlemini durdurur. Dizinin bulunmaması favorilerin eksik olabileceği uyarısını üretir; bu, cihaza geri yükleme veya tüm Enigma2 biçimlerinin desteklendiği anlamına **gelmez**.

#### Panasonic SVL (Aşama 18)

İki sabitlenmiş gerçek örnekle doğrulanan DVB-S/C alt kümesi salt okunur açılır; ayrıntı ve sınırlar için [Panasonic SVL rehberi](PANASONIC-SVL.md).

#### Aşama 30 — Dünya uydu RF denetimi ve destek matrisi

- Güncel marka/şema kapsamı ve açık maddeler: [Cihaz destek tablosu](CIHAZ-DESTEK-TABLOSU.md) (`src/devices/zapsnap_device_matrix.py` ile senkronize).
- Açık kanal listesi, OpenPLi `satellites.xml` kataloğuna karşı salt okunur RF karşılaştırması ve CSV raporu üretilebilir; ayrıntılar: [Güncel durum](#guncel-durum).

---

<a name="kanal-siniflandirma"></a>

## Ülke ve güvenli kategori eşleştirmeleri

Ülke/bölge yayıncı kimliğini, kategori içerik türünü gösterir. Örneğin TRT WORLD Türkiye kaynaklı bir haber kanalıdır; RUSSIA 1 yabancı bir genel kanaldır. Türkçe ad, şehir sözcüğü, uydu, sağlayıcı veya dil alanı tek başına ülke kanıtı sayılmaz.

### Öncelik ve sınırlar

- Ülke: açık kullanıcı tercihi > dosyadaki anlamlı ülke > tam ad sözlüğü. Belirlenmedi kullanıcı tercihi korunur. Dosyadaki unknown, Bilinmiyor, N/A ve boş değerler sözlük aramasına izin verir.
- TR/TUR/Turkey, DE/DEU/Germany, GB/GBR/UK/United Kingdom, US/USA/United States ve RU/RUS/Russia gösterimde mevcut Türkçe ülke adlarına çevrilir. Tanınmayan dosya değerleri aynen gösterilir.
- TRT ve kaynaklardan gözden geçirilen yayıncı adları ile mevcut şehir sözlüğündeki tam yerel kanal kimlikleri Türkiye olarak eşleşir. Konya TV gibi yalnız şehir ipucu olan yeni adlara ülke atanmaz.
- Ad normalizasyonu yalnız sondaki SD/HD/FHD/UHD/4K/8K/Full HD etiketlerini kaldırır. BBC HD NEWS, BBC NEWS ile aynı ad değildir. SEMERKAND HD TV mevcut bilinen kanalın ayrı, açık takma adıdır.
- Takma adlar sınırlı bir listeden gelir; önek, benzerlik puanı veya alt dizgi eşleştirmesi yapılmaz. TV 5 ve TV5 MONDE EUROPE ayrı kimliklerdir.
- İçerik ipuçları çakışırsa yayın ailesi kuralı devreye girmez. MINIKA EXTRA gibi belirsiz aile uzantıları otomatik çocuk kanalı sayılmaz.
- Sözlük eşleşmesi elle doğrulanmış sayılmaz. Kullanıcı kategori tercihleri ve doğrulamaları önceliğini korur.
- Ülke filtrelerine mevcut sözlükte zaten bulunan Kanada ve Irak eklenmiştir.
- Sınıflandırma salt okunur; kanal nesnesini, kaynak listeyi veya cihaz yedeğini kaydetmez. Testler bellek içi kanallar ve geçici örnek dosyalar kullanır.

### Kaynaklar

26 Ekim 2026 tarihinde gözden geçirildi. Sözlük, yayınların hâlen alınabildiği veya frekanslarının güncel olduğu iddiasında bulunmaz.

- [TRT televizyon yayıncı listesi](https://www.trt.net.tr/kurumsal/televizyon)
- [TRT radyo yayıncı listesi](https://www.trt.net.tr/corporate/radio)
- [TRT radyo kanalları](https://radyo.trt.net.tr/kanallar)
- [Turkuvaz yayıncı listesi](https://www.turkuvazmedyagrubu.com.tr/sayfa/genel-bakis)
- [Demirören görsel ve işitsel medya listesi](https://www.demiroren.com.tr/faaliyet-alanlari/medya/gorsel-ve-isitsel-medya/)
- [Kanal D kuruluş ve adres bilgisi](https://www.kanald.com.tr/kunye)
- [TV5 kuruluş ve adres bilgisi](https://www.tv5.com.tr/kunye)
- [TV5MONDE Europe yayın kimliği](https://europe.tv5monde.com/fr/a-propos/a-propos-de-tv5monde-99086)
- [Semerkand yayın kimliği](https://semerkand.com.tr/semerkand-tv/)

Mevcut yabancı ülke sözlükleri ve yerel şehir kayıtları korunmuştur; bu değişiklik bütün yabancı kayıtların yeniden doğrulandığı anlamına gelmez.

---

<a name="yayin-ve-paketleme"></a>

## ZapSnap — Windows paketleme ve yayın güvenliği

### Uygulama derlemesi

Kaynak kökünden veya başka bir PowerShell çalışma dizininden:

```powershell
.\build-windows.ps1 -Version 0.5.10
```

Betinin çalışma kökü, betinin bulunduğu dizinden belirlenir. `-Version` zorunludur ve üç/dört sayısal parçadan oluşur. Bağımlılık hazırlığı, sabitlenmiş açık test örnekleri, uygulama ve güncelleme güvenlik testleri başarısızsa derleme durur. `dist\` her üretimde temizlenir ve Windows için ana EXE ile gereken tüm yan dosyaları içerir. `windows-build.json` içindeki `executable` ana EXE'yi bildirir.

**Burada Inno Setup çalıştırılmaz.** Kurulum adı, görünen ad, yayıncı, hedef klasör, simge, dil, bağlantılar ve sıkıştırma, bağımsız paketleme aşamasının sorumluluğudur. Tarihsel `packaging/setup.iss` ve veri koruma / yükseltme denetimleri paketleme aşaması için korunur; kurulum tarifinin AppId ve güven sınırları bilinçli olarak değiştirilmemelidir.

### İmzalı güncelleme

Mevcut dağıtım deposu: `mburakharput/Software-Releases`.

Manifest adı şu gelenekle bulunur: `ZapSnap-<version>-manifest.json`; imzasının aynı adın `.sig` uzantılı biçimidir. Yayın etiketi `ZapSnap-v<version>` biçimindedir.

Önce manifest ve imza indirilir; içerik önceden güvenilen Ed25519 açık anahtarla doğrulanır. Ancak bundan sonra manifestteki `app`, `version`, `tag`, `name`, `size`, `sha256` alanları denetlenir. `name` güvenli bir düz EXE adı olmalı ve GitHub yayınındaki **tek** asset ile birebir eşleşmelidir. Asset boyutu ve SHA-256 imzalı kayda eşit değilse indirilmez. İndirilen dosya kurulmadan önce SHA-256 ve boyut tekrar denetlenir. Mevcut kullanıcı onayı korunur. Güncelleme için paketleme aracına bağımlılık yoktur.

Yerel imzalama modülü `packaging/release_signing.py` geçerli yapılandırma sürümüyle çeşitli güvenli EXE adlarını destekler. **Özel anahtar kaynağı ağaçtan ve GitHub dışında tutulur.** Manifest adı kurulumun seçilen adından bağımsızdır.

### Kurulum ve yükseltme

Mevcut kurulum tarifi `packaging/setup.iss` içindedir. `packaging/smoke_windows.py` yalnızca uygulamayı açılır doğrular; `packaging/upgrade_windows.py` yalnızca geçici GitHub-hosted Windows ortamında kurulum, yükseltme, geri alma sınırları ve sentetik veri koruma denetimlerini içerir. Kurulum EXE'si üretilmediği için bu son test **ayrı paketleme aşamasında** çalıştırılmalıdır. Genel derleme betiğine kurucu üretimini eklemeyin.

Yayınlama ya da GitHub'da mevcut sürümü değiştirme işlemleri kullanıcı incelemesi ve açık onay olmadan yapılmaz.

### Yeniden markalama ve kurulum geçişi

Uygulama ürün kimliği ve AppId yeni marka için değiştirilmiştir. Bu değişiklik eski kurulumların aynı uygulama olarak yerinde yükseltilmesini **garanti etmez**; mevcut kurulu sürümden geçiş için ayrı bir Windows yükseltme testi ve veri koruma incelemesi gerekir. Önceki sürümün özel imza anahtarı değiştirilmemiştir; yeni marka için manifest ve etiket adları yeni kimliğe göre yayınlanmalıdır.
