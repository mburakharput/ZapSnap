# Cihaz destek durumu — Aşama 30 (27.12.2026)

Tüm açılan biçimler salt okunurdur. Bir modelin tüm firmware sürümlerine destek anlamına gelmez. Cihaza geri yazma tüm ailelerde kapalı.

| Aile | Doğrulanan okuma | Kalan / doğrulanmamış |
|---|---|---|
| Samsung | Tizen DVB SQLite/ZIP ve SCM 1201 (64/320/168 bayt) | SCM 1001/1101, diğer harita türleri ve IP doğrulanmadı |
| LG | GlobalClone XML/JSON; ikili ACT ve LM340/611, LM620, LN5406 DVB-S TLL; LA691 ACT; LK450/LT380H/LW4500/LX9500/PN6500/PT353 ACT | Diğer ikili firmware, LA691 dolu DVB-S ve polarizasyon doğrulanmadı |
| TCL/Thomson | DtvData SQLite veya TAR | Üreticiye özgü başka şemalar doğrulanmadı |
| Hisense | svl_* channel.db; ServiceList 2017 DVB-S ve 2021 DVB-T/T2 | Diğer ServiceList yayın türleri ve ikili BIN doğrulanmadı |
| Sony | SdbXml FormateVer 1.1.0, KDL FormatVer 1.2.0 ve Bravia MediaTek DVB-C XML | Bravia RF/favori verisi okunmaz; KDL polarizasyon ham kod; başka varyantlar doğrulanmadı |
| Sharp / belirli Hisense | Channel Name başlıklı kanal CSV | Başlıksız ve ikili biçimler doğrulanmadı |
| VDR | channels.conf, en az 13 alan | Frekans birimleri kaynağa göre değişebilir |
| DVBViewer | Channel0..N INI (DVB-T doğrulandı) | Yalnız iki gerçek DVB-T örneği; DVB-S/C ve geri yazma doğrulanmadı |
| Enigma2/Dreamstar | lamedb v4 ve v5 DVB-S/S2 alt kümesi, belirli TAR ve standart DVB bouquet | v5 kablo/karasal desteklenmez; live_prog çözümlenmez; cihaza geri yazma yok |
| Genel liste | M3U/M3U8, ZapSnap JSON/CSV | Cihaza yüklenebilir yedek değildir |
| SatcoDX / Vestel, Regal, SEG (şema) | SATCODX103/105 sabit genişlikli SDX | Silva-Schneider/Telefunken gerçek örnekleri; Vestel marka/model örneği henüz yok |
| Vestel/Regal/SEG | Henüz yok | Marka/model bazında gerçek örnek gerekiyor; Cihaza özgü BIN/DBM ve diğer SDX şemaları |
| SDX JSON / Izybox | CDX MSTDatabaseV1.00 nesne akışı | Etkin favori listeleri ve diğer sürümler doğrulanmadı |
| Grundig | My_Channellist CONFIG XML DVB-S/C ve analog C; CMDB analog C | Dolu DVB-T/analog T, dijital CMDB ve diğer model şemaları doğrulanmadı |
| ChangHong | CMDB analog kablo (13092 bayt) | Dijital CMDB ve analog frekans eşlemesi doğrulanmadı |
| Panasonic | SVL/TSL SQLite ve CRC doğrulamalı SVL zarfı (DVB-S/C) | Yalnız iki gerçek SVL şeması; PSDB, gerçek analog, IP, karasal ve geri yazma yok |
| Android uydu alıcıları | CHMAX v1 .chl JSON nesne akışı | Diğer sürümler ve marka/model varyantları doğrulanmadı |
| Toshiba | SL863G chmgt ZIP ve CLONE settingsDB SQLite DVB-S/analog | Dolu DVB-C/T ve settingsDB uydu bağlantısı/favori/şifreleme doğrulanmadı |
| Philips | ChannelMap 125 MtkChannelList.xml, 30 Android TV SQLite, 30 binary ve bütün yedek DVB-S/C (favoriler dahil), 1.1 binary DVB-S/C, eski Setup/Broadcast XML DVB-S/C/T ve Repair XML (<ChannelMap>/<ECSM> DVB-S/C/analog) | Tekil 30 ikili dosyada favori yok; 1.1/30 karasal/analog, eski XML ayrı favori/polarizasyon, Repair XML favori/TV-radyo türü ve diğer varyantlar doğrulanmadı; geri yazma yok |
| Arçelik / Beko | Doğrudan marka örneği doğrulanmadı | Grundig ile aynı şema varsayılamaz; özel XML/BIN/DB |
| Xiaomi | Henüz marka bazında yok | Model/firmware örnekleri |
| Next/NextStar, Hiremco, Goldmaster, Redline | Henüz marka bazında yok | BIN/UDF/DBM/SDX ve model/çipset yapıları |

Aşama 29: 70/70 gerçek örnek regresyonu; cihaz üreticisi/modeli bilinmeyen dosyalar yalnızca şema doğrulanırsa açılır.
