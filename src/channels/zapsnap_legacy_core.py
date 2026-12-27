"""Tk-independent channel models, file codecs and classification logic for Qt.

Extracted from the legacy ZapSnap entrypoint without behavioral changes.
The old UI is left unchanged during the transition.
"""
"""TV Kanal Düzenleyici v0.4.6 — güvenli kanal düzenleme prototipi."""
import csv
import json
import os
import re
import shutil
import tempfile
import tarfile
from dataclasses import dataclass, asdict, field
from copy import deepcopy
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import threading
import queue
import time
import hashlib

from src.updates.update_config import CONFIG
from src.favorites.zapsnap_favorites import available_groups, groups_for, edit_membership, rename_group
from src.ui.zapsnap_workspace import sidebar_entries, visible_in_view, sort_named_favorites
from src.favorites.zapsnap_merge import plan_merge, resolve_merge
from src.recovery.zapsnap_history import EditHistory
from src.recovery.zapsnap_unified_history import UnifiedHistory
from src.storage.zapsnap_preferences import PreferenceStore
from src.channels.zapsnap_analysis import duplicate_candidates, list_changes
from src.channels.zapsnap_channel_tools import parse_search, matches_query, bulk_preview, sort_preview
from src.recovery import zapsnap_recovery
from src.storage import zapsnap_data_migration
from src.ui.zapsnap_columns import COLUMNS, display_columns, shift_column
from src.ui.zapsnap_layout import initial_geometry, table_row_height
from src.favorites.zapsnap_favorites import validate_name
APP_TITLE = 'ZapSnap • TV Kanal Düzenleyici v'+CONFIG['version']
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
    from src.devices.panasonic_svl import MAGIC as PANASONIC_MAGIC
    if head.startswith((PANASONIC_MAGIC, b'PK', b'SQLite format 3\0')) or tarfile.is_tarfile(p):
        return 'device'
    try:
        text = head.decode('utf-8-sig', errors='replace').lstrip()
    except UnicodeError:
        text = ''
    if text.startswith('#EXTM3U'):
        return 'm3u'
    from src.devices.zapsnap_schema_probe import enigma_version
    if enigma_version(head) is not None:
        return 'lamedb'
    from src.devices.satcodx import json_matches
    from src.devices.chmax import matches as chmax_matches
    from src.devices.dvbviewer_ini import matches as dvbviewer_matches
    if json_matches(head) or chmax_matches(head) or dvbviewer_matches(head):
        return 'device'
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
        from src.devices.device_import import load_device_file
        rows, _ = load_device_file(p)
        return [Channel(**row) for row in rows]
    if kind == 'lamedb':
        from src.devices.dreamstar_import import parse_enigma_lamedb
        return [Channel(**row) for row in parse_enigma_lamedb(p.read_bytes())[0]]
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
        # Before touching an existing target, verify the staged bytes and
        # decode the staged file with the same importer used by the app.
        if tmp.read_bytes() != content:
            raise ValueError('Geçici çıktı doğrulanamadı.')
        decoded = load_file(tmp)
        if suffix in ('.m3u', '.m3u8'):
            project = lambda c: (c.name, c.url, c.tvg_id, c.group, c.logo)
        else:
            project = lambda c: asdict(c)
        if [project(c) for c in decoded] != [project(c) for c in channels]:
            raise ValueError('Dışa aktarma yeniden okuma doğrulamasından geçmedi.')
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
CONFIG_PATH = Path.home() / '.zapsnap' / 'kategori_sablonu.json'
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
    # Broadcaster lists and contacts: see docs/PROJE-REHBERI.md#kanal-siniflandirma.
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


LOGO_DIR = Path.home() / '.zapsnap' / 'logos'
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
    req = Request(url, headers={'User-Agent': 'ZapSnap/0.4'})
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
