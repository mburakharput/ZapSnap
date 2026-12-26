# Aşama 22 — LG ikili uydu TLL ve analog CMDB

LG LM340/611, LM620, LN5406 uydu listeleri ile LA691 ACT ve Grundig/ChangHong analog kablo CMDB okuyucuları eklendi. LG DVB-S bölümünün beş CRC-32 alanı, tahsis bitmap'i, kanal zinciri ve etkin servislerin transponder/uydu referansları doğrulanır. Uydu adı, orbital konum, frekans, sembol oranı (sıfırsa bilinmiyor), hizmet kimlikleri ve favoriler korunur. Polarizasyon tahmin edilmez. LA691 örneğinin uydu bölümü boş olduğu için dolu LA691 uydu listesi henüz doğrulanmadı. Firmware bloğunun checksum'u bu doğrulamanın kapsamında değildir.

Analog CMDB'de sıra, bitmap, kayıt geometrisi ve son işaret doğrulanır. Grundig frekansı okunur; ChangHong frekansı veya favoriler tahmin edilmez. Dijital CMDB kapsam dışıdır.

| Gerçek örnek | Etkin kanal | DVB-S |
|---|---:|---:|
| LG LM340 | 1240 | 719 |
| LG LM611 | 1368 | 1355 |
| LG LM620 | 3530 | 3469 |
| LG LN5406 | 1521 | 1449 |
| LG LA691 | 267 | 0 |
| Grundig CMDB | 20 | 0 |
| ChangHong CMDB | 15 | 0 |
| Toplam | 7961 | 6992 |

Kaynak: [ChanSort, sabit 8f9bb206 sürümü](https://github.com/PredatH0r/ChanSort/tree/8f9bb2069b3a08f9f3ee09c3d09421fe22b8e987/source). Örnekler ve üçüncü taraf kodu depoya eklenmez. SHA-256, kaynak liste dağılımı, kanal/radyo/favori sayıları ve kaynak bytes değişmezliği regresyon manifestinde sınanır.

```text
python -m zapsnap_real_fixture_regression --root /yerel/ornekler --lg-sat-cmdb
```

Tüm yeni biçimler salt okunur; cihaz yedeğine geri yazma kapalıdır. Uydu katalog güncellemesi bu aşamada değiştirilmedi.
