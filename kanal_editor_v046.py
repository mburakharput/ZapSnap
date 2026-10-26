"""TV Kanal Düzenleyici v0.4.6 — güvenli kanal düzenleme prototipi."""
import csv
import json
import os
import re
import shutil
import tempfile
import tarfile
from dataclasses import dataclass, asdict, field
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import threading
import queue
import time
import hashlib
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from tkinterdnd2 import DND_FILES, COPY, REFUSE_DROP, TkinterDnD

from update_config import CONFIG
APP_TITLE = 'Kanal-i-zasyon • TV Kanal Düzenleyici v'+CONFIG['version']
ATTR_RE = re.compile(r'([\w-]+)="([^"]*)"')

@dataclass
class Channel:
    name: str
    url: str = ''
    tvg_id: str = ''
    group: str = ''
    logo: str = ''
    favorite: bool = False
    attrs: dict = field(default_factory=dict)

    def identity(self):
        if self.tvg_id.strip():
            return 'id:' + self.tvg_id.strip().casefold()
        # A name-only match is intentionally conservative: don't erase HD/SD differences.
        return 'name:' + ' '.join(self.name.casefold().split())


def load_m3u(path):
    text = Path(path).read_text(encoding='utf-8-sig')
    lines = text.splitlines()
    if not lines or lines[0].strip() != '#EXTM3U':
        raise ValueError('M3U dosyası #EXTM3U ile başlamalı.')
    result, pending = [], None
    for raw in lines[1:]:
        line = raw.strip()
        if line.startswith('#EXTINF:'):
            if ',' not in line:
                pending = None
                continue
            header, name = line.split(',', 1)
            attrs = dict(ATTR_RE.findall(header))
            pending = (name.strip(), attrs)
        elif pending and line and not line.startswith('#'):
            name, attrs = pending
            result.append(Channel(name=name or attrs.get('tvg-name', ''), url=line,
                tvg_id=attrs.get('tvg-id',''), group=attrs.get('group-title',''),
                logo=attrs.get('tvg-logo',''), attrs=attrs))
            pending = None
    return result


def detect_file_format(path):
    p = Path(path)
    if not p.is_file():
        raise ValueError('Bir kanal listesi dosyası seçin; klasör açılamaz.')
    with p.open('rb') as source:
        head = source.read(8192)
    if tarfile.is_tarfile(p) or head.startswith((b'PK', b'SQLite format 3\0')):
        return 'device'
    try:
        text = head.decode('utf-8-sig', errors='replace').lstrip()
    except UnicodeError:
        text = ''
    if text.startswith('#EXTM3U'):
        return 'm3u'
    if text.startswith('eDVB services /4/'):
        return 'lamedb'
    if text.startswith(('[', '{')):
        return 'json'
    first = text.splitlines()[0] if text.splitlines() else ''
    if 'name' in next(csv.reader([first]), []):
        return 'csv'
    return 'device'


def load_file(path):
    p = Path(path)
    kind = detect_file_format(p)
    if kind == 'device':
        from device_import import load_device_file
        rows, _ = load_device_file(p)
        return [Channel(**row) for row in rows]
    if kind == 'lamedb':
        from dreamstar_import import parse_lamedb
        return [Channel(**row) for row in parse_lamedb(p.read_bytes())[0]]
    if kind == 'm3u':
        return load_m3u(p)
    if kind == 'json':
        rows = json.loads(p.read_text(encoding='utf-8-sig'))
        if not isinstance(rows, list) or any(not isinstance(row, dict) or not isinstance(row.get('name'), str) for row in rows):
            raise ValueError('JSON, name alanı içeren kanal kayıtları dizisi olmalı.')
        return [Channel(**{k: v for k, v in row.items() if k in Channel.__dataclass_fields__}) for row in rows]
    if kind == 'csv':
        with p.open(encoding='utf-8-sig', newline='') as f:
            return [Channel(name=r.get('name',''), url=r.get('url',''), tvg_id=r.get('tvg_id',''),
                group=r.get('group',''), logo=r.get('logo',''),
                favorite=str(r.get('favorite','')).lower() in ('true','1','yes'),
                attrs=json.loads(r.get('attrs') or '{}')) for r in csv.DictReader(f)]


def encode_m3u(channels):
    lines = ['#EXTM3U']
    for c in channels:
        if not c.url:
            raise ValueError(f'{c.name}: M3U dışa aktarması için yayın adresi gerekli.')
        attrs = dict(c.attrs)
        attrs.update({'tvg-id': c.tvg_id, 'group-title': c.group, 'tvg-logo': c.logo})
        attrs = {k: str(v) for k,v in attrs.items() if v is not None and '\n' not in str(v) and '"' not in str(v)}
        extra = ' '.join(f'{k}="{v}"' for k,v in attrs.items())
        lines.extend([f'#EXTINF:-1 {extra},{c.name}', c.url])
    return ('\n'.join(lines) + '\n').encode('utf-8')


def save_file(path, channels):
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix in ('.m3u', '.m3u8'):
        content = encode_m3u(channels)
    elif suffix == '.json':
        content = json.dumps([asdict(c) for c in channels], indent=2, ensure_ascii=False).encode('utf-8')
    elif suffix == '.csv':
        import io
        buf = io.StringIO(newline='')
        writer = csv.DictWriter(buf, fieldnames=['name','url','tvg_id','group','logo','favorite','attrs'])
        writer.writeheader()
        for c in channels:
            writer.writerow({key: (json.dumps(c.attrs, ensure_ascii=False) if key == 'attrs' else getattr(c, key)) for key in writer.fieldnames})
        content = buf.getvalue().encode('utf-8-sig')
    else:
        raise ValueError('Desteklenen dışa aktarma biçimleri: M3U, M3U8, CSV, JSON.')
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=p.parent, suffix='.tmp', delete=False) as f:
            tmp = Path(f.name)
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        if p.exists():
            stamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            backup = p.with_name(p.name + '.' + stamp + '.bak')
            shutil.copy2(p, backup)
        os.replace(tmp, p)
    finally:
        if tmp and tmp.exists():
            tmp.unlink()


def compare(old, fresh):
    from collections import Counter
    a = Counter(c.identity() for c in old)
    b = Counter(c.identity() for c in fresh)
    old_map = {c.identity(): c for c in old if a[c.identity()] == 1}
    new_map = {c.identity(): c for c in fresh if b[c.identity()] == 1}
    shared = old_map.keys() & new_map.keys()
    ambiguous = {key for key in a.keys() | b.keys() if a[key] > 1 or b[key] > 1}
    # Preserve order, preferences and manual names; refresh stream address and logo only on safe matches.
    merged = []
    changed = []
    missing = []
    for c in old:
        key = c.identity()
        if key in shared:
            newer = new_map[key]
            result = Channel(name=c.name, url=newer.url, tvg_id=c.tvg_id or newer.tvg_id,
                group=c.group, logo=newer.logo or c.logo, favorite=c.favorite,
                attrs=dict(c.attrs))
            if c.url != newer.url or c.logo != newer.logo:
                changed.append(c.name)
            merged.append(result)
        else:
            merged.append(c)
            if key not in ambiguous:
                missing.append(c.name)
    added = [c for c in fresh if c.identity() not in a and c.identity() not in ambiguous]
    merged.extend(added)
    return merged, added, missing, changed, sorted(ambiguous)


# Yerel şablon; tarama dosyası üzerinde hiçbir otomatik yazma yapmaz.
CONFIG_PATH = Path.home() / '.tv_kanal_duzenleyici' / 'kategori_sablonu.json'
DEFAULT_CATEGORIES = ['Ulusal Kanallar', 'Haber Kanalları', 'Spor Kanalları',
    'Sinema ve Dizi', 'Belgesel', 'Çocuk Kanalları', 'Müzik Kanalları',
    'Yerel Kanallar', 'Yabancı Kanallar', 'Dini Kanallar', 'Alışveriş Kanalları',
    'Eğitim ve Kültür', 'Tanıtım ve Test', 'Yaşam Kanalları', 'Eğlence Kanalları', 'Genel Kanallar', 'Radyo', 'İncelenecek', 'Diğer']

# Tam ad veya kontrollü sözcük sınırları kullanılır. 'ATV' gibi kısa adlar
# 'KADIRGA TV' içinde aranmaz; kanal yayınına dair bilinmeyen nitelikler uydurulmaz.
EXACT_CHANNELS = {
    'Ulusal Kanallar': ['TRT 1', 'ATV', 'ATV AVRUPA', 'KANAL D', 'SHOW TV',
        'NOW TV', 'FOX TV', 'STAR TV', 'TV8', 'TV8.5', 'KANAL 7', 'BEYAZ TV',
        '360 TV', 'TEVE2', 'TV 100', 'TV100', 'TRT 2', 'TRT AVAZ'],
    'Haber Kanalları': ['TRT HABER', 'CNN TÜRK', 'NTV', 'HABERTÜRK',
        'A HABER', 'HALK TV', 'TELE1', 'HABER GLOBAL', 'TGRT HABER',
        'ÜLKE TV', '24 TV', '24 HABER', 'EKOTÜRK', 'BLOOMBERG HT', 'KRT TV',
        'SÖZCÜ TV', 'SZC TV', 'TVNET', 'FLASH HABER', 'ULUSAL KANAL'],
    'Spor Kanalları': ['TRT SPOR', 'TRT SPOR YILDIZ', 'A SPOR', 'S SPORT',
        'S SPORT 2', 'EUROSPORT', 'EUROSPORT 2', 'BEIN SPORTS', 'BEIN SPORTS 1',
        'BEIN SPORTS 2', 'BEIN SPORTS 3', 'TİVİBU SPOR', 'TIVIBU SPOR',
        'SPORTS TV', 'FB TV', 'GS TV', 'BJK TV', 'NBA TV'],
    'Çocuk Kanalları': ['TRT ÇOCUK', 'TRT DİYANET ÇOCUK', 'MİNİKA ÇOCUK',
        'MİNİKA GO', 'CARTOON NETWORK', 'DISNEY CHANNEL', 'NICK JR',
        'NICKELODEON', 'BABY TV', 'DA VINCI KIDS'],
    'Belgesel': ['TRT BELGESEL', 'DISCOVERY CHANNEL', 'NATIONAL GEOGRAPHIC',
        'NAT GEO WILD', 'HISTORY CHANNEL', 'ANIMAL PLANET', 'VIASAT HISTORY',
        'VIASAT NATURE', 'DMAX'],
    'Müzik Kanalları': ['TRT MÜZİK', 'KRAL POP TV', 'KRAL TV', 'POWER TÜRK TV',
        'POWERTÜRK TV', 'NUMBER1 TV', 'NUMBER ONE TV', 'DREAM TÜRK', 'DREAM TURK',
        'TATLISES TV', 'TÜRKÜ TV'],
    'Sinema ve Dizi': ['TRT DİZİ', 'BEIN MOVIES', 'BEIN SERIES', 'SİNEMA TV',
        'MOVIESMART', 'FX', 'FX TV'],
    'Dini Kanallar': ['DİYANET TV', 'TRT DİYANET', 'LALEGÜL TV',
        'DOST TV', 'SEMERKAND TV', 'MEKKE TV', 'MEDİNE TV'],
    'Yerel Kanallar': ['KADIRGA TV',
        'ÇAY TV', 'CAY TV', 'KANAL 26', 'KANAL 23', 'KANAL 3',
        'KANAL FIRAT', 'OLAY TV', 'AKDENİZ TV', 'AKDENIZ TV',
        'KON TV', 'KONTV', 'ERCİYES TV', 'KAYSERİ TV', 'KAYSERI TV',
        'TRABZON TV', 'ORDU TV', 'ÇORUM TV', 'CORUM TV', 'VİZYON 58 TV'],
    'Alışveriş Kanalları': ['SHOPPING TV', 'EV SHOPPING TV', 'BEST MARKET TV'],
}

# Ülke/yayıncı doğrulaması olmayan adlar otomatik yabancı sayılmaz.
FOREIGN_EXACT = ['BBC WORLD NEWS', 'BBC NEWS', 'CNN INTERNATIONAL', 'CNN INT',
    'AL JAZEERA', 'AL JAZEERA ENGLISH', 'FRANCE 24', 'DW ENGLISH',
    'DEUTSCHE WELLE', 'EURONEWS', 'RT', 'RUSSIA TODAY', 'NHK WORLD',
    'CGTN', 'TRT WORLD', 'PRESS TV', 'TV5 MONDE', 'TV5MONDE',
    'RAI UNO', 'RAI 1', 'ZDF', 'ARD', 'DAS ERSTE', 'ARTE', 'BFM TV',
    'AL ARABIYA', 'SKY NEWS', 'BLOOMBERG EUROPE']
