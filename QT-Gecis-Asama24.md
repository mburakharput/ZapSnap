# Aşama 24 — CHMAX, Philips ve Toshiba

- CHMAX v1: ardışık JSON nesneleri; sayaç, indeks, uydu/transponder ve favori referansları doğrulanır. TV ve radyo numaraları ayrı tutulur; boş adlar işaretlenir ve olmayan PID tahmin edilmez. Gerçek örnekte favori listeleri boş, dolu referanslar sentetik olarak sınanır.
- Philips eski ChannelMap Setup/Broadcast XML: DVB-S, DVB-C, DVB-T. UTF-16LE hex adlar, servis kimliği, cihaz numarası ve frekans alınır. Uydu polarizasyon kodu ham tutulur; ayrı Favorite.xml eşleştirilmez. Boş DVBSall.xml kanal kaynağı olarak reddedilir. Diğer ChannelMap varyantlarına genellenmez.
- Toshiba SL863G chmgt: üç SQLite bileşeni birlikte, bellek içinde query_only; dosyalar açılıp diske çıkarılmaz. Uydu/frekans referansları ve şifreleme anahtarı, TV/radyo ve analog bayrakları doğrulanır. Dolu kablo/karasal tablo doğrulanmadı. settingsDB ayrı şemadır.

| Gerçek dosya | Kanal | Radyo |
|---|---:|---:|
| CHMAX musa.chl | 80 | 20 |
| Toshiba SL863G ZIP | 511 | 172 |
| Philips DVB-C XML | 459 | 101 |
| Philips DVB-T XML | 46 | 0 |
| Philips DVB-S XML | 502 | 152 |
| Philips boş DVBSall XML | 0 (reddedilir) | 0 |
| Toplam | 1598 | 445 |

Kaynaklar: [ChanSort 8f9bb206 test örnekleri](https://github.com/PredatH0r/ChanSort/tree/8f9bb2069b3a08f9f3ee09c3d09421fe22b8e987/source). SHA-256 manifesti ve kaynak değişmezliği regresyonu; üçüncü taraf örnekleri veya kodu depoya dahil edilmez.

```text
python -m zapsnap_real_fixture_regression --root /yerel/ornekler --legacy-device
```

Geri yazma kapalı; Samsung 1001/1101 ve diğer özel ikili aileler doğrulama kuyruğunda.
