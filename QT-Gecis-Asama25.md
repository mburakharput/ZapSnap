# Aşama 25 — Sony KDL, Bravia ve Toshiba settingsDB

- Sony KDL FormatVer 1.2.0: gerçek örnekte normal CRC-32 (polinom 0x04C11DB7, başlangıç ve son XOR tüm bitler 1) doğrulandı. Yalnız Programme tablosuna bağlı numaralı hizmetler alınır; Service tablosundaki programlanmamış kayıtlar alınmaz. Dizi boyutları, program/hizmet ve multiplex bağlantıları sınanır. H_L/V_R polarizasyon kodları kaynaktaki biçimleriyle tutulur; LNB/uydu yörüngesi tahmin edilmez.
- Sony Bravia MediaTek: Sony Java serileştirme başlığının yalnız ilk baytları okunarak Philips MediaTek XML'den ayrılır. Serileştirilmiş bloklar çalıştırılmaz/deserileştirilmez; yalnız açık DVB-C hizmet XML'si, servis türü ve cihaz numarası alınır. Radio 2 ve gelişmiş ses 10 radyo olarak gösterilir, asıl DVB kodu korunur. Ayrı yayın numarası tekrarları özgün haliyle tutulur. RF, SID, şifreleme ve favori alanları bilinmiyor.
- Toshiba CLONE settingsDB: EASI/DVB/Analog/ChanData/TADTuner tabloları ve kayıt referansları, SQLite quick_check ile salt okunur bellek kopyasında doğrulanır. DVB-S TSID alanının üst 16 biti hizmet türü, alt 16 biti TSID olarak ayrılır. SID alanının gerçek değeri korunur; uydu adı/yörünge, favoriler ve şifreleme tahmin edilmez. Dolu DVB-C/T doğrulanmadı.

| Gerçek örnek | İçe alınan | Radyo |
|---|---:|---:|
| KDL 1.2.0 DVB-C/S | 1399 | 178 |
| Bravia MediaTek (375 kayıt) | 375 | 138 |
| Bravia MediaTek (397 kayıt) | 397 | 150 |
| Toshiba settingsDB (480 DVB-S + 16 analog) | 496 | 174 |
| Toplam | 2667 | 640 |

Gerçek örnekler [ChanSort sabit 8f9bb206](https://github.com/PredatH0r/ChanSort/tree/8f9bb2069b3a08f9f3ee09c3d09421fe22b8e987/source) kaynaklarından Git blob SHA ve SHA-256 ile doğrulandı; örnekler depoya eklenmez.

```text
python -m zapsnap_real_fixture_regression --root /yerel/ornekler --sony-toshiba
```

Cihaza geri yazma kapalı. SCM 1001/1101, Vestel grubu ve diğer özel firmware biçimleri doğrulama kuyruğundadır.