# İçerik türü ve ülke/bölge birbirinden bağımsızdır.
# Buradaki eşleşmeler sadece bilinen kanal adları için geçerlidir;
# bir kanal adının yabancı dilde olması ülkesini kesinleştirmez.
FOREIGN_DIRECTORY = {
    # Kanal adı: (ülke/bölge, içerik kategorisi)
    'RUSSIA 24': ('Rusya', 'Haber Kanalları'),
    'RUSSIA 1': ('Rusya', 'Ulusal Kanallar'),
    'RUSSIA K': ('Rusya', 'Eğitim ve Kültür'),
    'RTR PLANETA': ('Rusya', 'Ulusal Kanallar'),
    'RTR PLANETA INTERNATIONAL': ('Rusya', 'Ulusal Kanallar'),
    'IZVESTIYA': ('Rusya', 'Haber Kanalları'),
    'IZVESTIA': ('Rusya', 'Haber Kanalları'),
    'MOSCOW 24': ('Rusya', 'Haber Kanalları'),
    'NTV SERIAL': ('Rusya', 'Sinema ve Dizi'),
    'NTV STYLE': ('Rusya', 'Yaşam Kanalları'),
    'NTV PRAVO': ('Rusya', 'Eğitim ve Kültür'),
    'DOMASHNIY INTERNATIONAL': ('Rusya', 'Ulusal Kanallar'),
    'DOMASHNIY': ('Rusya', 'Ulusal Kanallar'),
    'PERETS INTERNATIONAL': ('Rusya', 'Eğlence Kanalları'),
    'REN INTERNATIONAL': ('Rusya', 'Ulusal Kanallar'),
    'REN TV': ('Rusya', 'Ulusal Kanallar'),
    'STS INTERNATIONAL': ('Rusya', 'Eğlence Kanalları'),
    'STS': ('Rusya', 'Eğlence Kanalları'),
    'TNT INTERNATIONAL': ('Rusya', 'Eğlence Kanalları'),
    'TNT INT': ('Rusya', 'Eğlence Kanalları'),
    'TNT MUSIC': ('Rusya', 'Müzik Kanalları'),
    '5 INTERNATIONAL': ('Rusya', 'Ulusal Kanallar'),
    '5 KANAL': ('Rusya', 'Ulusal Kanallar'),
    'START WORLD': ('Belirlenmedi', 'Sinema ve Dizi'),
    'BBC NEWS': ('Birleşik Krallık', 'Haber Kanalları'),
    'BBC WORLD NEWS': ('Birleşik Krallık', 'Haber Kanalları'),
    'SKY NEWS': ('Birleşik Krallık', 'Haber Kanalları'),
    'CNN INTERNATIONAL': ('ABD', 'Haber Kanalları'),
    'CNN INT': ('ABD', 'Haber Kanalları'),
    'FRANCE 24': ('Fransa', 'Haber Kanalları'),
    'TV5 MONDE': ('Fransa', 'Ulusal Kanallar'),
    'TV5MONDE': ('Fransa', 'Ulusal Kanallar'),
    'DEUTSCHE WELLE': ('Almanya', 'Haber Kanalları'),
    'DW ENGLISH': ('Almanya', 'Haber Kanalları'),
    'ZDF': ('Almanya', 'Ulusal Kanallar'),
    'ARD': ('Almanya', 'Ulusal Kanallar'),
    'DAS ERSTE': ('Almanya', 'Ulusal Kanallar'),
    'RAI 1': ('İtalya', 'Ulusal Kanallar'),
    'RAI UNO': ('İtalya', 'Ulusal Kanallar'),
    'NHK WORLD': ('Japonya', 'Haber Kanalları'),
    'CGTN': ('Çin', 'Haber Kanalları'),
    'AL JAZEERA': ('Katar', 'Haber Kanalları'),
    'AL JAZEERA ENGLISH': ('Katar', 'Haber Kanalları'),
    'AL ARABIYA': ('Suudi Arabistan', 'Haber Kanalları'),
    'PRESS TV': ('İran', 'Haber Kanalları'),
    'TRT WORLD': ('Türkiye', 'Haber Kanalları'),
    'EURONEWS': ('Çok uluslu', 'Haber Kanalları'),
    'ARTE': ('Fransa / Almanya', 'Eğitim ve Kültür'),
}
# Kaynak listesinde görülen, tam adla tanımlanabilen ek yayınlar.
# Ülke, kanalın yayıncı kimliğine dayanır; Türksat'ta yayınlanıyor olması
# kanalın Türk olduğu anlamına gelmez.
CURATED_EXTRA = {
    'RTVI': ('Rusya', 'Genel Kanallar'),
    'NTV MIR': ('Rusya', 'Genel Kanallar'),
    'UMKA': ('Rusya', 'Çocuk Kanalları'),
    'START AIR': ('Belirlenmedi', 'Sinema ve Dizi'),
    'START EPIC': ('Belirlenmedi', 'Sinema ve Dizi'),
    'BBC FIRST': ('Birleşik Krallık', 'Sinema ve Dizi'),
    'EPIC DRAMA': ('Belirlenmedi', 'Sinema ve Dizi'),
    'DISNEY JUNIOR': ('ABD', 'Çocuk Kanalları'),
    'NICKTOONS': ('ABD', 'Çocuk Kanalları'),
    'MOONBUG': ('Birleşik Krallık', 'Çocuk Kanalları'),
    'NAT GEO': ('ABD', 'Belgesel'),
    'WILD': ('Belirlenmedi', 'Belgesel'),
    'TARİH TV': ('Türkiye', 'Belgesel'),
    'FIGHT NETWORK': ('Kanada', 'Spor Kanalları'),
    'HT SPOR': ('Türkiye', 'Spor Kanalları'),
    'A NEWS': ('Türkiye', 'Haber Kanalları'),
    'TRT GENÇ': ('Türkiye', 'Genel Kanallar'),
    'TÜRKMENELİ TV': ('Irak', 'Genel Kanallar'),
    'HABİTAT TV': ('Türkiye', 'Yaşam Kanalları'),
    'SHOW MAX': ('Türkiye', 'Eğlence Kanalları'),
    'SHOW TURK': ('Türkiye', 'Genel Kanallar'),
    'TV4': ('Türkiye', 'Genel Kanallar'),
}
FOREIGN_DIRECTORY.update(CURATED_EXTRA)

# Tam kanal adı değilse dahi anlaşılır yayın türü gösteren kontrollü aile
# adları. Bu kurallar yalnızca içerik türünü tahmin eder; ülke atamaz.
FAMILY_RULES = [
    ('Sinema ve Dizi', r'^(?:sinema|cinema) (?:aksiyon|aile|yerli|komedi|tv|1001|1002)(?: [0-9]+)?$'),
    ('Spor Kanalları', r'^(?:tivibu spor|be in sports|bein sports)(?: [0-9]+)?(?: ticari)?$'),
    ('Çocuk Kanalları', r'^(?:minika(?: (?:go|cocuk))?|nickelodeon|cartoon network)$'),
    ('Belgesel', r'^(?:nat geo|national geographic)(?: wild)?$'),
]

# v0.4.4: Rapor içinden seçilip elle gözden geçirilmiş ad eşleştirmeleri.
# Bunlar kullanıcı raporunun içerdiği isimlerle sınırlıdır; bilinmeyenlere ülke uydurulmaz.
REPORT_CHANNELS = {
    'Ulusal Kanallar': ['360', 'NOW', 'SHOW', 'TV8 INT', 'TRT TÜRK', 'TRT ARAPÇA', 'TRT KURD', 'TRT KURDİ', 'TRT AVAZ ULUSLARARASI', 'A2', 'EURO D', 'KANAL AVRUPA'],
    'Genel Kanallar': ['TV 1', 'TV 2', 'TLC', 'CNBC-E', 'TRT ULTRA HD TV', 'BENGÜ TÜRK', 'AKİT TV', 'BİR TV', 'MELTEM TV'],
    'Haber Kanalları': ['24', 'A PARA', 'EKOL TV', 'TH TÜRKHABER', 'GZT', 'BEIN SPORTS HABER'],
    'Spor Kanalları': ['COSMOSPORTS', 'SPORSMART 2', 'T.A.Y. TV', 'TARAFTAR', 'TARAFTAR 2', 'TARAFTAR 3'],
    'Sinema ve Dizi': ['BEIN SERIES 1','BEIN SERIES 2','FILMSCREEN', 'MBC 2', 'MBC MAX', 'BEIN İZ'],
    'Belgesel': ['BBC EARTH', 'DOCUSCREEN', 'ID'],
    'Çocuk Kanalları': ['CARTOONITO', 'CARTON NETWORK', 'AZOOMEE', 'BBC CBEEBIES', 'STOON TV'],
    'Müzik Kanalları': ['DREAM TV', 'POWERTURK', 'NR1 TÜRK TV', 'TMB TV'],
    'Eğitim ve Kültür': ['TRT EBA'],
    'Yaşam Kanalları': ['BEIN GURME','BEIN H&E','FASHION TV','ÇİFTÇİ TV','AGRO TV','PATI TV'],
    'Dini Kanallar': ['İKRA TV','SAT 7 TÜRK','VAV TV','LALEGÜL','KUDÜS TV','İLKE TV'],
    'Yerel Kanallar': ['KANAL URFA','KOCAELİ TV','KANAL 32','KANAL 58','KANAL 33','KANAL 15','KANAL 12','KANAL 1','KANAL 42','TV42','TV 264','TV 52','TV 41','GÜNEYDOĞU TV','KÖY TV','EKİN TÜRK TV','RUMELİ TV','TEK RUMELİ TV','KARADENİZ TV','HDKARADENİZ','VAN65','ES TV','AKSU TV','KANAL V','SUN RTV','GRT','ER TV','BRTV','TV DEN','EGEMAX TV','LİNE TV','HRT TV','GENÇ TV','AYAZ TV','MERCAN TV','CAN TEMPO TV','K KARDELEN TV','KANAL T','ADA TV','BRT 1','BRT 2','KIBRIS TV'],
}
REPORT_COUNTRIES = {
    'MBC 2':'Suudi Arabistan','MBC MAX':'Suudi Arabistan',
    'BBC EARTH':'Birleşik Krallık','BBC CBEEBIES':'Birleşik Krallık',
    'NHK WORLD-JAPAN':'Japonya','KBS KOREA':'Güney Kore','ARIRANG':'Güney Kore',
    'WION':'Hindistan','BRT 1':'KKTC','BRT 2':'KKTC','ADA TV':'KKTC',
    'KIBRIS TV':'KKTC',
}
REPORT_SCOPE = {
    'Yerel Kanallar':'Yerel / Bölgesel',
    'Ulusal Kanallar':'Ulusal',
}
# Genişletilebilir sözlük için tüm adlar kalite eki silinerek eşleştirilir.
# Genel yayını yabancı olsa bile Türk Ulusal Kanallar kategorisine zorlamaz.
REPORT_LOOKUP = {}
for _cat, _names in REPORT_CHANNELS.items():
    for _name in _names:
        REPORT_LOOKUP[_name] = _cat

# v0.4.6: Kullanıcının v0.4.4 raporundaki tam kanal adlarıyla sınırlandırılmış
# genişletilmiş sözlük. Ülke ile içerik birbirinden bağımsızdır.
# Belirsiz/çok genel adlar (ABC, ITV, TV1 vb.) bilinçli olarak eşleştirilmez.
V045_CHANNELS = {
    'Tanıtım ve Test': ['KABLO INFO', 'TÜRKSAT TANITIM', 'TİVİBU TANITIM',
        'TÜRKSAT SAAT', 'TARIM ORMAN EKRANI', 'DIGITURK 4K',
        'FREESAT 49', 'FREESAT 39', 'FREESAT 24', 'FREESAT ONE'],
    'Haber Kanalları': ['WION', 'DW', 'DW TV', 'NHK WORLD-JAPAN',
        'AL JAZEERA INTERNATINAL', '24KZ TV', 'TELENEWS', 'SZC', 'DERANA 24'],
    'Müzik Kanalları': ['MCM TOP', 'MEZZO', '9XM', 'HITZ'],
    'Çocuk Kanalları': ['ZAROK TV', 'JUNIOR WORLD', 'DA VINCI', 'DA VINCI HD'],
    'Belgesel': ['YABAN TV', 'DISCOVERY'],
    'Sinema ve Dizi': ['BEIN BOXOFFICE'],
    'Dini Kanallar': ['AL QURAN AL KAREEM TV', 'AL SUNNAH AL NABAWIYAH TV',
        'AL ZAHRA TV', 'SHRADDA', 'BUDDHIST', 'SRI DALDA MALIGAWA',
        'MEDITATION', 'RHEMA TV', 'PRAISE TV', 'LUMEN CHRISTI TV'],
    'Yerel Kanallar': ['KOZA TV', 'EDESSA TV', 'GONCA TV'],
    'Genel Kanallar': ['KANAL B', 'TGRT', 'FLASH TV', 'EUROSTAR', 'KBS KOREA',
        'KBS WORLD', 'ARIRANG', 'RUPAVAHINI', 'SWARNAVAHINI', 'SIRASA',
        'DERANA', 'HIRU', 'VASANTHAM', 'ITN', 'SHAKTHI', 'SIYATHA',
        'NETHRA', 'DASATHA', 'SUPREME', 'RANGIRI', 'ATHAVAN',
        'SADDAMAVAHINI', 'TNL', 'STAR TAMIL'],
    'Yaşam Kanalları': ['ŞÖMİNE KEYFİ', 'PROPERTY TV'],
}
V045_COUNTRIES = {
    'NHK WORLD-JAPAN':'Japonya', 'KBS KOREA':'Güney Kore',
    'KBS WORLD':'Güney Kore', 'ARIRANG':'Güney Kore', 'WION':'Hindistan',
    'DW':'Almanya', 'DW TV':'Almanya', 'MCM TOP':'Fransa',
    'MEZZO':'Fransa', '9XM':'Hindistan', '24KZ TV':'Kazakistan',
    'RUPAVAHINI':'Sri Lanka', 'SWARNAVAHINI':'Sri Lanka',
    'SIRASA':'Sri Lanka', 'DERANA':'Sri Lanka', 'HIRU':'Sri Lanka',
    'VASANTHAM':'Sri Lanka', 'ITN':'Sri Lanka', 'SHAKTHI':'Sri Lanka',
    'SIYATHA':'Sri Lanka', 'NETHRA':'Sri Lanka', 'DASATHA':'Sri Lanka',
    'RANGIRI':'Sri Lanka', 'SADDAMAVAHINI':'Sri Lanka',
    'TNL':'Sri Lanka', 'ATHAVAN':'Sri Lanka',
}
# Şehir sözlüğü yalnızca açık eşleşmelerde kullanılır; bilinmeyenler boş kalır.
V045_CITIES = {
    'KOZA TV':'Adana', 'EDESSA TV':'Şanlıurfa',
    'KANAL URFA':'Şanlıurfa', 'KOCAELİ TV':'Kocaeli',
    'KANAL 32':'Isparta', 'KANAL 58':'Sivas', 'KANAL 33':'Mersin',
    'KANAL 15':'Burdur', 'KANAL 12':'Bingöl', 'KANAL 42':'Konya',
    'TV42':'Konya', 'TV 264':'Sakarya', 'TV 52':'Ordu',
    'TV 41':'Kocaeli', 'VAN65':'Van', 'AKSU TV':'Kahramanmaraş',
    'KANAL FIRAT':'Elazığ', 'KADIRGA TV':'Trabzon',
    'ÇAY TV':'Rize', 'KAYSERİ TV':'Kayseri', 'ÇORUM TV':'Çorum',
}

