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
    Capability('Samsung', 'Tizen DVB SRV/SRV_DVB/CHNL SQLite veya ZIP', True, False, 'SCM desteklenmez'),
    Capability('LG', 'GlobalClone XML / legacybroadcast JSON-in-XML', True, False, 'İkili TLL desteklenmez'),
    Capability('TCL/Thomson', 'DtvData SQLite veya TAR', True, False, 'Üreticiye özgü başka şemalar doğrulanmadı'),
    Capability('Hisense', 'svl_* channel.db; ServiceList 2017 DVB-S ve 2021 DVB-T/T2', True, False, 'Diğer ServiceList yayın türleri ve ikili BIN doğrulanmadı'),
    Capability('Sony', 'SdbXml FormateVer 1.1.0 dizi şeması', True, False, 'Diğer XML sürümleri doğrulanmadı'),
    Capability('Sharp / belirli Hisense', 'Channel Name başlıklı kanal CSV', True, False, 'Başlıksız ve ikili biçimler doğrulanmadı'),
    Capability('VDR', 'channels.conf, en az 13 alan', True, False, 'Frekans birimleri kaynağa göre değişebilir'),
    Capability('Enigma2/Dreamstar', 'lamedb v4 ve v5 DVB-S/S2 alt kümesi, belirli TAR ve standart DVB bouquet', True, False, 'v5 kablo/karasal desteklenmez; live_prog çözümlenmez; cihaza geri yazma yok'),
    Capability('Genel liste', 'M3U/M3U8, ZapSnap JSON/CSV', True, False, 'Cihaza yüklenebilir yedek değildir'),
    Capability('Vestel/Regal/SEG', 'Cihaza özgü BIN/DBM/TLL aileleri', False, False, 'Doğrulanmış örnek ve güvenli şema okuyucusu gerekiyor'),
    Capability('Panasonic', 'SVL/TSL SQLite ve CRC doğrulamalı SVL zarfı (DVB-S/C)', True, False, 'Yalnız iki gerçek SVL şeması; PSDB, gerçek analog, IP, karasal ve geri yazma yok'),
    Capability('Philips', 'ChannelMap 125 MtkChannelList.xml ve ChannelMap 30 Android TV channels SQLite', True, False, 'Yalnızca bu iki örnek şema; Favorite.xml/list.db bağımsız kanal kaynağı değildir; geri yazma yok'),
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
