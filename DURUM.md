# ZapSnap — Güncel Durum Özeti (27.12.2026)

Bu dosya, önceki tüm aşama/durum raporlarının yerini alan tek güncel özettir.

## Özet
- **Varsayılan arayüz ve paketleme:** `Baslat.bat` ve `packaging/build_windows.py` varsayılan olarak **PySide6 (Qt)** arayüzünü (`zapsnap_qt.py`) kullanır. Eski Tkinter arayüzü (`legacy/zapsnap_app.py`) `--ui tk` seçeneğiyle korunur.
- **Cihaz içe aktarma:** 22 marka/şema ailesi [docs/CIHAZ-DESTEK-TABLOSU.md](docs/CIHAZ-DESTEK-TABLOSU.md) ve `src/devices/zapsnap_device_matrix.py` içinde senkronize tutulur. **Tüm biçimler salt okunurdur; cihaza geri yazma tüm ailelerde kapalıdır.**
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
  - `requirements-build.txt`: varsayılan `--ui qt` derlemesi için `PySide6>=6.8,<7` eklendi.

## Doğrulama
- `tests/devices`: **135/135 OK** (19 fixture'a bağlı atlama).
- `tests/unit` uydu/RF/matris testleri: **OK** (`test_transponder_catalog`, `test_satellite_catalog`, `test_rf_audit`, `test_device_capability_report`).
- `tests/ui` Qt sözleşme, tema ve offscreen smoke testleri: **OK (0 uyarı)**.
- `tests/packaging` (`test_build_contract`, `test_brand_consistency`): **OK**.
- Python kaynak sözdizimi (`compileall`): **OK**.

## Açık Kalanlar
- **Eksik cihaz örnekleri:** Samsung `SCM 1001/1101`, Vestel/Regal/SEG özgün BIN/DBM, Arçelik/Beko, Xiaomi, Next/NextStar/Hiremco/Goldmaster/Redline, ChangHong dijital CMDB (`dtv_cmdb_2.bin`), dolu DVB-T/analog ve LG LA691 dolu DVB-S.
- **Cihaza geri yazma:** Checksum/CRC ve fiziksel cihaz üzerinde geri yükleme testi olmadan kapalıdır.
- **Küresel TV/radyo servis kataloğu:** Açık lisanslı, yeniden dağıtıma uygun kanal adı/SID akışı tanımlı değildir (KingOfSat/LyngSat/SatBeams scraping kullanılmaz).
- **Yerel masaüstü kabul testi:** Gerçek Windows masaüstünde görsel kontrol ve tam sandbox dışı test/installer derlemesi kullanıcı ortamında tamamlanmalıdır.

## Ayrıntılı Belgeler
- Desteklenen biçimler: [DESTEKLENEN-BICIMLER.md](DESTEKLENEN-BICIMLER.md)
- Cihaz destek tablosu: [docs/CIHAZ-DESTEK-TABLOSU.md](docs/CIHAZ-DESTEK-TABLOSU.md)
- Cihaz yol haritası: [docs/CIHAZ-BICIMLERI-YOL-HARITASI.md](docs/CIHAZ-BICIMLERI-YOL-HARITASI.md)
- Uydu katalog protokolü: [docs/UYDU-KATALOG-GUNCELLEME.md](docs/UYDU-KATALOG-GUNCELLEME.md)
- Panasonic SVL notları: [docs/PANASONIC-SVL.md](docs/PANASONIC-SVL.md)