def local_city_info(channel):
    attrs = channel.attrs if isinstance(channel.attrs, dict) else {}
    supplied = str(attrs.get('city') or attrs.get('şehir') or '').strip()
    if supplied:
        return supplied, 'Dosyadan'
    name_key = category_override_key(channel)
    city = V045_CITIES.get(name_key)
    return (city, 'Kanal sözlüğü') if city else ('Belirlenmedi', 'Bilinmiyor')

REGION_OPTIONS = ['Tümü', 'Türkiye', 'Rusya', 'Almanya', 'Birleşik Krallık', 'Fransa',
                  'ABD', 'Kanada', 'Irak', 'İtalya', 'Japonya', 'Çin', 'Katar', 'Suudi Arabistan',
                  'İran', 'Kazakistan', 'Sri Lanka', 'Güney Kore', 'Hindistan', 'KKTC', 'Çok uluslu', 'Fransa / Almanya', 'Belirlenmedi']
COUNTRY_OVERRIDES_PATH = CONFIG_PATH.parent / 'ulke_tercihleri.json'

def read_country_overrides():
    try:
        obj = json.loads(COUNTRY_OVERRIDES_PATH.read_text(encoding='utf-8'))
        return obj if isinstance(obj, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}

def write_country_overrides(items):
    COUNTRY_OVERRIDES_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=COUNTRY_OVERRIDES_PATH.parent, suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(items, f, ensure_ascii=False, indent=2)
            f.flush(); os.fsync(f.fileno())
        os.replace(temp, COUNTRY_OVERRIDES_PATH)
    finally:
        if os.path.exists(temp): os.unlink(temp)

def country_info(channel, overrides=None):
    key = category_override_key(channel)
    if overrides and key in overrides:
        return normalized_country(overrides[key]), 'Kullanıcı tercihi'
    existing = field_value(channel, 'country')
    if norm_name(existing) not in UNKNOWN_COUNTRIES:
        return normalized_country(existing), 'Dosyadan'
    key = known_channel_key(channel)
    if key in DOMESTIC_COUNTRIES:
        return DOMESTIC_COUNTRIES[key], 'Yerli kanal sözlüğü (tam ad)'
    if key in V045_COUNTRIES:
        return V045_COUNTRIES[key], 'v0.4.6 kanal sözlüğü'
    if key in REPORT_COUNTRIES:
        return REPORT_COUNTRIES[key], 'Rapor kanalı sözlüğü'
    known = FOREIGN_DIRECTORY.get(key)
    if known:
        return known[0], 'Kanal sözlüğü'
    # Doğrulanmamış TV adlarını ülkeye zorla atama.
    return 'Belirlenmedi', 'Bilinmiyor'

SCOPE_OPTIONS = ['Tümü','Ulusal','Yerel / Bölgesel','Uluslararası','Belirlenmedi']
SCOPE_OVERRIDES_PATH = CONFIG_PATH.parent / 'kapsam_tercihleri.json'

def read_scope_overrides():
    try:
        obj=json.loads(SCOPE_OVERRIDES_PATH.read_text(encoding='utf-8'))
        return obj if isinstance(obj,dict) else {}
    except (OSError,ValueError,TypeError):
        return {}

def scope_info(channel, overrides=None):
    key=category_override_key(channel)
    if overrides and key in overrides:
        return overrides[key], 'Kullanıcı tercihi'
    key=known_channel_key(channel)
    existing=field_value(channel,'broadcast_scope')
    if existing and existing in SCOPE_OPTIONS:
        return existing,'Dosyadan'
    country,_=country_info(channel)
    if (key in V045_LOOKUP and V045_LOOKUP[key]=='Yerel Kanallar') or (key in REPORT_LOOKUP and REPORT_LOOKUP[key]=='Yerel Kanallar') or key in {category_name_key(n) for n in EXACT_CHANNELS.get('Yerel Kanallar', [])}:
        return 'Yerel / Bölgesel','Kanal sözlüğü'
    if (key in REPORT_LOOKUP and REPORT_LOOKUP[key]=='Ulusal Kanallar' or key in {category_name_key(n) for n in EXACT_CHANNELS.get('Ulusal Kanallar', [])}) and country in ('Türkiye','Belirlenmedi'):
        return 'Ulusal','Kanal sözlüğü'
    if country not in ('Türkiye','Belirlenmedi'):
        return 'Uluslararası','Yayıncı ülkesinden tahmin'
    return 'Belirlenmedi','Bilinmiyor'

LOCAL_TERMS = ['KADIRGA', 'TRABZON', 'RİZE', 'RIZE', 'ORDU', 'GİRESUN',
    'GİRESUN', 'SAMSUN', 'KAYSERİ', 'KAYSERI', 'ERZURUM', 'VAN',
    'ANTALYA', 'BURSA', 'KONYA', 'DİYARBAKIR', 'DIYARBAKIR',
    'MALATYA', 'SİVAS', 'SIVAS', 'GAZİANTEP', 'GAZIANTEP',
    'DENİZLİ', 'DENIZLI', 'ADANA', 'HATAY', 'ELAZIĞ', 'ELAZIG', 'ÇORUM', 'CORUM']
CATEGORY_PATTERNS = {
    'Spor Kanalları': [r'\bSPOR\b', r'\bSPORTS?\b', r'\bEUROSPORT\b', r'\bFUTBOL\b'],
    'Haber Kanalları': [r'\bHABER\b', r'\bNEWS\b'],
    'Çocuk Kanalları': [r'\bÇOCUK\b', r'\bCOCUK\b', r'\bKIDS?\b', r'\bCARTOON\b', r'\bBABY\b'],
    'Müzik Kanalları': [r'\bMÜZİK\b', r'\bMUZIK\b', r'\bMUSIC\b', r'\bPOP\b', r'\bTÜRKÜ\b'],
    'Belgesel': [r'\bBELGESEL\b', r'\bDOCUMENTARY\b', r'\bNATURE\b'],
    'Sinema ve Dizi': [r'\bSİNEMA\b', r'\bSINEMA\b', r'\bCINEMA\b', r'\bMOVIES?\b', r'\bDİZİ\b'],
    'Dini Kanallar': [r'\bDİYANET\b', r'\bKURAN\b', r'\bKURAN-I\b'],
    'Alışveriş Kanalları': [r'\bSHOPPING\b', r'\bALIŞVERİŞ\b', r'\bALISVERIS\b'],
    'Eğitim ve Kültür': [r'\bEĞİTİM\b', r'\bEGITIM\b', r'\bKÜLTÜR\b', r'\bKULTUR\b'],
}
QUALITY_SUFFIX = re.compile(r'(?<!\w)(?:8K|4K|UHD|FHD|FULL\s*HD|HD|SD)(?!\w)', re.I)

def norm_name(value):
    import unicodedata
    value = str(value or '').replace('ı','i').replace('İ','i')
    value = unicodedata.normalize('NFKD', value.casefold())
    value = ''.join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r'[^a-z0-9]+', ' ', value).strip()

def category_name_key(name):
    # Only trailing quality labels identify variants of the same channel.
    key = norm_name(name)
    return re.sub(r'(?:\s+(?:8k|4k|uhd|fhd|full\s+hd|hd|sd))+$', '', key)

FOREIGN_DIRECTORY = {category_name_key(name): detail for name, detail in FOREIGN_DIRECTORY.items()}
REPORT_LOOKUP = {category_name_key(k): v for k,v in REPORT_LOOKUP.items()}
REPORT_COUNTRIES = {category_name_key(k):v for k,v in REPORT_COUNTRIES.items()}
V045_LOOKUP = {category_name_key(name):group for group,names in V045_CHANNELS.items() for name in names}
V045_COUNTRIES = {category_name_key(name):country for name,country in V045_COUNTRIES.items()}
V045_CITIES = {category_name_key(name):city for name,city in V045_CITIES.items()}


# Exact identities only: a Turkish city/language/provider substring is not proof.
# TRT source: https://www.trt.net.tr/kurumsal/televizyon
DOMESTIC_CHANNELS = [
    'TRT 1', 'TRT 2', 'TRT HABER', 'TRT SPOR', 'TRT SPOR YILDIZ',
    'TRT ÇOCUK', 'TRT MÜZİK', 'TRT BELGESEL', 'TRT AVAZ', 'TRT TÜRK',
    'TRT WORLD', 'TRT ARAPÇA', 'TRT KURDİ', 'TRT KURD', 'TRT DİYANET',
    'TRT DİYANET ÇOCUK', 'TRT EBA', 'TRT GENÇ',
    'TRT ULTRA HD TV', 'TRT AVAZ ULUSLARARASI',
    'TRT FM', 'TRT RADYO 1', 'TRT RADYO 3', 'TRT NAĞME', 'TRT TÜRKÜ',
    'TRT RADYO HABER', 'TRT HABER RADYO', 'TRT RADYO KURDİ',
    'TRT MEMLEKETİM', 'TRT MEMLEKETİM FM', 'TRT WORLD RADIO', 'TRT WORLD RD',
    # Broadcaster lists and contacts: see CLASSIFICATION.md.
    'ATV', 'ATV AVRUPA', 'A HABER', 'A SPOR', 'A2', 'A NEWS', 'A PARA',
    'MİNİKA GO', 'MİNİKA ÇOCUK', 'VAV TV',
    'KANAL D', 'CNN TÜRK', 'TEVE2', 'DREAM TV',
]
# These local identities already have reviewed Turkish cities in V045_CITIES.
DOMESTIC_COUNTRIES = {category_name_key(name): 'Türkiye'
                      for name in DOMESTIC_CHANNELS}
DOMESTIC_COUNTRIES.update({key: 'Türkiye' for key in V045_CITIES})

FOREIGN_DIRECTORY[category_name_key('TV5')] = ('Türkiye', 'Genel Kanallar')

# No fuzzy, prefix or substring matching: each spelling identifies one channel.
CHANNEL_ALIASES = {
    category_name_key(alias): category_name_key(target)
    for alias, target in {
        'TRT1': 'TRT 1', 'TRT2': 'TRT 2', 'TRTSPOR': 'TRT SPOR',
        'TRTCOCUK': 'TRT ÇOCUK', 'TRTHABER': 'TRT HABER',
        'TV 8': 'TV8', 'TV 8.5': 'TV8.5', 'TV 8 INT': 'TV8 INT',
        'BE IN SPORTS 1': 'BEIN SPORTS 1',
        'BE IN SPORTS 2': 'BEIN SPORTS 2',
        'BE IN SPORTS 3': 'BEIN SPORTS 3',
        'AL JAZEERA INTERNATINAL': 'AL JAZEERA',
        'CARTON NETWORK': 'CARTOON NETWORK',
        'TV 5': 'TV5',
        'TV5 MONDE EUROPE': 'TV5MONDE', 'TV5MONDE EUROPE': 'TV5MONDE',
        'SEMERKAND HD TV': 'SEMERKAND TV',
    }.items()
}
COUNTRY_ALIASES = {norm_name(value): value for value in REGION_OPTIONS[1:]}
COUNTRY_ALIASES.update({
    'tr': 'Türkiye', 'tur': 'Türkiye', 'turkey': 'Türkiye', 'turkiye': 'Türkiye',
    'de': 'Almanya', 'deu': 'Almanya', 'germany': 'Almanya',
    'gb': 'Birleşik Krallık', 'gbr': 'Birleşik Krallık', 'uk': 'Birleşik Krallık',
    'united kingdom': 'Birleşik Krallık',
    'us': 'ABD', 'usa': 'ABD', 'united states': 'ABD',
    'ru': 'Rusya', 'rus': 'Rusya', 'russia': 'Rusya',
})
UNKNOWN_COUNTRIES = {'', 'belirlenmedi', 'bilinmiyor', 'unknown', 'unspecified', 'n a'}

def known_channel_key(channel):
    key = category_override_key(channel)
    return CHANNEL_ALIASES.get(key, key)

def normalized_country(value):
    text = str(value or '').strip()
    return COUNTRY_ALIASES.get(norm_name(text), text)


