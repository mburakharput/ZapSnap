# Cihaz biçimleri — kalan doğrulama kuyruğu

Her marka birden fazla, uyumsuz dışa aktarım ailesi kullanabilir. Burada bir biçimin adı geçmesi destek anlamına gelmez. Tanıma uzantı yerine imza ve şema üzerinden yapılır.

| Öncelik | Aile | Kalan şema veya alt küme |
|---|---|---|
| 1 | Samsung | SCM 1001/1101, diğer map-* türleri ve IP; 1201 analog/DVB-S/C/T tamamlandı |
| 1 | LG | Diğer ikili TLL firmware, özellikle DVB-S blokları; LH3000/LH5000/DM/LD/LE ACT tamamlandı |
| 1 | Vestel / Regal / SEG | BIN/DBM ve diğer platform-specific kanal dışa aktarımları |
| 1 | Arçelik / Beko / Grundig | Mevcut başlıklı CSV dışındaki platform-specific ikili ve DB biçimleri |
| 2 | Hisense / Loewe | ServiceList'in diğer yayın türleri ve firmware varyantları; HIS_DVB.BIN, SVL/TSL ikili |
| 2 | Philips | ChannelMap 125/30 dışında kalan ChannelMap sürümleri ve ikili aileler |
| 2 | Panasonic | PSDB ve diğer SVL firmware, DVB-T, analog, IP, Freesat |
| 2 | Sony | SdbXml 1.1.0 dışında kalan sürümler ve MediaTek yapıları |
| 2 | Enigma2 | lamedb v5 DVB-C/T, doğrulanmamış bouquet referansları |
| 3 | Toshiba, Sharp, TCL/Thomson, Xiaomi | Mevcut tanınan şemalar dışındaki model bazlı biçimler |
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
python -m zapsnap_real_fixture_regression --root /yerel/ornekler --extended
```

## Aşama 20

Samsung SCM 1201 (7 örnek) ve LG ikili TLL ACT (5 örnek) salt okunur desteklendi. Kalan öncelik Vestel grubu ve diğer LG uydu şemaları. Ayrıntılar: [Aşama 20](../QT-Gecis-Asama20.md).
