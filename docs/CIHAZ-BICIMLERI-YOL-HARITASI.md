# Cihaz biçimleri — kalan doğrulama kuyruğu

Her marka birden fazla, uyumsuz dışa aktarım ailesi kullanabilir. Burada bir biçimin adı geçmesi destek anlamına gelmez. Tanıma uzantı yerine imza ve şema üzerinden yapılır.

| Öncelik | Aile | Kalan şema veya alt küme |
|---|---|---|
| 1 | Samsung | SCM 1001/1101, diğer map-* türleri ve IP; 1201 analog/DVB-S/C/T tamamlandı |
| 1 | LG | Diğer ikili TLL firmware; LM340/611, LM620, LN5406 DVB-S; LA691 ACT eklendi (LA691 dolu DVB-S bekliyor) |
| 1 | Vestel / Regal / SEG | Özgün BIN/DBM, diğer SDX biçimleri ve doğrudan Vestel örneği; SATCODX103/105 şeması eklendi |
| 1 | Arçelik / Beko / Grundig | İkili ve DB biçimleri, diğer XML; Grundig CONFIG DVB-S/C ve analog C ile Grundig/ChangHong analog CMDB eklendi |
| 2 | Hisense / Loewe | ServiceList'in diğer yayın türleri ve firmware varyantları; HIS_DVB.BIN, SVL/TSL ikili |
| 2 | Philips | ChannelMap 125/30, eski Setup/Broadcast XML ve 30 ve 1.1 binary DVB-C/S dışında kalan sürümler ve ikili aileler |
| 2 | Panasonic | PSDB ve diğer SVL firmware, DVB-T, analog, IP, Freesat |
| 2 | Sony | KDL 1.2.0 ve Bravia MediaTek DVB-C XML eklendi; diğer sürümler, MediaTek RF/favori ve DVB-S/T |
| 2 | Enigma2 | lamedb v5 DVB-C/T, doğrulanmamış bouquet referansları |
| 3 | Toshiba, Sharp, TCL/Thomson, Xiaomi | Toshiba chmgt ve settingsDB DVB-S/analog eklendi; diğer model biçimleri ve settingsDB bağlı uydu/favori bilgileri bekliyor |
| 3 | Next/NextStar, Hiremco, Goldmaster, Redline ve diğer alıcılar | BIN/UDF/DBM/SDX ve model/çipset bazlı dışa aktarımlar |

## Kabul koşulları (her şema için)

1. Kaynağı belirli, kullanımı uygun gerçek dışa aktarım örnekleri; mümkünse farklı modeller/firmware.
2. İmza, tablo/sütun veya kayıt yapısı, birimler, kanal numarası, favoriler ve yayın türü doğrulaması.
3. Salt okunur ayrıştırıcı; bozuk, kısmi, belirsiz veya yanlış şema güvenli biçimde reddedilir.
4. Sabit SHA-256, bağımsız beklenen kanal/favori sayıları, kaynak baytlarının değişmediği regresyon.
5. Qt cihaz gezgininde açık kapsam; desteklenen biçimler belgesinde sınırlar.
6. Cihaza geri yazma ayrı çalışma: cihazda geri yükleme ve checksum doğrulaması olmadan açılmaz.

## Aşama 19 tamamlanan

Hisense / Loewe ServiceList 2017 (DVB-S: 2.946 kanal, 455 radyo) ve 2021 (DVB-T/T2 alt kümesi: 33 kanal, 9 radyo, 33 favori) salt okunur okuyucusu. İki gerçek, sabitlenmiş test örneği: `data/extended-device-regression.json`; test verileri bu depoya eklenmez.

```text
python -m scripts.regression.zapsnap_real_fixture_regression --root /yerel/ornekler --extended
```

## Aşama 20

Samsung SCM 1201 (7 örnek) ve LG ikili TLL ACT (5 örnek) salt okunur desteklendi. Kalan öncelik Vestel grubu ve diğer LG uydu şemaları. Ayrıntılar: [Aşama 20](../QT-Gecis-Asama20.md).

## Aşama 21

SATCODX103/105, CDX JSON V100 ve Grundig CONFIG XML DVB-S/C + analog C okuyucuları tamamlandı. [Aşama 21](../QT-Gecis-Asama21.md). Marka bazında eksik örnekler ve özel ikili biçimler devam ediyor.

## Aşama 22

CRC doğrulamalı LG ACT/DVB-S TLL ve Grundig/ChangHong analog CMDB (7 gerçek dosya). [Aşama 22](../QT-Gecis-Asama22.md). Dijital CMDB ve diğer firmware örnekleri bekleniyor.

## Aşama 24

CHMAX v1, Philips eski Setup/Broadcast XML (DVB-S/C/T) ve Toshiba SL863G chmgt ZIP (DVB-S/analog) eklendi. [Aşama 24](../QT-Gecis-Asama24.md).

## Aşama 25

Sony KDL FormatVer 1.2.0 (CRC), Bravia MediaTek DVB-C açık XML ve Toshiba CLONE settingsDB SQLite DVB-S/analog eklendi. [Aşama 25](../QT-Gecis-Asama25.md).

## Aşama 26

Philips ChannelMap 30 ikili DVB-C/S okuyucusu; analog, karasal dolu örneği, favori ve çoklu dosya tutarlılığı bekliyor. [Ayrıntılar](../QT-Gecis-Asama26.md).

## Aşama 27

Philips ChannelMap 1.1 ikili yedekleri, CRC16/CRC32, kablo preset ve uydu favori zinciri eklendi. Analog/karasal, 2.x ve diğer sürümler açık. [Ayrıntılar](../QT-Gecis-Asama27.md).

## Aşama 28

Philips ChannelMap 30 bütün yedek DVB-S/C ve favori eşlemesi, CRC ve dosyalar arası tutarlılık raporu. 2.x/11/25/45 için doğrulanmış dolu örnek bekleniyor. [Ayrıntılar](../QT-Gecis-Asama28.md).

## Aşama 29

LG LK450, LT380H, LW4500, LX9500, PN6500 ve PT353 analog/kablo ACT TLL okuyucuları eklendi; bağımsız CSV referanslarıyla doğrulama. [Ayrıntılar](../QT-Gecis-Asama29.md).
