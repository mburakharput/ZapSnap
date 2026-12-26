# Aşama 21 — SatcoDX ve Grundig

- **SATCODX103** 127 bayt ve **SATCODX105** 132 bayt sabit genişlikli kayıtlar; hizmet türü, frekans, sembol hızı, polarizasyon, kanal adı, servis/taşıma kimliği okunur. 103 CP1252 ve 105 DVB/UTF-8 örnekleri doğrulandı. 103/105 boş şifreleme kodu FTA kanıtı değildir.
- SatcoDX, bazı Vestel televizyonların resmi kılavuzunda desteklenen uydu liste formatıdır ([Vestel kılavuzu](https://statik.vestel.com.tr/webfiles/20277114_k.pdf)). Gerçek test kaynakları Silva-Schneider ve Telefunken; Vestel/Regal/SEG model örneği henüz yoktur. Cihaza özel BIN/DBM ve farklı SDX biçimleri doğrulanmadı.
- **CDX JSON MSTDatabaseV1.00**: tek JSON belge değil, ardışık nesneler. Başlık boyutu, sayılar, uydu/transponder referansları ve program dizini doğrulanır. Yalnız örnekteki sıfır CRC ve boş favori alt kümesi kabul edilir. Şemaya özgü üç yinelenen T2MI anahtarı yalnız değerleri aynıysa kabul edilir; diğer çakışmalar reddedilir. Genel JSON ayrıştırıcısından ayrı yönlendirilir.
- **Grundig CONFIG XML**: DVB-S, DVB-C ve analog kablo; silinmiş kayıtlar içe alınmaz, favori konumları korunur. Uydu ağ adı orbital konum olarak varsayılmaz. Boş DVB-T dosyası kanal kaynağı olarak kabul edilmez; dolu DVB-T şeması ayrıca test gerektirir.
- Dosya açma filtresinde SDX, cihaz matrisi ve raporda gerçek şema sürümü görünür. Tüm işlemler salt okunur; cihaza geri yazma/dışa aktarım kapalı.

## Gerçek örnekler
| Şema | Etkin kanal |
|---|---:|
| Silva-Schneider SATCODX103 | 1108 |
| Telefunken SATCODX105 | 737 |
| Izybox CDX JSON | 27 |
| Grundig DVB-C + analog C | 458 |
| Grundig DVB-S | 209 |
| Grundig boş DVB-T | 0 (reddedilir) |

2.539 etkin kanal; kaynak örnekler ve bağımsız sayımlar [ChanSort 8f9bb206](https://github.com/PredatH0r/ChanSort/tree/8f9bb2069b3a08f9f3ee09c3d09421fe22b8e987/source) üzerinden doğrulandı. Örnekler depoya eklenmez. SHA-256 manifesti: `data/sdx-config-regression.json`.

```text
python -m zapsnap_real_fixture_regression --root /yerel/ornekler --sdx-config
```
