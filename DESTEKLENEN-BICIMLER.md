# ZapSnap v0.5.10 — desteklenen cihaz biçimleri (Aşama 30)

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

## Korunan bilgiler

Şema desteklediği ölçüde kanal adı, cihaz kanal numarası, servis kimlikleri, frekans, sembol oranı, şifreleme bayrağı ve favori üyeliği alınır. Cihaz kanal numarası attrs.device_program_number içinde ayrı tutulur. Listede görülen No uygulamanın satır sırasıdır. Farklı yayın kaynakları ayrı source_list bilgisiyle korunur.

Bilinmeyen favori/şifreleme alanları varsayımla doldurulmaz. Ham kayıtlar attrs.source_raw içinde, ikili alanlar hex olarak saklanır. Sony ve Hisense favori üyeliği alınır; cihazdaki favori listesi sıralamasının tamamı UI'ye yansıtılmaz. LG JSON ve Sharp dosyalarında favoriler belirsiz kalabilir. Bazı DVB isim kodlamalarında Latin-1 yedek çözümü kullanılır; özgün baytlar korunur, Türkçe karakterlerin her dosyada doğru göründüğü iddia edilmez.

Desteklenen SQLite dosyaları bellekte açılır ve query_only kullanılır. Bağımsız dışa aktarımların WAL başlık bayrakları yalnızca bellek kopyasında normalize edilir. WAL yan dosyası bulunan girdiler reddedilir. Tamamlanmış cihaz dışa aktarımı kullanın. Cihaz checksum/CRC doğrulaması bu ilk sürümde yapılmaz; bu yüzden okuma başarısı cihaza geri yükleme uyumluluğu anlamına gelmez.

## Kullanım

Dosyayı pencereye bırakın veya Aç düğmesine basın. Uzantıdan bağımsız tanınır. Desteklenen Biçimler düğmesi kısa özeti gösterir. Özgün elle sıralanmış referans listeniz üzerinde otomatik gruplama veya kaydetme yapılmamıştır.

## Henüz desteklenmeyen önemli aileler

Samsung SCM 1001/1101 ve diğer haritalar; LG diğer ikili TLL firmware şemaları; Hisense diğer ServiceList şemaları/HIS*.BIN; Panasonic/Toshiba’nın doğrulanmamış veritabanı ve ikili aileleri; Philips’in desteklenen ChannelMap şemaları dışındaki biçimleri; Vestel/Regal/SEG ve Arçelik/Beko/Grundig'in bu tabloda olmayan özel model biçimleri; Xiaomi'nin model başına dışa aktarım yapıları; Next/NextStar, Hiremco, Goldmaster, Redline ve diğer alıcıların çeşitli BIN/UDF/DBM/SDX yazılım aileleri. Bu uzantılara bakarak marka veya uyumluluk kararı verilemez.

## Salt okunur uyumluluk incelemesi (Aşama 5)

Uygulamada `Dosya İşlemleri > Dosya Uyumluluğunu İncele…` seçeneği bir dosyayı mevcut okuyucuyla doğrulamayı dener; yalnızca başarılı ayrıştırma destek göstergesidir. `Cihaz Uyumluluk Matrisi` yalnızca şeması bilinen biçimleri listeler. Bu raporlar kanal isimlerini ve yayın adreslerini dışa aktarmaz. Kaynak dosyası değiştirilmez; **cihaza geri yazma bütün ailelerde kapalıdır**. Doğrulanmamış SCM ve ikili TLL varyantları, Vestel/Regal/SEG, diğer Philips sürümleri, doğrulanmamış Panasonic varyantları ve diğer bilinmeyen formatları değiştirmeye veya açılıyormuş gibi göstermeye çalışmayın.

### Enigma2 bouquet dizini (geliştirme kapsamı)

Salt okunur Dreamstar TAR yedeklerinde `enigma_db/bouquets.tv` ve `enigma_db/bouquets.radio` dizinleri bulunuyorsa tanınan standart `userbouquet.*` referansları kontrol edilir. Eksik hedef veya tanınmayan referans içe aktarma işlemini durdurur. Dizinin bulunmaması favorilerin eksik olabileceği uyarısını üretir; bu, cihaza geri yükleme veya tüm Enigma2 biçimlerinin desteklendiği anlamına **gelmez**.

### Panasonic SVL (Aşama 18)

İki sabitlenmiş gerçek örnekle doğrulanan DVB-S/C alt kümesi salt okunur açılır; ayrıntı ve sınırlar için [Panasonic SVL rehberi](docs/PANASONIC-SVL.md).

### Aşama 30 — Dünya uydu RF denetimi ve destek matrisi

- Güncel marka/şema kapsamı ve açık maddeler: [docs/CIHAZ-DESTEK-TABLOSU.md](docs/CIHAZ-DESTEK-TABLOSU.md) (`src/devices/zapsnap_device_matrix.py` ile senkronize).
- Açık kanal listesi, OpenPLi `satellites.xml` kataloğuna karşı salt okunur RF karşılaştırması ve CSV raporu üretilebilir; ayrıntılar: [QT-Gecis-Asama30.md](QT-Gecis-Asama30.md).
