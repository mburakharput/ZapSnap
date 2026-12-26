"""Explicit capability declarations: support is by verified schema, not brand/extension."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Capability:
    family: str
    schema: str
    read_supported: bool
    write_supported: bool
    note: str


CAPABILITIES = (
    Capability('Samsung', 'Tizen DVB SQLite/ZIP ve SCM 1201 (64/320/168 bayt)', True, False, 'SCM 1001/1101, diğer harita türleri ve IP doğrulanmadı'),
    Capability('LG', 'GlobalClone XML/JSON; ikili ACT ve LM340/611, LM620, LN5406 DVB-S TLL; LA691 ACT; LK450/LT380H/LW4500/LX9500/PN6500/PT353 ACT', True, False, 'Diğer ikili firmware, LA691 dolu DVB-S ve polarizasyon doğrulanmadı'),
    Capability('TCL/Thomson', 'DtvData SQLite veya TAR', True, False, 'Üreticiye özgü başka şemalar doğrulanmadı'),
    Capability('Hisense', 'svl_* channel.db; ServiceList 2017 DVB-S ve 2021 DVB-T/T2', True, False, 'Diğer ServiceList yayın türleri ve ikili BIN doğrulanmadı'),
    Capability('Sony', 'SdbXml FormateVer 1.1.0, KDL FormatVer 1.2.0 ve Bravia MediaTek DVB-C XML', True, False, 'Bravia RF/favori verisi okunmaz; KDL polarizasyon ham kod; başka varyantlar doğrulanmadı'),
    Capability('Sharp / belirli Hisense', 'Channel Name başlıklı kanal CSV', True, False, 'Başlıksız ve ikili biçimler doğrulanmadı'),
    Capability('VDR', 'channels.conf, en az 13 alan', True, False, 'Frekans birimleri kaynağa göre değişebilir'),
    Capability('DVBViewer', 'Channel0..N INI (DVB-T doğrulandı)', True, False, 'Yalnız iki gerçek DVB-T örneği; DVB-S/C ve geri yazma doğrulanmadı'),
    Capability('Enigma2/Dreamstar', 'lamedb v4 ve v5 DVB-S/S2 alt kümesi, belirli TAR ve standart DVB bouquet', True, False, 'v5 kablo/karasal desteklenmez; live_prog çözümlenmez; cihaza geri yazma yok'),
    Capability('Genel liste', 'M3U/M3U8, ZapSnap JSON/CSV', True, False, 'Cihaza yüklenebilir yedek değildir'),
    Capability('SatcoDX / Vestel, Regal, SEG (şema)', 'SATCODX103/105 sabit genişlikli SDX', True, False, 'Silva-Schneider/Telefunken gerçek örnekleri; Vestel marka/model örneği henüz yok'),
    Capability('Vestel/Regal/SEG', 'Cihaza özgü BIN/DBM ve diğer SDX şemaları', False, False, 'Marka/model bazında gerçek örnek gerekiyor'),
    Capability('SDX JSON / Izybox', 'CDX MSTDatabaseV1.00 nesne akışı', True, False, 'Etkin favori listeleri ve diğer sürümler doğrulanmadı'),
    Capability('Grundig', 'My_Channellist CONFIG XML DVB-S/C ve analog C; CMDB analog C', True, False, 'Dolu DVB-T/analog T, dijital CMDB ve diğer model şemaları doğrulanmadı'),
    Capability('ChangHong', 'CMDB analog kablo (13092 bayt)', True, False, 'Dijital CMDB ve analog frekans eşlemesi doğrulanmadı'),
    Capability('Panasonic', 'SVL/TSL SQLite ve CRC doğrulamalı SVL zarfı (DVB-S/C)', True, False, 'Yalnız iki gerçek SVL şeması; PSDB, gerçek analog, IP, karasal ve geri yazma yok'),
    Capability('Android uydu alıcıları', 'CHMAX v1 .chl JSON nesne akışı', True, False, 'Diğer sürümler ve marka/model varyantları doğrulanmadı'),
    Capability('Toshiba', 'SL863G chmgt ZIP ve CLONE settingsDB SQLite DVB-S/analog', True, False, 'Dolu DVB-C/T ve settingsDB uydu bağlantısı/favori/şifreleme doğrulanmadı'),
    Capability('Philips', 'ChannelMap 125 MtkChannelList.xml, 30 Android TV SQLite, 30 binary ve bütün yedek DVB-S/C (favoriler dahil), 1.1 binary DVB-S/C, eski Setup/Broadcast XML DVB-S/C/T ve Repair XML (<ChannelMap>/<ECSM> DVB-S/C/analog)', True, False, 'Tekil 30 ikili dosyada favori yok; 1.1/30 karasal/analog, eski XML ayrı favori/polarizasyon, Repair XML favori/TV-radyo türü ve diğer varyantlar doğrulanmadı; geri yazma yok'),
    Capability('Arçelik / Beko', 'Özel XML/BIN/DB', False, False, 'Doğrudan marka örneği doğrulanmadı; Grundig ile aynı şema varsayılamaz'),
    Capability('Xiaomi', 'Model/firmware örnekleri', False, False, 'Henüz marka bazında doğrulanmış örnek yok'),
    Capability('Next/NextStar, Hiremco, Goldmaster, Redline', 'BIN/UDF/DBM/SDX ve model/çipset yapıları', False, False, 'Henüz marka bazında doğrulanmış örnek yok'),
)


def matrix_text():
    lines = ['ZapSnap — Cihaz Uyumluluk Matrisi',
             'Destek kararı marka adına veya uzantıya göre verilmez.',
             'Cihaza geri yazma: TÜM BİÇİMLERDE KAPALI', '']
    for item in CAPABILITIES:
        state = 'ŞEMA İÇİN OKUMA VAR' if item.read_supported else 'DOĞRULANMADI'
        lines.append(f'{item.family} — {state}\n  Şema: {item.schema}\n  Sınır: {item.note}')
    lines.extend(('', 'Gerçek dosya için Dosya İşlemleri > Dosya Uyumluluğunu İncele… komutunu kullanın.',
                  'Salt okunur inceleme, cihaza geri yükleme garantisi sağlamaz.'))
    return '\n'.join(lines)
