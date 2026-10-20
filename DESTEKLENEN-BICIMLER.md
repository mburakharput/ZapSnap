# Kanal-i-zasyon v0.5.0 — desteklenen cihaz biçimleri

Bu sürüm yalnızca içe aktarır. Marka/modelin tamamı için uyumluluk taahhüdü yoktur; dosyanın iç yapısı belirleyicidir. Cihazın özgün dosyasına yazılmaz. JSON/CSV çıktıları cihaza yüklenebilir yedek değildir.

| Aile | Açılabilen yapı | Test örneği | Sınır |
|---|---|---:|---|
| Samsung | Tizen ZIP içindeki veya bağımsız SRV/SRV_DVB/CHNL tablolu SQLite DVB | 2 ZIP | Eski SCM, analog/IP tabloları kapsam dışı |
| LG | GlobalClone XML TLL, legacybroadcast içinde JSON içeren TLL | 4 TLL | Eski ikili TLL kapsam dışı; JSON favori eşlemesi henüz yok |
| TCL / Thomson | PrograminfoTbl/MuxInfoTbl/AtrributeTbl içeren DtvData.db; bu dosyayı içeren TAR | 1 TAR | Firmware başına şema değişebilir; cihaz CRC geri yazımı yok |
| Hisense | svl_1..6 tablolu channel.db | 1 DB | servicelist.db, HIS_DVB.BIN ve SVL/TSL BIN farklı yapılardır |
| Sony | SdbRoot / FormateVer 1.1.0, dizi biçimli sdb.xml | 3 XML | Diğer FormatVer sürümleri ve yeni MediaTek yapısı kapsam dışı |
| Sharp / bazı Hisense, Grundig vb. | Channel Name ve Channel Number/LCN başlıklı DVB-S CSV | 3 CSV | LCN adlı alan bazı 3 sütunlu dosyalarda fiziksel indekstir; sıralama numarası varsayılmaz |
| Linux VDR | channels.conf, en az 13 alanlı satırlar | 1 CONF | Frekans birimleri kaynağa göre değişebilir; ham frekans korunur |
| Dreamstar Master 4K | enigma_db/lamedb v4 içeren TAR, bağımsız lamedb v4 | Kullanıcının yedeği | live_prog ve dolu favori grupları henüz desteklenmiyor |
| Genel listeler | M3U/M3U8, uygulamanın kanal JSON/CSV yapısı | Mevcut kontroller | Her JSON/CSV dosyası kanal listesi sayılmaz |

## Korunan bilgiler

Şema desteklediği ölçüde kanal adı, cihaz kanal numarası, servis kimlikleri, frekans, sembol oranı, şifreleme bayrağı ve favori üyeliği alınır. Cihaz kanal numarası attrs.device_program_number içinde ayrı tutulur. Listede görülen No uygulamanın satır sırasıdır. Farklı yayın kaynakları ayrı source_list bilgisiyle korunur.

Bilinmeyen favori/şifreleme alanları varsayımla doldurulmaz. Ham kayıtlar attrs.source_raw içinde, ikili alanlar hex olarak saklanır. Sony ve Hisense favori üyeliği alınır; cihazdaki favori listesi sıralamasının tamamı UI'ye yansıtılmaz. LG JSON ve Sharp dosyalarında favoriler belirsiz kalabilir. Bazı DVB isim kodlamalarında Latin-1 yedek çözümü kullanılır; özgün baytlar korunur, Türkçe karakterlerin her dosyada doğru göründüğü iddia edilmez.

Desteklenen SQLite dosyaları bellekte açılır ve query_only kullanılır. Bağımsız dışa aktarımların WAL başlık bayrakları yalnızca bellek kopyasında normalize edilir. WAL yan dosyası bulunan girdiler reddedilir. Tamamlanmış cihaz dışa aktarımı kullanın. Cihaz checksum/CRC doğrulaması bu ilk sürümde yapılmaz; bu yüzden okuma başarısı cihaza geri yükleme uyumluluğu anlamına gelmez.

## Kullanım

Dosyayı pencereye bırakın veya Aç düğmesine basın. Uzantıdan bağımsız tanınır. Desteklenen Biçimler düğmesi kısa özeti gösterir. Özgün elle sıralanmış referans listeniz üzerinde otomatik gruplama veya kaydetme yapılmamıştır.

## Henüz desteklenmeyen önemli aileler

Samsung SCM; LG ikili TLL; Hisense servicelist.db/HIS*.BIN; Panasonic/Philips/Toshiba'nın farklı veritabanı ve ikili aileleri; Vestel/Regal/SEG ve Arçelik/Beko/Grundig'in bu tabloda olmayan model biçimleri; Xiaomi'nin model başına dışa aktarım yapıları; Next/NextStar, Hiremco, Goldmaster, Redline ve diğer alıcıların çeşitli BIN/UDF/DBM/SDX yazılım aileleri. Bu uzantılara bakarak marka veya uyumluluk kararı verilemez.