def category_override_key(channel):
    # Farklı frekanslardaki aynı adlı kanallara da kullanıcının tercihi uygulanır.
    return category_name_key(channel.name)

OVERRIDES_PATH = CONFIG_PATH.parent / 'kategori_tercihleri.json'

def read_overrides():
    try:
        val=json.loads(OVERRIDES_PATH.read_text(encoding='utf-8'))
        return val if isinstance(val,dict) else {}
    except (OSError, ValueError, TypeError):
        return {}

def write_overrides(values):
    OVERRIDES_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name=tempfile.mkstemp(dir=OVERRIDES_PATH.parent, suffix='.tmp')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(values,f,ensure_ascii=False,indent=2)
            f.flush();os.fsync(f.fileno())
        os.replace(temp_name,OVERRIDES_PATH)
    finally:
        if os.path.exists(temp_name):os.unlink(temp_name)

# Onaylar, yalnızca kanal kimliği/kanonik ad ile bağlanır; SD/HD aynı kurala uyar.
VERIFIED_PATH = CONFIG_PATH.parent / 'dogrulanmis_kanallar_v046.json'

def read_verified():
    try:
        data=json.loads(VERIFIED_PATH.read_text(encoding='utf-8'))
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError,TypeError):
        return {}

def save_verified(data):
    VERIFIED_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=VERIFIED_PATH.parent,suffix='.tmp')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(data,f,ensure_ascii=False,indent=2)
            f.flush();os.fsync(f.fileno())
        os.replace(tmp,VERIFIED_PATH)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def verification_key(channel):
    # Kimlik yoksa SD/HD varyantlarını eşleştir, bilinmeyen isimleri birleştirme.
    return ('id:'+channel.tvg_id.strip().casefold()) if channel.tvg_id.strip() else 'name:'+category_override_key(channel)

def classification_state(channel,categories,overrides=None,verified=None):
    key=verification_key(channel)
    record=(verified or {}).get(key)
    if isinstance(record,dict) and record.get('category') in categories:
        return record['category'],'Elle doğrulandı','Onaylı'
    group,reason=guess_category(channel,categories,overrides)
    if reason=='Kullanıcı tercihi':
        return group,reason,'Kullanıcı tercihi (doğrulanmadı)'
    if reason=='Yayın biçimi':
        return group,reason,'Biçim'
    if reason in ('Kanal sözlüğü (tam ad)','Rapor kanalı sözlüğü','v0.4.6 sözlüğü (tam ad)'):
        return group,reason,'Sözlük'
    return group,reason,'İncele'

def guess_category(channel, categories, overrides=None):
    overrides = overrides or {}
    key=category_override_key(channel)
    if key in overrides and overrides[key] in categories:
        return overrides[key], 'Kullanıcı tercihi'
    if format_quality(channel)[0]=='Radyo' or channel.group == 'Radyo':
        return ('Radyo' if 'Radyo' in categories else channel.group), 'Yayın biçimi'
    key=known_channel_key(channel)
    canonical={category_name_key(name):group for group, names in EXACT_CHANNELS.items()
               for name in names}
    # Yabancı yayınlar ayrı ülke/bölge alanında tutulur; içerik türünü ezmez.
    canonical.update({k:('Genel Kanallar' if v[1]=='Ulusal Kanallar' and v[0] not in ('Türkiye','Belirlenmedi') else v[1]) for k,v in FOREIGN_DIRECTORY.items()})
    canonical.update(REPORT_LOOKUP)
    canonical.update(V045_LOOKUP)
    group=canonical.get(key)
    if group in categories:
        return group, 'v0.4.6 sözlüğü (tam ad)' if key in V045_LOOKUP else ('Rapor kanalı sözlüğü' if key in REPORT_LOOKUP else 'Kanal sözlüğü (tam ad)')
    text=category_name_key(channel.name)
    if not text:
        return ('İncelenecek' if 'İncelenecek' in categories else 'Diğer'), 'Belirsiz'
    # Uzun alt dizgi yerine sözcük sınırları; birden çok kategori isabet ederse tahmin yok.
    hits=[]
    for cat, patterns in CATEGORY_PATTERNS.items():
        if cat in categories and any(re.search(p,channel.name,flags=re.I) for p in patterns):
            hits.append(cat)
    if len(hits)==1:
        return hits[0], 'Tür adı ipucu (kontrol önerilir)'
    # Şehir adı tek başına spor/haber/çocuk gibi içerik türlerini ezmemeli.
    # Çakışan tür ipuçlarında emin olunmayan kanalı otomatik sınıflandırma.
    if not hits:
        is_tv=bool(re.search(r'\b(?:tv|televizyon|kanal)\b',text))
        if is_tv and any(re.search(r'\b'+re.escape(norm_name(x))+r'\b',text) for x in LOCAL_TERMS):
            if 'Yerel Kanallar' in categories:
                return 'Yerel Kanallar', 'Şehir adı ipucu (kontrol önerilir)'
    family_hits = {cat for cat, pattern in FAMILY_RULES
                   if not hits and re.fullmatch(pattern, text)}
    if len(family_hits)==1:
        cat=next(iter(family_hits))
        if cat in categories:
            return cat, 'Kontrollü yayın ailesi (kontrol önerilir)'
    if channel.group in categories and channel.group not in ('Diğer','İncelenecek'):
        return channel.group, 'Dosya grubu'
    return ('İncelenecek' if 'İncelenecek' in categories else 'Diğer'), 'Belirsiz'


def quality_info(channel):
    # Akışın çözünürlüğünü ölçmez. Her zaman kaynağı açıkça belirt.
    for field in ('height', 'video_height', 'resolution_height'):
        try:
            height = int(channel.attrs.get(field, 0))
            if height:
                return ('8K' if height >= 4000 else '4K' if height >= 2000
                        else 'FHD' if height >= 1000 else 'HD' if height >= 700 else 'SD'), 'Meta veri'
        except (TypeError, ValueError):
            pass
    name = channel.name.casefold()
    match = re.search(r'(?<![a-z0-9])(8k|4k|uhd|fhd|full\s*hd|hd|sd)(?![a-z0-9])', name)
    if match:
        token = match.group(1)
        return ('8K' if token == '8k' else '4K' if token in ('4k','uhd')
                else 'FHD' if token in ('fhd','full hd') else token.upper()), 'İsimden tahmin'
    return 'Bilinmiyor', 'Ölçülmedi'


def field_value(channel, field):
    val = channel.attrs.get(field, '') if isinstance(channel.attrs, dict) else ''
    return str(val).strip() if val is not None else ''


def encryption_info(channel):
    raw = field_value(channel, 'encryption')
    if not raw or raw.casefold() in ('unknown', 'bilinmiyor', 'belirtilmemiş', '-', '?'):
        return 'Bilinmiyor', 'Belirtilmemiş'
    if raw.casefold() in ('şifresiz', 'sifresiz', 'fta', 'free', 'free to air', 'clear', 'none'):
        return 'Şifresiz', 'FTA'
    # Sources can encode multiple CA systems. Preserve the exact reported names.
    return 'Şifreli', raw


def format_quality(channel):
    raw = field_value(channel, 'broadcast_format').upper()
    if raw in ('RD', 'RADIO', 'RADYO'):
        return 'Radyo', 'Frekans listesi'
    if raw in ('SD', 'HD', 'FHD', '4K', 'UHD', '8K'):
        return ('4K' if raw == 'UHD' else raw), 'Frekans listesi (format)'
    return quality_info(channel)


def satellite_display(channel):
    raw = field_value(channel, 'satellite')
    codes = {'T3A': 'Türksat 3A', 'T4A': 'Türksat 4A', 'T5B': 'Türksat 5B', 'T6A': 'Türksat 6A'}
    return codes.get(raw.upper(), raw) or '—'


def technical_info(channel):
    keys = [('Uydu', satellite_display(channel)),
        ('Frekans (MHz)', field_value(channel, 'frequency_mhz')),
        ('Polarizasyon', field_value(channel, 'polarization')),
        ('Sembol oranı (KS/s)', field_value(channel, 'symbol_rate')),
        ('FEC', field_value(channel, 'fec')),
        ('Kapsama', field_value(channel, 'coverage')),
        ('Video PID', field_value(channel, 'video_pid')),
        ('Ses PID', field_value(channel, 'audio_pid')),
        ('Paket', field_value(channel, 'package')),
        ('Şehir', local_city_info(channel)[0])]
    return '\n'.join(f'{key}: {value or "—"}' for key, value in keys)


def read_categories():
    if CONFIG_PATH.exists():
        data = json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
        cats = data.get('categories')
        if isinstance(cats, list) and cats and all(isinstance(x, str) and x.strip() for x in cats):
            return list(dict.fromkeys(cats + [x for x in DEFAULT_CATEGORIES if x not in cats]))
    return list(DEFAULT_CATEGORIES)


def write_categories(categories):
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps({'categories': categories}, ensure_ascii=False, indent=2)
    fd, tmp = tempfile.mkstemp(dir=CONFIG_PATH.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, CONFIG_PATH)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)



LOGO_DIR = Path.home() / '.tv_kanal_duzenleyici' / 'logos'
LOGO_CATALOG = LOGO_DIR / 'catalog.json'
LOGO_STATE = LOGO_DIR / 'state.json'
LOGO_SOURCE = 'https://iptv-org.github.io/api/logos.json'
WEEK_SECONDS = 7 * 24 * 60 * 60


def safe_logo_url(url):
    parsed = urlparse(url)
    return parsed.scheme == 'https' and bool(parsed.hostname) and not parsed.username


def logo_match(channel, catalog):
    """Only match exact tvg-id; never silently guess from similar names."""
    wanted = channel.tvg_id.strip().casefold()
    if not wanted:
        return None
    for item in catalog:
        if not isinstance(item, dict):
            continue
        if str(item.get('channel') or '').strip().casefold() == wanted:
            url = str(item.get('url') or '')
            if safe_logo_url(url):
                return url
    return None


def logo_cache_file(url):
    return LOGO_DIR / (hashlib.sha256(url.encode('utf-8')).hexdigest() + '.png')


def download_logo_png(url):
    """Download only small PNG logo files; leave SVG/JPEG as clickable URLs."""
    if not safe_logo_url(url) or not urlparse(url).path.lower().endswith('.png'):
        return None
    LOGO_DIR.mkdir(parents=True, exist_ok=True)
    target = logo_cache_file(url)
    if target.exists():
        return target
    req = Request(url, headers={'User-Agent': 'TVKanalDuzenleyici/0.4'})
    with urlopen(req, timeout=8) as response:
        if response.headers.get('Content-Length') and int(response.headers['Content-Length']) > 1_500_000:
            return None
        payload = response.read(1_500_001)
    if len(payload) > 1_500_000 or not payload.startswith(b'\x89PNG\r\n\x1a\n'):
        return None
    fd, temp_name = tempfile.mkstemp(dir=LOGO_DIR, suffix='.part')
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(payload)
        os.replace(temp_name, target)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
    return target


class MultiSelection:
    """Empty selection means all; selected values are ORed within this filter."""
    def __init__(self): self.selected=set()
    def set(self, values):
        self.selected=set() if values=='Tümü' else ({values} if isinstance(values,str) else set(values))
    def get(self): return 'Tümü' if not self.selected else ', '.join(sorted(self.selected))
    def accepts(self, value): return not self.selected or value in self.selected
    def accepts_any(self, values): return not self.selected or bool(self.selected.intersection(values))


class MultiFilter(ttk.Menubutton):
    def __init__(self, master, selection, values, command, width=15):
        self.selection=selection
        self.values=[v for v in values if v!='Tümü']
        self.command=command
        self.caption=tk.StringVar(value=selection.get())
        self.popup=None
        super().__init__(master,textvariable=self.caption,width=width)
        self.bind('<Button-1>',self._open)
        self.bind('<space>',self._open)
        self.bind('<Return>',self._open)
        self.bind('<Down>',self._open)
    def configure(self, cnf=None, **kwargs):
        if 'values' in kwargs:
            if self.popup is not None and self.popup.winfo_exists(): self._close()
            self.values=[v for v in kwargs.pop('values') if v!='Tümü']
            self.selection.selected.intersection_update(self.values)
            self.sync()
        return super().configure(cnf,**kwargs)
    config=configure
    def sync(self):
        choices=[v for v in self.values if v in self.selection.selected]
        text='Tümü' if not choices else ', '.join(choices[:2])+ (f' +{len(choices)-2}' if len(choices)>2 else '')
        self.caption.set(text+' ▾')
    def _close(self):
        root=self.winfo_toplevel()
        for event,binding in getattr(self,'_dismiss_bindings',[]):
            root.unbind(event,binding)
        self._dismiss_bindings=[]
        if self.popup is not None and self.popup.winfo_exists(): self.popup.destroy()
        self.popup=None
        if getattr(root,'_active_filter',None) is self: root._active_filter=None

    def _outside(self,event):
        widget=event.widget
        while widget is not None:
            if widget is self or widget is self.popup: return
            widget=getattr(widget,'master',None)
        self._close()

    def _open(self,event=None):
        root=self.winfo_toplevel()
        if self.popup is not None and self.popup.winfo_exists():
            self._close();return 'break'
        previous=getattr(root,'_active_filter',None)
        if previous is not None: previous._close()
        root._active_filter=self
        popup=ttk.Frame(root,relief='solid',borderwidth=1);self.popup=popup
        width=max(self.winfo_width(),180)
        x=max(0,min(self.winfo_rootx()-root.winfo_rootx(),root.winfo_width()-width))
        y=self.winfo_rooty()-root.winfo_rooty()+self.winfo_height()
        height=min((len(self.values)+1)*30+4,260,max(50,root.winfo_height()-y-6))
        canvas=tk.Canvas(popup,width=width-17,height=height,highlightthickness=0,bg='white')
        bar=ttk.Scrollbar(popup,orient='vertical',command=canvas.yview)
        canvas.pack(side='left',fill='both',expand=True)
        if (len(self.values)+1)*30+4>height: bar.pack(side='right',fill='y')
        canvas.configure(yscrollcommand=bar.set)
        inside=ttk.Frame(canvas)
        canvas.create_window((0,0),window=inside,anchor='nw',width=width-17)
        inside.bind('<Configure>',lambda _:canvas.configure(scrollregion=canvas.bbox('all')))
        choices={v:tk.BooleanVar(value=v in self.selection.selected) for v in self.values}
        all_var=tk.BooleanVar(value=not self.selection.selected)
        def changed(value=None):
            if value is None:
                self.selection.set('Tümü')
                for var in choices.values(): var.set(False)
            else:
                self.selection.set([v for v,var in choices.items() if var.get()])
            all_var.set(not self.selection.selected)
            self.sync();self.command()
        ttk.Checkbutton(inside,text='Tümü',variable=all_var,command=changed).pack(fill='x',padx=5,pady=2)
        for value,var in choices.items():
            ttk.Checkbutton(inside,text=value,variable=var,command=lambda v=value:changed(v)).pack(fill='x',padx=5,pady=2)
        popup.place(x=x,y=y,width=width,height=height);popup.lift()
        self._dismiss_bindings=[
            ('<ButtonPress-1>',root.bind('<ButtonPress-1>',self._outside,add='+')),
            ('<Escape>',root.bind('<Escape>',lambda _:self._close(),add='+')),
            ('<Configure>',root.bind('<Configure>',lambda e:self._close() if e.widget is root else None,add='+'))]
        return 'break'


class FlowFrame(ttk.Frame):
    """Wrap toolbar controls onto additional rows as the window narrows."""
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self._pending = None
        self.bind('<Configure>', self._schedule_flow)

    def _schedule_flow(self, event=None):
        if self._pending is None:
            self._pending = self.after_idle(self._flow)

    def _flow(self):
        self._pending = None
        width = max(100, (self.winfo_width() if self.winfo_ismapped() else self.winfo_toplevel().winfo_width()-20) - 16)
        children = [child for child in self.winfo_children() if not isinstance(child,(tk.Menu,tk.Toplevel))]
        for child in children:
            child.pack_forget()
            child.grid_forget()
        x, y, row_height = 0, 4, 0
        for child in children:
            needed = child.winfo_reqwidth() + 12
            height = child.winfo_reqheight()
            if x and x + needed > width:
                x, y, row_height = 0, y + row_height + 6, 0
            child.place(x=x+6,y=y,width=child.winfo_reqwidth(),height=height)
            x += needed
            row_height = max(row_height,height)
        self.configure(height=y+row_height+6)


class App(TkinterDnD.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.brand_icon = tk.PhotoImage(file=str(Path(__file__).parent / 'assets' / 'kanal-i-zasyon-48.png'))
        self.iconphoto(True, self.brand_icon)
        self.geometry('1330x790')
        self.minsize(640,480)
        self.channels = []
        try:
            self.categories = read_categories()
        except Exception:
            self.categories = list(DEFAULT_CATEGORIES)
        self.path = None
        self.status = tk.StringVar(value='Kanal listesi dosyasını pencereye sürükleyin veya Aç düğmesini kullanın.')
        self.search = tk.StringVar()
        self.search.trace_add('write', lambda *_: self.refresh())
        self.filter_group = None
        self.encryption_filter = MultiSelection()
        self.quality_filter = MultiSelection()
        self.category_overrides = read_overrides()
        self.verified_channels = read_verified()
        self.review_filter = MultiSelection()
        self.country_overrides = read_country_overrides()
        self.scope_overrides = read_scope_overrides()
        self.scope_filter = MultiSelection()
        self.country_filter = MultiSelection()
        self.cas_filter = MultiSelection()
        self.show_satellite = tk.BooleanVar(value=True)
        self.show_frequency = tk.BooleanVar(value=True)
        self.dirty = False
        self.images = {}
        self.logo_jobs = queue.Queue()
        self.logo_busy = False
        self.catalog = []
        self._load_catalog()
        self._make_ui()
        self._register_file_drop(self)
        self.protocol('WM_DELETE_WINDOW', self.close_app)
        self.after(400, self._poll_logo_jobs)
        self.after(1500, self._auto_logo_check)

    def _make_ui(self):
        style = ttk.Style(self)
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        palette={'bg':'#f3f6f7','surface':'#ffffff','ink':'#283b46',
                 'muted':'#71828c','line':'#e2e9ed','accent':'#477d79',
                 'soft':'#e6f0ee','hover':'#dbeae7','blue':'#eaf1f8'}
        self.option_add('*Font', ('Segoe UI',10))
        self.option_add('*Menu.background',palette['surface'])
        self.option_add('*Menu.foreground',palette['ink'])
        style.configure('.',font=('Segoe UI',10),background=palette['surface'],foreground=palette['ink'])
        style.configure('TFrame',background=palette['surface'])
        style.configure('TLabel',background=palette['surface'],foreground=palette['ink'])
        style.configure('TButton',padding=(10,6),background='#edf3f4',foreground=palette['ink'],
                        borderwidth=0,focusthickness=1,focuscolor=palette['accent'])
        style.map('TButton',background=[('pressed',palette['hover']),('active',palette['soft'])],
                  foreground=[('disabled','#a4b1b8')])
        style.configure('Primary.TButton',background=palette['accent'],foreground='white',font=('Segoe UI',10,'bold'))
        style.map('Primary.TButton',background=[('pressed','#335f5c'),('active','#588f89')],foreground=[('disabled','#c2d2d0')])
        style.configure('TMenubutton',padding=(10,6),background=palette['soft'],borderwidth=0)
        style.configure('TEntry',padding=5,fieldbackground='#f8fafb',bordercolor=palette['line'],lightcolor=palette['line'],darkcolor=palette['line'])
        style.map('TEntry',bordercolor=[('focus',palette['accent'])])
        style.configure('TCombobox',padding=4,fieldbackground='#f8fafb',background='#edf3f4',bordercolor=palette['line'],arrowsize=12)
        style.map('TCombobox',fieldbackground=[('readonly','#f8fafb')],selectbackground=[('readonly','#f8fafb')],selectforeground=[('readonly',palette['ink'])])
        style.configure('TCheckbutton',padding=3,background=palette['surface'])
        style.map('TCheckbutton',background=[('active',palette['soft'])])
        style.configure('Treeview',rowheight=33,font=('Segoe UI',10),background=palette['surface'],
                        fieldbackground=palette['surface'],foreground=palette['ink'],borderwidth=0)
        style.configure('Treeview.Heading',padding=(8,9),font=('Segoe UI',10,'bold'),
                        background='#edf3f5',foreground='#58707e',borderwidth=0,relief='flat')
        style.map('Treeview',background=[('selected','#dbece8')],foreground=[('selected','#244f4a')])
        style.map('Treeview.Heading',background=[('active','#e1ebee')])
        style.configure('TScrollbar',background='#cadadf',troughcolor='#f4f7f8',borderwidth=0,arrowsize=13)
        style.map('TScrollbar',background=[('active','#a8c2c8')])
        style.configure('TNotebook',background=palette['bg'],borderwidth=0)
        style.configure('TNotebook.Tab',padding=(16,8),background='#eaf0f2',foreground=palette['muted'])
        style.map('TNotebook.Tab',background=[('selected','white')],foreground=[('selected',palette['accent'])])
        style.configure('TPanedwindow',background=palette['bg'])
        self.configure(bg=palette['bg'])
        self.toolbar_tabs=ttk.Notebook(self)
        self._toolbar_compact=None
        top = FlowFrame(self,padding=6)
        top.pack(fill='x')
        ttk.Label(top, image=self.brand_icon).pack(side='left', padx=(0,8))
        ttk.Label(top, text='Kanal-i-zasyon', font=('Segoe UI',17,'bold')).pack(side='left',padx=(0,20))
        ttk.Button(top,text='Dosya Aç',command=self.open_file,style='Primary.TButton').pack(side='left',padx=3)
        ttk.Button(top,text='Farklı Kaydet',command=self.export).pack(side='left',padx=3)
        def menu_button(label, items):
            menu=tk.Menu(top,tearoff=False)
            for title,callback in items:
                if title is None: menu.add_separator()
                else: menu.add_command(label=title,command=callback)
            ttk.Menubutton(top,text=label+' ▾',menu=menu).pack(side='left',padx=3)
        menu_button('Dosya İşlemleri',[('Örnek Liste',self.load_demo),('Yeni Listeyle Karşılaştır',self.import_new),('Desteklenen Biçimler',self.show_supported_formats)])
        menu_button('Seçili Kanallar',[('Görünen Tümünü Seç  Ctrl+A',self.select_all_channels),('Seçimi Kaldır',self.clear_channel_selection),
                    (None,None),('Favori Durumunu Değiştir',self.toggle_favorite),('Kategoriyi Doğrula',self.verify_selected)])
        menu_button('Kategoriler',[('Kategori Şablonunu Düzenle',self.manage_categories),('Seçilenleri Kategoriye Taşı',self.batch_group),('Otomatik Grupla',self.auto_group)])
        menu_button('Sıralama',[('Şablona Göre Sırala',self.sort_categories),('Kaliteye Göre Sırala',self.sort_quality)])
        menu_button('Araçlar',[('Sınıflandırma Raporu',self.classification_report),('Logo Kataloğunu Güncelle',self.update_catalog),('Seçilenlere Logo Eşleştir',self.match_selected_logos)])
        searchbar = FlowFrame(self,padding=(6,0,6,3));searchbar.pack(fill='x')
        ttk.Label(searchbar,text='Kanal ara:').pack(side='left')
        ttk.Entry(searchbar,textvariable=self.search,width=36).pack(side='left',padx=(7,15))
        ttk.Button(searchbar,text='↑ Yukarı Taşı',command=lambda:self.move(-1)).pack(side='left',padx=3)
        ttk.Button(searchbar,text='↓ Aşağı Taşı',command=lambda:self.move(1)).pack(side='left',padx=3)
        self.selection_count=tk.StringVar(value='0 kanal seçili')
        ttk.Label(searchbar,textvariable=self.selection_count,foreground='#71828c').pack(side='left',padx=12)
        filterbar=FlowFrame(self,padding=(6,0,6,3));filterbar.pack(fill='x')
        self.filter_widgets=[]
        definitions=[('Şifre durumu',self.encryption_filter,['Tümü','Şifresiz','Şifreli','Bilinmiyor'],'status_box'),
            ('Şifre sistemi',self.cas_filter,['Tümü'],'cas_box'),
            ('Kalite',self.quality_filter,['Tümü','SD','HD','FHD','4K','8K','Radyo','Bilinmiyor'],'quality_box'),
            ('Ülke/Bölge',self.country_filter,REGION_OPTIONS,'country_box'),
            ('Kapsam',self.scope_filter,SCOPE_OPTIONS,'scope_box'),
            ('Kategori Eşleşmesi',self.review_filter,['Tümü','Onaylı','Sözlük','Biçim','İncele','Kullanıcı tercihi (doğrulanmadı)'],'review_box')]
        for label,selection,values,attribute in definitions:
            group=ttk.Frame(filterbar)
            ttk.Label(group,text=label+':').pack(side='left',padx=(0,5))
            widget=MultiFilter(group,selection,values,self.refresh,width=16)
            widget.pack(side='left');widget.sync();group.pack(side='left')
            setattr(self,attribute,widget);self.filter_widgets.append(widget)
        ttk.Button(filterbar,text='Filtreleri Sıfırla',command=self.reset_filters).pack(side='left',padx=5)
        self.toolbar_frames=(top,searchbar,filterbar)
        self.bind('<Configure>',self._resize_toolbars,add='+')
        body = ttk.Frame(self)
        body.pack(fill='both',expand=True,padx=8,pady=4)
        self.responsive_body = body
        self.wide_layout = ttk.Panedwindow(body,orient='horizontal')
        self._needs_sash_layout = False
        self.wide_layout.bind('<Configure>',self._wide_layout_ready)
        self.compact_layout = ttk.Notebook(body)
        left = ttk.Frame(body,padding=8)
        middle = ttk.Frame(body,padding=6)
        details_panel = ttk.Frame(body)
        self.detail_canvas = tk.Canvas(details_panel,highlightthickness=0,width=280,bg='#ffffff')
        detail_scroll = ttk.Scrollbar(details_panel,orient='vertical',command=self.detail_canvas.yview)
        details_panel.rowconfigure(0,weight=1)
        details_panel.columnconfigure(0,weight=1)
        self.detail_canvas.grid(row=0,column=0,sticky='nsew')
        detail_scroll.grid(row=0,column=1,sticky='ns')
        self.detail_canvas.configure(yscrollcommand=detail_scroll.set)
        right = ttk.Frame(self.detail_canvas,padding=10)
        self.detail_window = self.detail_canvas.create_window((0,0),window=right,anchor='nw')
        right.bind('<Configure>',lambda _:self.detail_canvas.configure(scrollregion=self.detail_canvas.bbox('all')))
        self.detail_canvas.bind('<Configure>',lambda e:self.detail_canvas.itemconfigure(self.detail_window,width=e.width))
        self.responsive_panels = (left,middle,details_panel)
        self._compact_mode = None
        body.bind('<Configure>',self._resize_layout)
        ttk.Label(left,text='KATEGORİLER',font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(4,10))
        category_area=ttk.Frame(left)
        category_area.pack(fill='both',expand=True)
        category_area.rowconfigure(0,weight=1)
        category_area.columnconfigure(0,weight=1)
        self.cat_list=tk.Listbox(category_area,exportselection=False,font=('Segoe UI',10),activestyle='none')
        self.cat_list.grid(row=0,column=0,sticky='nsew')
        category_scroll=ttk.Scrollbar(category_area,orient='vertical',command=self.cat_list.yview)
        category_scroll.grid(row=0,column=1,sticky='ns')
        self.cat_list.configure(yscrollcommand=category_scroll.set,bg='#ffffff',fg='#4a626e',
                                selectbackground='#e1efeb',selectforeground='#2d625b',
                                borderwidth=0,highlightthickness=0,selectborderwidth=0)
        self.cat_list.bind('<<ListboxSelect>>',self._select_category)
        ttk.Button(left,text='Kategorileri Düzenle',command=self.manage_categories).pack(fill='x',pady=10)
        ttk.Label(middle,text='KANAL LİSTESİ',font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(4,10))
        list_area=ttk.Frame(middle)
        list_area.pack(fill='both',expand=True)
        cols=('no','favorite','name','quality','group','confidence','reason','country','scope','satellite','frequency','encryption','cas')
        self.tree=ttk.Treeview(list_area,columns=cols,show='headings',selectmode='extended')
        self.tree.tag_configure('even',background='#ffffff')
        self.tree.tag_configure('odd',background='#f6f9fa')
        for key,title,width in [('no','No',45),('favorite','★',35),('name','Kanal',235),
                                 ('quality','Kalite',100),('group','Kategori',155),('confidence','Kategori Eşleşmesi',165),('reason','Eşleşme nedeni',190),('country','Ülke/Bölge',125),('scope','Yayın Kapsamı',135),
                                  ('satellite','Uydu',115),('frequency','Frekans MHz',115),
                                  ('encryption','Durum',100),('cas','Şifreleme Sistemi',160)]:
            self.tree.heading(key,text=title)
            self.tree.column(key,width=width,minwidth=40,stretch=key in ('name','group'))
        # Reserve a dedicated column so a wide table cannot hide the scrollbar.
        list_area.rowconfigure(0,weight=1)
        list_area.columnconfigure(0,weight=1)
        self.tree.grid(row=0,column=0,sticky='nsew')
        self.channel_vscroll=ttk.Scrollbar(list_area,orient='vertical',command=self.tree.yview)
        self.channel_vscroll.grid(row=0,column=1,sticky='ns')
        self.tree.configure(yscrollcommand=self.channel_vscroll.set)
        hscroll=ttk.Scrollbar(list_area,orient='horizontal',command=self.tree.xview)
        hscroll.grid(row=1,column=0,sticky='ew')
        self.tree.configure(xscrollcommand=hscroll.set)
        self.column_visibility={key: (self.show_satellite if key=='satellite' else self.show_frequency if key=='frequency' else tk.BooleanVar(value=True)) for key in cols}
        self.columns_menu=tk.Menu(self,tearoff=False)
        for key in cols:
            self.columns_menu.add_checkbutton(label=self.tree.heading(key,'text'),variable=self.column_visibility[key],command=self._toggle_columns)
        self.columns_menu.add_separator()
        self.columns_menu.add_command(label='Tüm sütunları göster',command=self._show_all_columns)
        columns_button=ttk.Menubutton(filterbar,text='Sütunlar ▾',menu=self.columns_menu)
        columns_button.pack(side='left',padx=5)
        self.tree.bind('<Button-3>',self._column_context_menu)
        self.tree.bind('<<TreeviewSelect>>',self._selection_changed)
        self.tree.bind('<Control-a>',self.select_all_channels)
        self.tree.bind('<Control-A>',self.select_all_channels)
        self.tree.bind('<ButtonPress-1>',self.drag_start,add='+')
        self.tree.bind('<ButtonRelease-1>',self.drag_end,add='+')
        self.tree.bind('<Double-1>',lambda _:self.edit())
        ttk.Label(middle,text='Ctrl/Shift: çoklu seçim • Sürükle: sırala',foreground='#7a8d98').pack(anchor='w',pady=(8,0))
        ttk.Label(right,text='KANAL AYRINTILARI',font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(4,12))
        self.logo_label=ttk.Label(right,text='Logo yok',anchor='center')
        self.logo_label.pack(fill='x',pady=(0,10),ipady=16)
        self.detail_name=tk.StringVar()
        self.detail_group=tk.StringVar()
        self.detail_logo=tk.StringVar()
        self.detail_id=tk.StringVar()
        self.detail_url=tk.StringVar()
        self.detail_quality=tk.StringVar(value='Kalite: —')
        self.detail_country=tk.StringVar(value='Belirlenmedi')
        self.detail_scope=tk.StringVar(value='Belirlenmedi')
        for heading,var in [('Kanal adı',self.detail_name),('Kategori',self.detail_group),
                            ('Kanal kimliği',self.detail_id),('Logo adresi (HTTPS)',self.detail_logo),
                            ('Yayın adresi',self.detail_url)]:
            ttk.Label(right,text=heading).pack(anchor='w',pady=(8,2))
            ttk.Entry(right,textvariable=var).pack(fill='x')
        ttk.Label(right,text='Ülke / Bölge (elle değiştirilebilir)').pack(anchor='w',pady=(7,2))
        self.country_entry=ttk.Combobox(right,textvariable=self.detail_country,values=REGION_OPTIONS[1:])
        self.country_entry.pack(fill='x')
        ttk.Label(right,text='Yayın kapsamı').pack(anchor='w',pady=(6,2))
        ttk.Combobox(right,textvariable=self.detail_scope,values=SCOPE_OPTIONS[1:],state='readonly').pack(fill='x')
        ttk.Label(right,textvariable=self.detail_quality,foreground='#687f8d').pack(anchor='w',pady=(12,8))
        self.detail_encryption=tk.StringVar(value='Şifreleme: —')
        ttk.Label(right,textvariable=self.detail_encryption,wraplength=245,foreground='#687f8d').pack(anchor='w',pady=(0,8))
        ttk.Label(right,text='UYDU VE FREKANS BİLGİLERİ',font=('Segoe UI',9,'bold')).pack(anchor='w',pady=(3,3))
        self.technical_text=tk.Text(right,height=9,width=26,wrap='word',font=('Segoe UI',9),state='disabled')
        self.technical_text.configure(bg='#f4f8f9',fg='#47616e',relief='flat',borderwidth=0,padx=8,pady=8)
        self.technical_text.pack(fill='x',pady=(0,8))
        self.detail_reason=tk.StringVar(value='Sınıflandırma: —')
        ttk.Label(right,textvariable=self.detail_reason,wraplength=245,foreground='#687f8d').pack(anchor='w',pady=(1,7))
        ttk.Button(right,text='Seçili Kanalı Kaydet',command=self.apply_detail,style='Primary.TButton').pack(fill='x',pady=(2,8))
        ttk.Button(right,text='Seçili Kategoriyi Doğrula ✓',command=self.verify_selected).pack(fill='x',pady=(0,5))
        ttk.Button(right,text='Seçilenleri Kategoriye Taşı',command=self.batch_group).pack(fill='x')
        ttk.Button(right,text='Seçilenlere Logo Eşleştir',command=self.match_selected_logos).pack(fill='x',pady=8)
        ttk.Label(right,text='Logo: PNG dosyaları önizlenir. SVG/JPG adresleri kaydedilir, önizlenmez.',
                  wraplength=220,foreground='#7a8d98').pack(anchor='w',pady=8)
        status_label=ttk.Label(self,textvariable=self.status,anchor='w',padding=6,wraplength=600)
        status_label.pack(fill='x')
        self.bind('<Configure>',lambda e:status_label.configure(wraplength=max(200,e.width-20)) if e.widget is self else None,add='+')
        self._refresh_categories()

    def _resize_toolbars(self, event):
        if event.widget is not self or not hasattr(self,'responsive_body'):
            return
        compact=event.width<900
        if compact==self._toolbar_compact:
            return
        if compact:
            for frame,label in zip(self.toolbar_frames,('Dosya ve İşlemler','Arama ve Sıralama','Filtreler')):
                frame.pack_forget()
                self.toolbar_tabs.add(frame,text=label)
                frame._schedule_flow()
            self.toolbar_tabs.pack(fill='x',before=self.responsive_body)
        else:
            for frame in list(self.toolbar_tabs.tabs()): self.toolbar_tabs.forget(frame)
            self.toolbar_tabs.pack_forget()
            for frame in self.toolbar_frames:
                frame.pack(fill='x',before=self.responsive_body)
                frame._schedule_flow()
        self._toolbar_compact=compact

    def _resize_layout(self, event):
        compact = event.width < 1100
        if compact == self._compact_mode:
            return
        left, middle, details = self.responsive_panels
        if compact:
            for panel in list(self.wide_layout.panes()):
                self.wide_layout.forget(panel)
            self.wide_layout.pack_forget()
            for panel, title in ((middle,'Kanal Listesi'),(left,'Kategoriler'),(details,'Kanal Ayrıntıları')):
                self.compact_layout.add(panel,text=title)
            self.compact_layout.pack(fill='both',expand=True)
            self.compact_layout.select(middle)
        else:
            for panel in list(self.compact_layout.tabs()):
                self.compact_layout.forget(panel)
            self.compact_layout.pack_forget()
            for panel, weight in ((left,1),(middle,5),(details,2)):
                self.wide_layout.add(panel,weight=weight)
            self._needs_sash_layout = True
            self.wide_layout.pack(fill='both',expand=True)
        self._compact_mode = compact

    def _wide_layout_ready(self, event):
        if self._needs_sash_layout and event.width > 1000:
            self._needs_sash_layout = False
            self._set_initial_sashes()

    def _set_initial_sashes(self):
        width=self.responsive_body.winfo_width()
        if not self._compact_mode:
            self.wide_layout.sashpos(0,180)
            self.wide_layout.sashpos(1,max(500,width-310))

    def _load_catalog(self):
        try:
            if LOGO_CATALOG.exists():
                items=json.loads(LOGO_CATALOG.read_text(encoding='utf-8'))
                if isinstance(items,list):
                    self.catalog=items
        except (OSError,ValueError):
            self.catalog=[]

    def _auto_logo_check(self):
        try:
            state=json.loads(LOGO_STATE.read_text(encoding='utf-8')) if LOGO_STATE.exists() else {}
            if time.time()-float(state.get('checked',0)) >= WEEK_SECONDS:
                self.update_catalog(silent=True)
        except (OSError,ValueError,TypeError):
            self.update_catalog(silent=True)

    def update_catalog(self,silent=False):
        if self.logo_busy:
            return
        self.logo_busy=True
        self.status.set('Logo kataloğu kontrol ediliyor...')
        def run():
            try:
                req=Request(LOGO_SOURCE,headers={'User-Agent':'TVKanalDuzenleyici/0.4'})
                with urlopen(req,timeout=18) as res:
                    data=res.read(20_000_001)
                if len(data)>20_000_000:
                    raise ValueError('Logo kataloğu çok büyük.')
                entries=json.loads(data.decode('utf-8'))
                if not isinstance(entries,list) or not entries:
                    raise ValueError('Geçersiz logo kataloğu.')
                LOGO_DIR.mkdir(parents=True,exist_ok=True)
                temp=LOGO_CATALOG.with_suffix('.part')
                temp.write_bytes(data)
                os.replace(temp,LOGO_CATALOG)
                LOGO_STATE.write_text(json.dumps({'checked':time.time()}),encoding='utf-8')
                self.logo_jobs.put(('catalog',entries,silent))
            except Exception as ex:
                self.logo_jobs.put(('error',str(ex),silent))
        threading.Thread(target=run,daemon=True).start()

    def _poll_logo_jobs(self):
        while True:
            try: kind,value,silent=self.logo_jobs.get_nowait()
            except queue.Empty: break
            if kind=='catalog':
                self.catalog=value
                self.logo_busy=False
                self.status.set(f'Logo kataloğu güncellendi: {len(value)} kayıt. Eşleştirme kullanıcı isteğiyle uygulanır.')
                if not silent:
                    messagebox.showinfo('Logo kataloğu','Güncellendi. Kanal logolarını eşleştirmek için sağdaki düğmeyi kullanın.')
            elif kind=='image':
                self._show_logo_image(value)
            elif kind=='error':
                self.logo_busy=False
                self.status.set('Logo güncellemesi başarısız; mevcut katalog korunuyor.')
                if not silent:
                    messagebox.showwarning('Logo güncellenemedi',value)
        self.after(400,self._poll_logo_jobs)

    def _refresh_categories(self):
        self.cat_list.delete(0,'end')
        self.cat_list.insert('end','📺 Tüm Kanallar')
        self.cat_list.insert('end','★ Favoriler')
        for cat in self.categories:
            count=sum(c.group==cat for c in self.channels)
            self.cat_list.insert('end',f'{cat}  ({count})')
        self.cat_list.selection_set(0)

    def _select_category(self,_=None):
        sel=self.cat_list.curselection()
        if not sel:return
        i=sel[0]
        self.filter_group=None if i==0 else '__favorites__' if i==1 else self.categories[i-2]
        self.refresh(update_categories=False)
        if self._compact_mode:
            self.compact_layout.select(self.responsive_panels[1])

    def _toggle_columns(self):
        visible=[key for key in self.tree['columns'] if self.column_visibility[key].get()]
        # Keep at least one identifying column available.
        if not visible:
            self.column_visibility['name'].set(True)
            visible=['name']
        self.tree.configure(displaycolumns=visible)

    def _show_all_columns(self):
        for variable in self.column_visibility.values():
            variable.set(True)
        self._toggle_columns()

    def _column_context_menu(self, event):
        if self.tree.identify_region(event.x,event.y) != 'heading':
            return
        try:
            self.columns_menu.tk_popup(event.x_root,event.y_root)
        finally:
            self.columns_menu.grab_release()

    def _update_cas_options(self):
        options={'Tümü'}
        for c in self.channels:
            state, cas=encryption_info(c)
            if state=='Şifreli':
                options.add(cas)
                # allow filtering a named CA system from multi-CA records
                options.update(x.strip() for x in re.split(r'[,;/+]',cas) if x.strip())
        ordered=['Tümü']+sorted(options-{'Tümü'},key=str.casefold)
        self.cas_box.configure(values=ordered)
        self.cas_box.sync()

    def refresh(self,update_categories=True):
        previous=self.tree.selection()
        previous_view=self.tree.yview()[0]
        visible_order=0
        self.tree.delete(*self.tree.get_children())
        term=self.search.get().casefold()
        for i,c in enumerate(self.channels):
            if self.filter_group=='__favorites__' and not c.favorite:continue
            if self.filter_group not in (None,'__favorites__') and c.group!=self.filter_group:continue
            suggested,reason,confidence=classification_state(c,self.categories,self.category_overrides,self.verified_channels)
            if not self.review_filter.accepts(confidence):continue
            if term and term not in (' '.join([c.name,c.group,c.tvg_id,satellite_display(c),field_value(c,'frequency_mhz')])).casefold():continue
            state,cas=encryption_info(c)
            if not self.encryption_filter.accepts(state):continue
            if not self.cas_filter.accepts_any([cas]+[v.strip() for v in re.split(r'[,;/+]',cas)]):continue
            q,source=format_quality(c)
            if not self.quality_filter.accepts(q):continue
            country,_=country_info(c,self.country_overrides)
            if not self.country_filter.accepts(country):continue
            scope,_=scope_info(c,self.scope_overrides)
            if not self.scope_filter.accepts(scope):continue
            short='?' if source=='Ölçülmedi' else '≈' if source=='İsimden tahmin' else ''
            self.tree.insert('','end',iid=str(i),tags=('odd' if visible_order%2 else 'even',),values=(i+1,'★' if c.favorite else '',c.name,short+q,c.group,confidence,reason,country,scope,
                 satellite_display(c),field_value(c,'frequency_mhz') or '—',state,cas))
            visible_order+=1
        self.tree.yview_moveto(previous_view)
        if update_categories:
            self._refresh_categories()
            if self.filter_group=='__favorites__':idx=1
            elif self.filter_group in self.categories:idx=self.categories.index(self.filter_group)+2
            else:idx=0
            self.cat_list.selection_clear(0,'end')
            self.cat_list.selection_set(idx)
        for iid in previous:
            if self.tree.exists(iid):self.tree.selection_add(iid)
        self.status.set(f'{len(self.channels)} kanal | Görüntülenen: {len(self.tree.get_children())} | {self.path or "Örnek liste"}' + (' | Kaydedilmemiş değişiklik' if self.dirty else ''))

    def select_all_channels(self,event=None):
        visible=self.tree.get_children()
        if visible:
            self.tree.selection_set(visible)
            self.tree.focus(visible[0])
        self.tree.focus_set()
        self._selection_changed()
        return 'break'

    def clear_channel_selection(self):
        self.tree.selection_remove(self.tree.selection())
        self._selection_changed()

    def _selection_changed(self,event=None):
        self.selection_count.set(f'{len(self.tree.selection())} kanal seçili')
        self.show_detail()

    def selected_indices(self):
        return sorted(int(i) for i in self.tree.selection())

    def selected(self):
        indices=self.selected_indices()
        return indices[0] if indices else None

    def show_detail(self):
        i=self.selected()
        if i is None:return
        c=self.channels[i]
        self.detail_name.set(c.name)
        self.detail_group.set(c.group)
        self.detail_id.set(c.tvg_id)
        self.detail_logo.set(c.logo)
        self.detail_url.set(c.url)
        q,source=format_quality(c)
        self.detail_quality.set(f'Kalite: {q} — {source}')
        self.detail_country.set(country_info(c,self.country_overrides)[0])
        self.detail_scope.set(scope_info(c,self.scope_overrides)[0])
        _suggested,_reason,_conf=classification_state(c,self.categories,self.category_overrides,self.verified_channels)
        self.detail_reason.set(f'Kategori Eşleşmesi: {_conf} | Neden: {_reason}')
        state,cas=encryption_info(c)
        self.detail_encryption.set(f'Şifre: {state} | Sistem: {cas}')
        self.technical_text.configure(state='normal')
        self.technical_text.delete('1.0','end')
        self.technical_text.insert('1.0',technical_info(c))
        self.technical_text.configure(state='disabled')
        self.logo_label.configure(image='',text='Logo yok')
        self.logo_label.image=None
        if not c.logo:return
        cached=logo_cache_file(c.logo)
        if cached.exists():
            self._show_logo_image((i,str(cached)))
        elif safe_logo_url(c.logo):
            def worker():
                try:
                    p=download_logo_png(c.logo)
                    if p:self.logo_jobs.put(('image',(i,str(p)),True))
                except Exception:
                    pass
            threading.Thread(target=worker,daemon=True).start()

    def _show_logo_image(self,data):
        i,path=data
        if self.selected()!=i:return
        try:
            picture=tk.PhotoImage(file=path)
            size=max(picture.width()/220,picture.height()/110,1)
            if size>1:picture=picture.subsample(max(1,int(size+0.99)))
            self.logo_label.configure(image=picture,text='')
            self.logo_label.image=picture
        except tk.TclError:
            self.logo_label.configure(image='',text='Logo önizlenemedi')

    def apply_detail(self):
        i=self.selected()
        if i is None:return
        name=self.detail_name.get().strip()
        if not name:
            messagebox.showwarning('Geçersiz','Kanal adı boş olamaz.');return
        c=self.channels[i]
        c.name=name;c.group=self.detail_group.get().strip();c.tvg_id=self.detail_id.get().strip()
        c.logo=self.detail_logo.get().strip();c.url=self.detail_url.get().strip()
        self.category_overrides[category_override_key(c)]=c.group
        # Kategori değiştirildiğinde önceki onay geçersizleşir; tekrar onay istenir.
        old=self.verified_channels.get(verification_key(c))
        if isinstance(old,dict) and old.get('category')!=c.group:
            self.verified_channels.pop(verification_key(c),None)
            save_verified(self.verified_channels)
        country=self.detail_country.get().strip() or 'Belirlenmedi'
        c.attrs['country']=country
        self.country_overrides[category_override_key(c)]=country
        write_country_overrides(self.country_overrides)
        scope=self.detail_scope.get().strip() or 'Belirlenmedi'
        c.attrs['broadcast_scope']=scope
        self.scope_overrides[category_override_key(c)]=scope
        SCOPE_OVERRIDES_PATH.parent.mkdir(parents=True,exist_ok=True)
        SCOPE_OVERRIDES_PATH.write_text(json.dumps(self.scope_overrides,ensure_ascii=False,indent=2),encoding='utf-8')
        write_overrides(self.category_overrides)
        self.dirty=True
        self.refresh()
        self.tree.selection_set(str(i))
        self.show_detail()

    def batch_group(self):
        indices=self.selected_indices()
        if not indices:return
        group=simpledialog.askstring('Toplu kategori değişikliği','Kategori adı:',initialvalue=self.channels[indices[0]].group,parent=self)
        if group is None:return
        for i in indices:
            self.channels[i].group=group.strip()
            self.category_overrides[category_override_key(self.channels[i])]=group.strip()
            key=verification_key(self.channels[i])
            old=self.verified_channels.get(key)
            if isinstance(old,dict) and old.get('category')!=group.strip():self.verified_channels.pop(key,None)
        write_overrides(self.category_overrides)
        save_verified(self.verified_channels)
        self.dirty=True;self.refresh()

    def verify_selected(self):
        indices=self.selected_indices()
        if not indices:
            messagebox.showinfo('Doğrulama','Önce doğrulamak istediğiniz kanalları seçin.');return
        groups={self.channels[i].group for i in indices}
        if not messagebox.askyesno('Kategori doğrulama',
                f'{len(indices)} seçili kayıt için mevcut kategoriler onaylanacak.\n'
                f'Gruplar: {", ".join(sorted(groups))}\n\n'
                'Sadece doğru kategorileri seçtiğinizden emin olun. Devam?'):
            return
        for i in indices:
            c=self.channels[i]
            key=verification_key(c)
            self.verified_channels[key]={'category':c.group,'name':c.name}
            self.category_overrides[category_override_key(c)]=c.group
        try:
            save_verified(self.verified_channels)
            write_overrides(self.category_overrides)
        except OSError as ex:
            messagebox.showerror('Onay kaydedilemedi',str(ex));return
        self.refresh()
        messagebox.showinfo('Doğrulandı',f'{len(indices)} kaydın kategori onayı saklandı.')

    def match_selected_logos(self):
        indices=self.selected_indices()
        if not indices:
            messagebox.showinfo('Seçim gerekli','Önce kanal seçin.');return
        if not self.catalog:
            messagebox.showinfo('Logo kataloğu','Henüz katalog yok. Önce Logoları Güncelle düğmesini kullanın.');return
        matches=[(i,logo_match(self.channels[i],self.catalog)) for i in indices]
        matches=[(i,url) for i,url in matches if url and url!=self.channels[i].logo]
        if not matches:
            messagebox.showinfo('Eşleşme yok','Seçim içinde kesin tvg-id eşleşmesi bulunamadı.');return
        if not messagebox.askyesno('Logo eşleştirme',f'{len(matches)} kanal için logo eşleşti. Logo adreslerini uygula?'):
            return
        for i,url in matches:self.channels[i].logo=url
        self.dirty=True;self.refresh();self.show_detail()

    def _replace_warning(self):
        if not self.dirty:return True
        return messagebox.askyesno('Kaydedilmemiş değişiklik','Çalışma listesinde kaydedilmemiş değişiklikler var. Devam edilirse kaybolacak. Devam?')

    def show_supported_formats(self):
        messagebox.showinfo('Desteklenen biçimler — v0.5.5',
            'M3U/M3U8, uygulama JSON/CSV, VDR channels.conf\n'
            'Dreamstar: lamedb v4 içeren TAR ve bağımsız lamedb v4\n'
            'Samsung: seçili Tizen DVB ZIP/SQLite şeması (SCM değil)\n'
            'LG: seçili GlobalClone XML ve JSON içeren TLL (ikili TLL değil)\n'
            'TCL/Thomson: DtvData.db ve bunu içeren TAR\n'
            'Hisense: svl tablolu channel.db (servicelist.db/BIN değil)\n'
            'Sony: sdb.xml FormateVer 1.1.0 dizi yapısı\n'
            'Sharp ve bazı Hisense/Grundig: Channel Name başlıklı CSV\n\n'
            'Destek marka geneli için değil, dosya şeması içindir.\n'
            'Yalnızca içe aktarma; cihaza geri yazma yoktur.\n'
            'Bazı isim kodlamaları ve teknik/favori alanları kısmi olabilir.')

    def _register_file_drop(self, widget):
        # Register child controls too, including the table, without changing row dragging.
        widget.drop_target_register(DND_FILES)
        widget.dnd_bind('<<Drop>>', self._drop_file)
        for child in widget.winfo_children():
            self._register_file_drop(child)

    def _drop_file(self, event):
        try:
            paths = self.tk.splitlist(event.data)
        except tk.TclError:
            return REFUSE_DROP
        if len(paths) != 1:
            messagebox.showinfo('Tek dosya bırakın', 'Lütfen bir seferde tek kanal listesi dosyası bırakın.')
            return REFUSE_DROP
        # Open after the native drop transaction ends so dialogs remain usable.
        self.after_idle(lambda: self._open_path(paths[0]))
        return COPY

    def open_file(self):
        path=filedialog.askopenfilename(filetypes=[('Kanal listeleri','*.m3u *.m3u8 *.csv *.json *.tar *.db *.dat *.zip *.scm *.tll *.xml *.conf *.bin *.sdx *.dbm'),('Tüm dosyalar','*.*')])
        if path:
            self._open_path(path)

    def _open_path(self, path):
        if not self._replace_warning():return
        try:
            kind=detect_file_format(path)
            new=load_file(path)
        except Exception as exc:
            messagebox.showerror('Dosya açılamadı',str(exc));return
        self.channels,self.path=new,path;self.dirty=False;self.filter_group=None;self.reset_filters(refresh=False);self._update_cas_options();self.refresh()
        self.tree.focus_set()
        self.status.set(f'{len(new)} kanal açıldı • {Path(path).name} • Başka bir listeyi pencereye sürükleyebilirsiniz.')
        if kind == 'device' and new:
            family=new[0].attrs.get('source_format','Cihaz listesi')
            messagebox.showinfo('Cihaz listesi açıldı', f'{len(new)} kayıt açıldı. Biçim: {family}\nKaynak dosya değiştirilmedi. Cihaza geri yazma desteklenmiyor; çalışma kopyasını JSON/CSV olarak kaydedebilirsiniz.')
        if kind == 'lamedb':
            messagebox.showinfo('Dreamstar içe aktarma', 'Yalnızca lamedb kayıtları açıldı. live_prog henüz çözümlenmedi; favori durumu bilinmiyor. JSON veya CSV olarak kaydedebilirsiniz.')

    def load_demo(self):
        if not self._replace_warning():return
        self.channels=[Channel('TRT 1 HD','https://example.invalid/trt1','TRT1.tr','Ulusal Kanallar'),
                       Channel('Kanal D HD','https://example.invalid/kanald','KanalD.tr','Ulusal Kanallar'),
                       Channel('TRT Spor','https://example.invalid/trtspor','TRTSpor.tr','Spor Kanalları'),
                       Channel('TRT Çocuk SD','https://example.invalid/cocuk','TRTCocuk.tr','Çocuk Kanalları'),
                       Channel('TRT Müzik','https://example.invalid/muzik','TRTMuzik.tr','Müzik Kanalları')]
        self.path=None;self.dirty=False;self.filter_group=None;self.reset_filters(refresh=False);self._update_cas_options();self.refresh()

    def export(self):
        if not self.channels:messagebox.showinfo('Liste boş','Önce kanal listesi açın.');return
        path=filedialog.asksaveasfilename(defaultextension='.m3u',filetypes=[('M3U','*.m3u'),('M3U8','*.m3u8'),('JSON','*.json'),('CSV','*.csv')])
        if not path:return
        try:save_file(path,self.channels)
        except Exception as exc:messagebox.showerror('Kaydetme başarısız',str(exc));return
        self.path=path;self.dirty=False;self.refresh()
        messagebox.showinfo('Kaydedildi','Liste kaydedildi. Var olan hedefler için zaman damgalı yedek oluşturulur.')

    def move(self,delta):
        indices=self.selected_indices()
        if not indices:return
        # Preserve relative order of all selected channels.
        if delta<0:
            for i in indices:
                if i>0 and i-1 not in indices:
                    self.channels[i-1],self.channels[i]=self.channels[i],self.channels[i-1]
            targets=[max(0,i-1) for i in indices]
        else:
            for i in reversed(indices):
                if i+1<len(self.channels) and i+1 not in indices:
                    self.channels[i+1],self.channels[i]=self.channels[i],self.channels[i+1]
            targets=[min(len(self.channels)-1,i+1) for i in indices]
        self.dirty=True;self.refresh()
        self.tree.selection_set([str(i) for i in targets if self.tree.exists(str(i))])

    def drag_start(self,event):
        self._drag_start_row=self.tree.identify_row(event.y)
        self._drag_snapshot=tuple(self.tree.selection())

    def drag_end(self,event):
        start=getattr(self,'_drag_start_row','')
        dest=self.tree.identify_row(event.y)
        if not start or not dest or start==dest:return
        indices=sorted(int(x) for x in (self._drag_snapshot if start in self._drag_snapshot else (start,)))
        if not indices:return
        target=int(dest)
        picked=[self.channels[i] for i in indices]
        rest=[c for i,c in enumerate(self.channels) if i not in set(indices)]
        insert=target-sum(i<target for i in indices)
        insert=max(0,min(insert,len(rest)))
        self.channels=rest[:insert]+picked+rest[insert:]
        self.dirty=True;self.refresh()
        self.tree.selection_set([str(i) for i in range(insert,insert+len(picked)) if self.tree.exists(str(i))])

    def toggle_favorite(self):
        indices=self.selected_indices()
        if not indices:return
        desired=not all(self.channels[i].favorite for i in indices)
        for i in indices:self.channels[i].favorite=desired
        self.dirty=True;self.refresh()

    def edit(self):
        i=self.selected()
        if i is not None:self.show_detail()

    def import_new(self):
        if not self.channels:messagebox.showinfo('Eski liste gerekli','Önce mevcut kanal listenizi açın.');return
        path=filedialog.askopenfilename(title='Yeni taranmış listeyi seçin',filetypes=[('Listeler','*.m3u *.m3u8 *.csv *.json *.tar')])
        if not path:return
        try:
            fresh=load_file(path)
            merged,added,missing,changed,ambiguous=compare(self.channels,fresh)
        except Exception as exc:messagebox.showerror('Karşılaştırılamadı',str(exc));return
        result=(f'Yeni kanal: {len(added)}\nYeni listede bulunamayan: {len(missing)}\n'
                f'Yayın adresi/logosu değişen: {len(changed)}\nBelirsiz kimlik: {len(ambiguous)}\n\n'
                'Eski sıralama ve favoriler korunur. Yeni kanallar sona eklenir.\n'
                'Bulunamayan kanallar silinmez.\n\n')
        if ambiguous:
            messagebox.showwarning('Manuel inceleme gerekli',result+'Çakışan kimlikler var; işlem durduruldu.\n'+'\n'.join(ambiguous[:15]));return
        if messagebox.askyesno('Birleştirme önizlemesi',result+'Çalışma listesine uygula? (Dosyaya kaydetmez)'):
            self.channels=merged;self.dirty=True;self._update_cas_options();self.refresh()

    def reset_filters(self, refresh=True):
        self.encryption_filter.set('Tümü')
        self.cas_filter.set('Tümü')
        self.quality_filter.set('Tümü')
        self.country_filter.set('Tümü')
        self.review_filter.set('Tümü')
        self.scope_filter.set('Tümü')
        for widget in self.filter_widgets: widget.sync()
        self.search.set('')
        self.filter_group=None
        if refresh:self.refresh()

    def sort_quality(self):
        if not self.channels:return
        order={'8K':0,'4K':1,'FHD':2,'HD':3,'SD':4,'Radyo':5,'Bilinmiyor':6}
        if not messagebox.askyesno('Kaliteye göre sırala',
                'Kanallar kategoriler içinde 8K → 4K → FHD → HD → SD → Radyo sırasına dizilecek. Bu işlem mevcut sıralamayı değiştirir. Devam?'):
            return
        cats={cat:i for i,cat in enumerate(self.categories)}
        self.channels.sort(key=lambda c:(cats.get(c.group,len(cats)),order.get(format_quality(c)[0],7)))
        self.dirty=True;self.refresh()

    def auto_group(self):
        if not self.channels:return
        suggestions=[(c,*classification_state(c,self.categories,self.category_overrides,self.verified_channels)[:2]) for c in self.channels]
        changes=[(c,g,why) for c,g,why in suggestions if c.group!=g]
        from collections import Counter
        summary=Counter(reason for _,_,reason in suggestions)
        desc='\n'.join(f'{reason}: {count}' for reason,count in summary.most_common())
        if not messagebox.askyesno('Akıllı gruplandırma önizlemesi',
                f'{len(changes)} kanalın kategorisi değişecek.\n\n{desc}\n\n'
                'Tanınmayanlar İncelenecek grubuna taşınır; elle seçtiğiniz gruplar korunur.\n'
                'Ülke/bölge ayrı tutulur ve dosyaya ancak kaydederseniz yazılır.\n'
                 'Bu işlem sadece bellekte uygulanır. Devam?'):
            return
        for c,g,_ in changes:c.group=g
        self.dirty=True;self.refresh()

    def classification_report(self):
        if not self.channels:
            messagebox.showinfo('Rapor', 'Önce kanal listesi açın.')
            return
        from collections import Counter
        rows=[]
        for c in self.channels:
            suggested, why, confidence=classification_state(c,self.categories,self.category_overrides,self.verified_channels)
            country,country_source=country_info(c,self.country_overrides)
            scope,scope_source=scope_info(c,self.scope_overrides)
            confidence={'Onaylı':'Kullanıcı onaylı','Sözlük':'Sözlük eşleşmesi','Biçim':'Biçim bilgisi'}.get(confidence,'İnceleme gerekli')
            rows.append({'Kanal': c.name, 'Mevcut kategori':c.group,
                'Önerilen kategori':suggested,'Eşleşme nedeni':why,
                'Kategori Eşleşmesi':confidence,'Ülke/Bölge':country,'Ülke kaynağı':country_source,'Yayın kapsamı':scope,'Kapsam kaynağı':scope_source,
                'Şehir':local_city_info(c)[0], 'Şehir kaynağı':local_city_info(c)[1], 'Uydu':satellite_display(c),'Frekans MHz':field_value(c,'frequency_mhz')})
        summary=Counter(r['Eşleşme nedeni'] for r in rows)
        summary_text='\n'.join(f'{k}: {v}' for k,v in summary.most_common())
        if not messagebox.askyesno('Sınıflandırma raporu',
               f'{len(rows)} yayın incelendi.\n\n{summary_text}\n\nCSV raporu kaydedilsin mi?'):
            return
        output=filedialog.asksaveasfilename(title='Sınıflandırma raporunu kaydet',
                defaultextension='.csv',filetypes=[('CSV','*.csv')],
                initialfile='kanal_siniflandirma_raporu_v046.csv')
        if not output:return
        import io
        buf=io.StringIO(newline='')
        writer=csv.DictWriter(buf,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)
        target=Path(output)
        if target.exists():
            if not messagebox.askyesno('Dosya mevcut', 'Mevcut raporun üzerine yazılsın mı?'):
                return
        fd,tmp=tempfile.mkstemp(dir=target.parent,suffix='.part')
        try:
            with os.fdopen(fd,'wb') as f:
                f.write(buf.getvalue().encode('utf-8-sig'))
                f.flush();os.fsync(f.fileno())
            os.replace(tmp,target)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
        messagebox.showinfo('Rapor kaydedildi',str(target))

    def sort_categories(self):
        if not self.channels:return
        rank={name:i for i,name in enumerate(self.categories)}
        if not messagebox.askyesno('Şablona göre sırala','Kanallar kategori sırasına göre gruplanacak. Mevcut kategori içi sıra korunur. Devam?'):
            return
        self.channels.sort(key=lambda c:rank.get(c.group,len(rank)))
        self.dirty=True;self.refresh()

    def manage_categories(self):
        win=tk.Toplevel(self)
        win.title('Kategori Şablonu — v0.4.4')
        win.geometry('540x470');win.transient(self);win.grab_set()
        panel=ttk.Frame(win,padding=14);panel.pack(fill='both',expand=True)
        ttk.Label(panel,text='Varsayılan kategori sırası',font=('Segoe UI',10,'bold')).pack(anchor='w')
        ttk.Label(panel,text='Kategori silmek kanalı silmez. Şablon sonraki açılışlarda saklanır.',wraplength=500).pack(anchor='w',pady=(5,10))
        lb=tk.Listbox(panel,height=15,exportselection=False);lb.pack(fill='both',expand=True)
        cats=list(self.categories)
        def redraw(at=None):
            lb.delete(0,'end')
            for item in cats:lb.insert('end',item)
            if at is not None and cats:lb.selection_set(min(max(at,0),len(cats)-1))
        redraw(0)
        def current():
            sel=lb.curselection()
            return sel[0] if sel else None
        def move(step):
            i=current()
            if i is None or not 0<=i+step<len(cats):return
            cats[i],cats[i+step]=cats[i+step],cats[i];redraw(i+step)
        def add():
            val=simpledialog.askstring('Kategori ekle','Yeni kategori adı:',parent=win)
            if val and val.strip() and val.strip() not in cats:cats.append(val.strip());redraw(len(cats)-1)
        def rename():
            i=current()
            if i is None:return
            val=simpledialog.askstring('Ad değiştir','Kategori adı:',initialvalue=cats[i],parent=win)
            if val and val.strip() and (val.strip()==cats[i] or val.strip() not in cats):cats[i]=val.strip();redraw(i)
        def remove():
            i=current()
            if i is None or len(cats)==1:return
            cats.pop(i);redraw(i)
        actions=ttk.Frame(panel);actions.pack(fill='x',pady=9)
        for label,fn in [('Ekle',add),('Adlandır',rename),('Sil',remove),('↑',lambda:move(-1)),('↓',lambda:move(1))]:
            ttk.Button(actions,text=label,command=fn).pack(side='left',padx=2)
        def save():
            try:write_categories(cats)
            except Exception as ex:messagebox.showerror('Kaydedilemedi',str(ex),parent=win);return
            self.categories=list(cats);self.filter_group=None;win.destroy();self.refresh()
            messagebox.showinfo('Kaydedildi','Kategori şablonu kalıcı olarak saklandı.')
        ttk.Button(panel,text='Varsayılan Şablonu Kaydet',command=save).pack(fill='x')

    def close_app(self):
        if not self._replace_warning():return False
        self.destroy()
        return True


if __name__=='__main__':
    app=App()
    from update_ui import install_tk
    from update_config import CONFIG
    import release_updater
    import sys
    app.update_button=install_tk(app,CONFIG,release_updater,close_for_update=app.close_app,auto_check=getattr(sys,'frozen',False))
    if '--smoke-test' in sys.argv:
        report=Path(sys.argv[sys.argv.index('--smoke-test')+1])
        app.withdraw();app.update_idletasks()
        report.write_text(json.dumps(dict(version=CONFIG['version'],channels=len(app.channels),updater=bool(app.update_button.winfo_exists()))),encoding='utf-8')
        app.destroy()
    else:
        app.mainloop()
