from src.ui import zapsnap_theme
"""TV Kanal Düzenleyici v0.4.6 — güvenli kanal düzenleme prototipi."""
import csv
import sys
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
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from tkinterdnd2 import DND_FILES, COPY, REFUSE_DROP, TkinterDnD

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
from src.ui import zapsnap_ui_settings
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
        self.brand_icon = tk.PhotoImage(master=self, file=str(Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[1])) / 'assets' / 'zapsnap-48.png'))
        self.iconphoto(True, self.brand_icon)
        window=initial_geometry(self.winfo_screenwidth(),self.winfo_screenheight())
        self.geometry(f'{window[0]}x{window[1]}+{window[2]}+{window[3]}')
        self.minsize(min(640,window[0]),min(480,window[1]))
        self.channels = []
        self.edit_history = EditHistory(self.channels)
        self.analysis_baseline = []
        self._recovery_job = None
        self._recovery_error_shown = False
        self._recovery_preserved = False
        try:
            self.categories = read_categories()
        except Exception:
            self.categories = list(DEFAULT_CATEGORIES)
        self.path = None
        self.status = tk.StringVar(value='Kanal listesi dosyasını pencereye sürükleyin veya Aç düğmesini kullanın.')
        self.search = tk.StringVar()
        self._last_search_error = None
        self.search.trace_add('write', lambda *_: self.refresh())
        self.filter_group = None
        self.active_view = ('all', '')
        self.sidebar_entries = []
        self.encryption_filter = MultiSelection()
        self.quality_filter = MultiSelection()
        self.preference_store = PreferenceStore({
            'category': OVERRIDES_PATH, 'country': COUNTRY_OVERRIDES_PATH,
            'scope': SCOPE_OVERRIDES_PATH, 'verified': VERIFIED_PATH,
            'template': CONFIG_PATH,
        })
        try:
            self.preference_store.recover()
        except (OSError, ValueError) as exc:
            messagebox.showerror('Tercih kurtarma hatası',
                'Yarım kalmış tercih kaydı kurtarılamadı. Kaydı değiştirmeden uygulama kapatılıyor.\n' + str(exc))
            self.destroy()
            raise RuntimeError('Tercih kurtarma güvenliği: ' + str(exc)) from exc
        # A legacy rollback can change the template after the first UI read.
        # Never initialize the unified timeline from a stale pre-recovery value.
        self.categories = read_categories()
        self.category_overrides = read_overrides()
        self.verified_channels = read_verified()
        self.review_filter = MultiSelection()
        self.country_overrides = read_country_overrides()
        self.scope_overrides = read_scope_overrides()
        self.preference_history = EditHistory(self._preference_snapshot())
        self.unified_history = UnifiedHistory(self.channels, self._preference_snapshot())
        self.scope_filter = MultiSelection()
        self.country_filter = MultiSelection()
        self.cas_filter = MultiSelection()
        self.show_satellite = tk.BooleanVar(value=True)
        self.show_frequency = tk.BooleanVar(value=True)
        self.dirty = False
        self.ui_settings_path = CONFIG_PATH.parent / 'ui_preferences.json'
        try:
            self.ui_settings = zapsnap_ui_settings.read(self.ui_settings_path)
        except (OSError, ValueError, json.JSONDecodeError):
            # Corrupt settings are left untouched; defaults apply in-memory.
            self.ui_settings = zapsnap_ui_settings.normalize({})
        self.images = {}
        self.logo_jobs = queue.Queue()
        self.logo_busy = False
        self.catalog = []
        self._load_catalog()
        self._make_ui()
        self._apply_theme()
        self.bind_all('<Control-z>', self.undo_unified_edit)
        self.bind_all('<Control-y>', self.redo_unified_edit)
        self._register_file_drop(self)
        self.protocol('WM_DELETE_WINDOW', self.close_app)
        self.after(400, self._poll_logo_jobs)
        self.after(1500, self._auto_logo_check)
        self.after_idle(self._offer_recovery)

    def _schedule_recovery(self):
        if self._recovery_preserved:
            if not self._recovery_error_shown:
                self._recovery_error_shown = True
                messagebox.showwarning('Kurtarma kaydı korunuyor',
                    'Önceki oturumu korumayı seçtiniz. Onu ezmemek için bu oturumun otomatik kurtarması kapalı. Çalışmanızı yeni dosyaya kaydedin.', parent=self)
            return
        if self._recovery_job is not None:
            self.after_cancel(self._recovery_job)
        self._recovery_job = self.after(1800, self._write_recovery)

    def _cancel_recovery_timer(self):
        if self._recovery_job is not None:
            self.after_cancel(self._recovery_job)
            self._recovery_job = None

    def _write_recovery(self):
        self._recovery_job = None
        if not self.dirty:
            return
        try:
            zapsnap_recovery.save_session(self.channels, source=self.path,
                history=self.unified_history.channel_only_recovery(),
                preferences_sha256=zapsnap_recovery.preference_fingerprint(self.preference_store.paths))
        except (OSError, ValueError, TypeError) as exc:
            if not self._recovery_error_shown:
                self._recovery_error_shown = True
                messagebox.showwarning('Otomatik kurtarma',
                    'Kurtarma kaydı oluşturulamadı. Çalışma listenizi elle kaydedin.\n' + str(exc), parent=self)

    def _clear_recovery(self):
        self._cancel_recovery_timer()
        if self._recovery_preserved:
            return
        try:
            zapsnap_recovery.discard_session()
        except (OSError, ValueError) as exc:
            messagebox.showwarning('Kurtarma dosyası', str(exc), parent=self)

    def _offer_recovery(self):
        try:
            session = zapsnap_recovery.load_session()
        except (OSError, ValueError, UnicodeError) as exc:
            messagebox.showwarning('Oturum kurtarma',
                'Eski kurtarma kaydı okunamadı; dosyaya dokunulmadı.\n' + str(exc), parent=self)
            return
        if session is None or not session['channels']:
            return
        source = session.get('source') or 'Kaydedilmemiş yeni çalışma'
        answer = messagebox.askyesnocancel('ZapSnap — Çalışmayı kurtar',
            f'{len(session["channels"])} kanallık kaydedilmemiş oturum bulundu.\n'
            f'Önceki kaynak: {source}\n\n'
            'Evet: Çalışmayı belleğe kurtar (özgün dosyaya yazmaz).\n'
            'Hayır: Kurtarma dosyasını sil.\n'
            'İptal: Kurtarma dosyasını koru ve boş aç.', parent=self)
        if answer is True:
            try:
                self.channels = [Channel(**row) for row in session['channels']]
                self.path = None  # Recovered data must always be saved explicitly.
                self.analysis_baseline = deepcopy(self.channels)
                self.edit_history.reset(self.channels)
                self.unified_history.reset(self.channels, self._preference_snapshot())
                if (session.get('history') is not None and
                        zapsnap_recovery.history_is_current(session, self.preference_store.paths)):
                    self.unified_history.restore_channel_only(
                        session['history'], self._preference_snapshot(), Channel)
                self.dirty = True
                self._update_cas_options()
                self.refresh()
                if session.get('history') is not None and not zapsnap_recovery.history_is_current(session, self.preference_store.paths):
                    messagebox.showwarning('Kurtarma geçmişi',
                        'Ayarlar değiştiği veya eski kurtarma kaydı olduğu için yalnızca kanallar kurtarıldı. Geri alma geçmişi sıfırlandı.', parent=self)
                self.status.set(f'{len(self.channels)} kanal kurtarıldı; Kaydet ile yeni dosyaya aktarın.')
            except (TypeError, ValueError) as exc:
                messagebox.showerror('Oturum kurtarılamadı', str(exc), parent=self)
        elif answer is False:
            self._clear_recovery()
        else:
            self._recovery_preserved = True

    def _record_channel_edit(self):
        if self.edit_history.record(self.channels):
            self.dirty = True
            self._schedule_recovery()
        self.unified_history.record(self.channels, self._preference_snapshot())
        self.refresh()

    def _apply_unified_history(self, backward):
        candidate = self.unified_history.candidate(backward)
        if candidate is None:
            self.status.set('Geri/ileri alınacak düzenleme bulunmuyor.')
            return False
        channels, preferences = candidate
        current = self._preference_snapshot()
        try:
            if preferences != current:
                self.preference_store.commit(preferences)
        except (OSError, ValueError) as exc:
            messagebox.showerror('Geri alma başarısız', str(exc), parent=self)
            return False
        # Do not mutate UI state or cursor until preference persistence succeeded.
        self.channels = channels
        self.category_overrides = deepcopy(preferences['category'])
        self.country_overrides = deepcopy(preferences['country'])
        self.scope_overrides = deepcopy(preferences['scope'])
        self.verified_channels = deepcopy(preferences['verified'])
        self.categories = list(preferences['template'])
        self.filter_group = None
        self.active_view = ('all', '')
        self.unified_history.accept(backward)
        self.edit_history.reset(self.channels)
        self.preference_history.reset(self._preference_snapshot())
        self.dirty = self.channels != self.analysis_baseline
        if self.dirty:
            self._schedule_recovery()
        else:
            self._clear_recovery()
        self._update_cas_options()
        self.refresh()
        self.status.set('İşlem geri alındı.' if backward else 'İşlem yeniden uygulandı.')
        return True

    def undo_unified_edit(self, event=None):
        if event is not None and event.widget.winfo_class() in ('Entry', 'TEntry', 'Text', 'TCombobox', 'Spinbox'):
            return None
        self._apply_unified_history(True)
        return 'break'

    def redo_unified_edit(self, event=None):
        if event is not None and event.widget.winfo_class() in ('Entry', 'TEntry', 'Text', 'TCombobox', 'Spinbox'):
            return None
        self._apply_unified_history(False)
        return 'break'

    def undo_channel_edit(self, event=None):
        return self.undo_unified_edit(event)

    def redo_channel_edit(self, event=None):
        return self.redo_unified_edit(event)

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
        style.configure('Section.TLabel',background=palette['surface'],foreground=palette['accent'],font=('Segoe UI',10,'bold'))
        style.configure('Status.TLabel',background='#eaf1f3',foreground=palette['ink'],font=('Segoe UI',9))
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
        style.configure('Treeview',rowheight=table_row_height(float(self.tk.call('tk','scaling'))),
                        font=('Segoe UI',10),background=palette['surface'],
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
        ttk.Label(top, text='ZapSnap', font=('Segoe UI',17,'bold')).pack(side='left',padx=(0,20))
        ttk.Button(top,text='Dosya Aç',command=self.open_file,style='Primary.TButton').pack(side='left',padx=3)
        ttk.Button(top,text='Farklı Kaydet',command=self.export).pack(side='left',padx=3)
        def menu_button(label, items):
            menu=tk.Menu(top,tearoff=False)
            for title,callback in items:
                if title is None: menu.add_separator()
                else: menu.add_command(label=title,command=callback)
            ttk.Menubutton(top,text=label+' ▾',menu=menu).pack(side='left',padx=3)
        menu_button('Dosya İşlemleri',[('Örnek Liste',self.load_demo),('Yeni Listeyle Karşılaştır',self.import_new),('Desteklenen Biçimler',self.show_supported_formats),('Dosya Uyumluluğunu İncele…',self.inspect_device_compatibility),('Dosya Kanal Önizlemesi…',self.preview_device_channels),('Cihaz Uyumluluk Matrisi',self.show_device_matrix)])
        menu_button('Seçili Kanallar',[('Görünen Tümünü Seç  Ctrl+A',self.select_all_channels),('Seçimi Kaldır',self.clear_channel_selection),
                    (None,None),('Toplu Düzenle…',self.bulk_edit),('Favori Durumunu Değiştir',self.toggle_favorite),('Çoklu Favori Listeleri…',self.manage_favorite_lists),('Kategoriyi Doğrula',self.verify_selected)])
        menu_button('Kategoriler',[('Kategori Şablonunu Düzenle',self.manage_categories),('Son İşlemi Geri Al',self.undo_preferences),('Son İşlemi İleri Al',self.redo_preferences),(None,None),('Seçilenleri Kategoriye Taşı',self.batch_group),('Otomatik Grupla',self.auto_group)])
        menu_button('Sıralama',[('Şablona Göre Sırala',self.sort_categories),('Kaliteye Göre Sırala',self.sort_quality),(None,None),('Akıllı Sıralama…',self.smart_sort)])
        menu_button('Görünüm',[('Açık Tema',lambda:self.set_theme('light')),('Koyu Tema',lambda:self.set_theme('dark')),('Sistem Teması',lambda:self.set_theme('system')),('Sistem Temasını Yeniden Algıla',self.refresh_system_theme),(None,None),('Panel Boyutlarını Sıfırla',self.reset_panel_widths),('Sütunları Sıfırla',self.reset_columns)])
        menu_button('Yardım',[('Klavye Kısayolları  F1',self.show_keyboard_help)])
        menu_button('Araçlar',[('Değişiklikleri İncele',self.show_change_report),('Çift Kayıt Adayları',self.show_duplicate_report),(None,None),('Sınıflandırma Raporu',self.classification_report),('Eski Ayarları Aktar',self.migrate_legacy_settings),(None,None),('Logo Kataloğunu Güncelle',self.update_catalog),('Seçilenlere Logo Eşleştir',self.match_selected_logos)])
        searchbar = FlowFrame(self,padding=(6,0,6,3));searchbar.pack(fill='x')
        ttk.Label(searchbar,text='Kanal ara (ad:, kategori:, kalite:…):').pack(side='left')
        self.search_entry=ttk.Entry(searchbar,textvariable=self.search,width=36)
        self.search_entry.pack(side='left',padx=(7,15))
        self.bind_all('<Control-f>',self.focus_search)
        self.bind_all('<Control-F>',self.focus_search)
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
        self.wide_layout.bind('<ButtonRelease-1>',self._remember_panel_widths,add='+')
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
        ttk.Label(left,text='KATEGORİLER VE FAVORİLER',style='Section.TLabel').pack(anchor='w',pady=(4,10))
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
        ttk.Button(left,text='Favori Listesini Sırala…',command=self.sort_active_favorites).pack(fill='x',pady=(10,3))
        ttk.Button(left,text='Favori Listelerini Yönet',command=self.manage_favorite_lists).pack(fill='x',pady=3)
        ttk.Button(left,text='Kategorileri Düzenle',command=self.manage_categories).pack(fill='x',pady=3)
        ttk.Label(middle,text='KANAL LİSTESİ',style='Section.TLabel').pack(anchor='w',pady=(4,10))
        list_area=ttk.Frame(middle)
        list_area.pack(fill='both',expand=True)
        cols=COLUMNS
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
        self.column_visibility={key: tk.BooleanVar(value=key in self.ui_settings['column_visible']) for key in cols}
        self.columns_menu=tk.Menu(self,tearoff=False)
        for key in cols:
            self.columns_menu.add_checkbutton(label=self.tree.heading(key,'text'),variable=self.column_visibility[key],command=self._toggle_columns)
        self.columns_menu.add_separator()
        self.columns_menu.add_command(label='Tüm sütunları göster',command=self._show_all_columns)
        self.columns_menu.add_command(label='Sütunları varsayılana döndür',command=self.reset_columns)
        self.columns_menu.add_separator()
        self.columns_menu.add_command(label='Seçili sütunu sola taşı',command=lambda:self._shift_active_column(-1))
        self.columns_menu.add_command(label='Seçili sütunu sağa taşı',command=lambda:self._shift_active_column(1))
        self._active_heading='name'
        self._apply_columns()
        columns_button=ttk.Menubutton(filterbar,text='Sütunlar ▾',menu=self.columns_menu)
        columns_button.pack(side='left',padx=5)
        self.tree.bind('<Button-3>',self._column_context_menu)
        self.tree.bind('<Button-1>',self._remember_heading,add='+')
        self.tree.bind('<Home>',self._focus_first_channel)
        self.tree.bind('<End>',self._focus_last_channel)
        self.tree.bind('<<TreeviewSelect>>',self._selection_changed)
        self.tree.bind('<Control-a>',self.select_all_channels)
        self.tree.bind('<Control-A>',self.select_all_channels)
        self.tree.bind('<ButtonPress-1>',self.drag_start,add='+')
        self.tree.bind('<ButtonRelease-1>',self.drag_end,add='+')
        self.tree.bind('<Double-1>',lambda _:self.edit())
        ttk.Label(middle,text='Ctrl/Shift: çoklu seçim • Sürükle: sırala',foreground='#7a8d98').pack(anchor='w',pady=(8,0))
        ttk.Label(right,text='KANAL AYRINTILARI',style='Section.TLabel').pack(anchor='w',pady=(4,12))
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
            entry=ttk.Entry(right,textvariable=var)
            entry.pack(fill='x')
            if var is self.detail_name:self.detail_name_entry=entry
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
        status_label=ttk.Label(self,textvariable=self.status,anchor='w',padding=6,wraplength=600,style='Status.TLabel')
        status_label.pack(fill='x')
        self.bind('<Configure>',lambda e:status_label.configure(wraplength=max(200,e.width-20)) if e.widget is self else None,add='+')
        self._refresh_categories()
        self.bind_all('<F6>',self._cycle_panel_focus)
        self.bind_all('<Shift-F6>',self._reverse_panel_focus)
        self.bind_all('<F1>',self.show_keyboard_help)
        self.bind_all('<Escape>',self._escape_search)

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
            left_width, right_width = self.ui_settings['pane_widths']
            if width >= left_width + right_width + 220:
                self.wide_layout.sashpos(0,left_width)
                self.wide_layout.sashpos(1,width-right_width)
            else:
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
                req=Request(LOGO_SOURCE,headers={'User-Agent':'ZapSnap/0.4'})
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
        self.sidebar_entries = sidebar_entries(self.channels, self.categories, self.ui_settings['empty_favorites'])
        # A named group can vanish after undo; fall back to all instead of
        # retaining an inaccessible or stale filter.
        if self.active_view not in [(kind, value) for kind, value, _ in self.sidebar_entries if kind != 'heading']:
            self.active_view = ('all', '')
        self.cat_list.delete(0,'end')
        for _, _, label in self.sidebar_entries:
            self.cat_list.insert('end',label)
        chosen = next((i for i, (kind, value, _) in enumerate(self.sidebar_entries)
                       if (kind, value) == self.active_view), 0)
        self.cat_list.selection_set(chosen)

    def _select_category(self,_=None):
        sel=self.cat_list.curselection()
        if not sel or sel[0] >= len(self.sidebar_entries): return
        kind, value, _label = self.sidebar_entries[sel[0]]
        if kind == 'heading':
            self._refresh_categories()
            return
        self.active_view = (kind, value)
        self.filter_group = value if kind == 'category' else '__favorites__' if kind == 'default' else None
        self.refresh(update_categories=False)
        if self._compact_mode:
            self.compact_layout.select(self.responsive_panels[1])

    def focus_search(self, event=None):
        self.search_entry.focus_set()
        self.search_entry.selection_range(0, 'end')
        return 'break'

    def sort_active_favorites(self):
        kind, name = self.active_view
        if kind != 'named':
            messagebox.showinfo('Favori sıralama',
                'Sol panelde önce bir özel favori listesi seçin.', parent=self)
            return
        descending=messagebox.askyesnocancel('Favori listesini sırala',
            f'“{name}” listesindeki kanallar alfabetik sıralanacak.\n'
            'Evet: Z-A    Hayır: A-Z    İptal: vazgeç\n\n'
            'Liste dışındaki kanallar yerlerini korur. Ctrl+Z ile geri alınabilir.', parent=self)
        if descending is None: return
        try:
            proposed, changed=sort_named_favorites(self.channels, name, reverse=descending)
        except ValueError as exc:
            messagebox.showerror('Favori sıralama',str(exc),parent=self)
            return
        if changed:
            self.channels=proposed
            self._record_channel_edit()
        else:
            self.status.set('Favori listesi zaten bu sırada.')

    def _apply_columns(self):
        self.tree.configure(displaycolumns=display_columns(
            self.ui_settings['column_visible'], self.ui_settings['column_order']))

    def _toggle_columns(self):
        visible=[key for key in COLUMNS if self.column_visibility[key].get()]
        if 'name' not in visible:
            self.column_visibility['name'].set(True)
            visible.append('name')
        try:
            self._save_ui_preferences(column_visible=visible)
        except (OSError, ValueError) as exc:
            for key in COLUMNS:
                self.column_visibility[key].set(key in self.ui_settings['column_visible'])
            messagebox.showerror('Sütun ayarları',str(exc),parent=self)
            return
        self._apply_columns()

    def _show_all_columns(self):
        for variable in self.column_visibility.values():
            variable.set(True)
        self._toggle_columns()

    def reset_columns(self):
        try:
            self._save_ui_preferences(column_visible=list(COLUMNS),column_order=list(COLUMNS))
        except (OSError, ValueError) as exc:
            messagebox.showerror('Sütun ayarları',str(exc),parent=self)
            return
        for variable in self.column_visibility.values():
            variable.set(True)
        self._apply_columns()

    def _remember_heading(self,event):
        if self.tree.identify_region(event.x,event.y)=='heading':
            key=self.tree.identify_column(event.x)
            try:
                index=int(key[1:])-1
                visible=display_columns(self.ui_settings['column_visible'],self.ui_settings['column_order'])
                if 0<=index<len(visible):self._active_heading=visible[index]
            except (ValueError, IndexError):pass

    def _shift_active_column(self,direction):
        try:
            order=shift_column(self.ui_settings['column_order'],self._active_heading,direction)
            self._save_ui_preferences(column_order=order)
        except (OSError, ValueError) as exc:
            messagebox.showerror('Sütun sırası',str(exc),parent=self)
            return
        self._apply_columns()

    def _column_context_menu(self, event):
        if self.tree.identify_region(event.x,event.y) != 'heading':
            return
        self._remember_heading(event)
        try:
            self.columns_menu.tk_popup(event.x_root,event.y_root)
        finally:
            self.columns_menu.grab_release()

    def _focus_first_channel(self,event=None):
        rows=self.tree.get_children()
        if rows:
            self.tree.selection_set(rows[0]);self.tree.focus(rows[0]);self.tree.see(rows[0])
        return 'break'

    def _focus_last_channel(self,event=None):
        rows=self.tree.get_children()
        if rows:
            self.tree.selection_set(rows[-1]);self.tree.focus(rows[-1]);self.tree.see(rows[-1])
        return 'break'

    def _reverse_panel_focus(self,event=None):
        return self._cycle_panel_focus(event, step=-1)

    def _cycle_panel_focus(self,event=None, step=1):
        targets=[self.cat_list,self.tree,self.detail_name_entry]
        index=zapsnap_theme.panel_index(self.focus_get(),self.responsive_panels)
        next_index=(index+step)%len(targets)
        if self._compact_mode:
            self.compact_layout.select(self.responsive_panels[next_index])
        target=targets[next_index]
        target.focus_set()
        return 'break'

    def _escape_search(self,event=None):
        if self.focus_get() is not self.search_entry:
            return None
        self.search.set('')
        self.tree.focus_set()
        return 'break'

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
        term=self.search.get()
        try:
            terms=parse_search(term)
            self._last_search_error=None
        except ValueError as exc:
            self._last_search_error=str(exc)
            self.status.set('Arama hatası: '+str(exc))
            return
        for i,c in enumerate(self.channels):
            if not visible_in_view(c,self.active_view):continue
            suggested,reason,confidence=classification_state(c,self.categories,self.category_overrides,self.verified_channels)
            if not self.review_filter.accepts(confidence):continue
            state,cas=encryption_info(c)
            if terms:
                q,_source=format_quality(c)
                country,_=country_info(c,self.country_overrides)
                scope,_=scope_info(c,self.scope_overrides)
                fields={'name':c.name,'group':c.group,'tvg_id':c.tvg_id,'url':c.url,'logo':c.logo,
                        'quality':q,'country':country,'satellite':satellite_display(c),
                        'frequency':field_value(c,'frequency_mhz'),'encryption':state+' '+cas,
                        'favorite':'evet yes true' if c.favorite else 'hayır no false', 'scope':scope}
                if not matches_query(terms,fields):continue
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
            # _refresh_categories already restores the selected view.
        for iid in previous:
            if self.tree.exists(iid):self.tree.selection_add(iid)
        self.status.set(f'{len(self.channels)} kanal | Görüntülenen: {len(self.tree.get_children())} | Seçili: {len(self.tree.selection())} | {self.path or "Örnek liste"}' + (' | Kaydedilmemiş değişiklik' if self.dirty else ''))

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

    def migrate_legacy_settings(self):
        """Preview and explicitly approve copying old settings, never user lists."""
        if self.dirty:
            messagebox.showwarning('Ayar aktarımı',
                'Önce kanal düzenlemelerinizi kaydedin veya yeni çalışma açın. Aktarım yapılmadı.', parent=self)
            return
        rows = zapsnap_data_migration.inventory()
        candidates = [r['name'] for r in rows if r['available'] and not r['already_exists']]
        if not candidates:
            messagebox.showinfo('Eski ayarlar', 'Aktarılabilecek yeni ayar dosyası bulunamadı. Mevcut ZapSnap ayarları korunuyor.', parent=self)
            return
        if not messagebox.askyesno('Eski ayarları aktar',
                'Eski ayarlardan şu dosyalar kopyalanacak:\n\n' + '\n'.join(candidates) +
                '\n\nEski dosyalar korunacak ve mevcut ZapSnap ayarları değiştirilmeyecek. Onaylıyor musunuz?', parent=self):
            return
        try:
            copied = zapsnap_data_migration.migrate_settings(approved=True)
            # Synchronize the application view only after disk copy succeeds.
            self.categories = read_categories()
            self.category_overrides = read_overrides()
            self.country_overrides = read_country_overrides()
            self.scope_overrides = read_scope_overrides()
            self.verified_channels = read_verified()
            self.preference_history.reset(self._preference_snapshot())
            self.unified_history.reset(self.channels, self._preference_snapshot())
            self.refresh()
        except (OSError, ValueError, PermissionError) as exc:
            messagebox.showerror('Ayar aktarımı başarısız', str(exc), parent=self)
            return
        messagebox.showinfo('Ayar aktarımı', f'{len(copied)} ayar dosyası aktarıldı. Özgün dosyalar korundu.', parent=self)

    def _preference_snapshot(self):
        return {'category': deepcopy(self.category_overrides),
                'country': deepcopy(self.country_overrides),
                'scope': deepcopy(self.scope_overrides),
                'verified': deepcopy(self.verified_channels),
                'template': deepcopy(self.categories)}

    def _commit_preferences(self, changes, *, defer_history=False):
        """Commit new preferences before mutating the live UI state."""
        old = self._preference_snapshot()
        new = deepcopy(old)
        for name, value in changes.items():
            if name not in new or (not isinstance(value, dict) if name != 'template' else not isinstance(value, list)):
                raise ValueError('Geçersiz tercih değişikliği')
            new[name] = deepcopy(value)
        if new == old:
            return False
        self.preference_store.commit(new)
        self.category_overrides = new['category']
        self.country_overrides = new['country']
        self.scope_overrides = new['scope']
        self.verified_channels = new['verified']
        self.categories = list(new['template'])
        self.preference_history.record(new)
        if not defer_history:
            self.unified_history.record(self.channels, self._preference_snapshot())
        return True

    def undo_preferences(self):
        self._apply_unified_history(True)

    def redo_preferences(self):
        self._apply_unified_history(False)

    def apply_detail(self):
        i=self.selected()
        if i is None:return
        name=self.detail_name.get().strip()
        if not name:
            messagebox.showwarning('Geçersiz','Kanal adı boş olamaz.');return
        from copy import deepcopy as _copy
        proposed = _copy(self.channels[i])
        proposed.name=name
        proposed.group=self.detail_group.get().strip()
        proposed.tvg_id=self.detail_id.get().strip()
        proposed.logo=self.detail_logo.get().strip()
        proposed.url=self.detail_url.get().strip()
        country=self.detail_country.get().strip() or 'Belirlenmedi'
        scope=self.detail_scope.get().strip() or 'Belirlenmedi'
        proposed.attrs['country']=country
        proposed.attrs['broadcast_scope']=scope
        new=self._preference_snapshot()
        new['category'][category_override_key(proposed)]=proposed.group
        key=verification_key(proposed)
        old=new['verified'].get(key)
        if isinstance(old,dict) and old.get('category')!=proposed.group:
            new['verified'].pop(key,None)
        new['country'][category_override_key(proposed)]=country
        new['scope'][category_override_key(proposed)]=scope
        try:
            self._commit_preferences(new, defer_history=True)
        except (OSError, ValueError) as exc:
            messagebox.showerror('Tercihler kaydedilemedi',str(exc),parent=self)
            return
        self.channels[i]=proposed
        self._record_channel_edit()
        self.tree.selection_set(str(i))
        self.show_detail()

    def bulk_edit(self):
        """Preview and apply one transactional bulk edit as one undo/redo step."""
        indices=self.selected_indices()
        if not indices:
            messagebox.showinfo('Toplu düzenleme','Önce düzenlenecek kanalları seçin.',parent=self)
            return
        win=tk.Toplevel(self)
        self.after_idle(lambda d=win:self._theme_dialog(d))
        win.title('ZapSnap — Toplu Kanal Düzenleme')
        win.geometry('560x430');win.transient(self);win.grab_set()
        frame=ttk.Frame(win,padding=18);frame.pack(fill='both',expand=True)
        ttk.Label(frame,text=f'{len(indices)} kanal seçili — boş alanlar değiştirilmez.',wraplength=500).pack(anchor='w',pady=(0,12))
        group=tk.StringVar();prefix=tk.StringVar();suffix=tk.StringVar();fav=tk.StringVar(value='Değiştirme')
        logo=tk.StringVar()
        for title,var in [('Yeni kategori (boşsa koru)',group),('Kanal adına önek ekle',prefix),
                          ('Kanal adına sonek ekle',suffix),('Tümüne logo URL (boşsa koru)',logo)]:
            ttk.Label(frame,text=title).pack(anchor='w',pady=(6,2))
            ttk.Entry(frame,textvariable=var).pack(fill='x')
        ttk.Label(frame,text='Favori durumu').pack(anchor='w',pady=(8,2))
        ttk.Combobox(frame,textvariable=fav,values=['Değiştirme','Favori yap','Favoriden çıkar'],state='readonly').pack(fill='x')
        def apply():
            category=group.get().strip() or None
            favorite={'Değiştirme':'keep','Favori yap':'yes','Favoriden çıkar':'no'}[fav.get()]
            try:
                proposed,changes=bulk_preview(self.channels,indices,group=category,
                    name_prefix=prefix.get(),name_suffix=suffix.get(),favorite=favorite,
                    logo=logo.get() if logo.get().strip() else None)
            except ValueError as exc:
                messagebox.showerror('Geçersiz işlem',str(exc),parent=win);return
            if not changes:
                messagebox.showinfo('Değişiklik yok','Seçilen kanallarda değişiklik oluşmadı.',parent=win);return
            detail='\n'.join(f'• {old.name} → {new.name} | {old.group} → {new.group}' for _,old,new in changes[:8])
            if len(changes)>8:detail+=f'\n… ve {len(changes)-8} kanal daha'
            if not messagebox.askyesno('Toplu düzenleme önizlemesi',
                    f'{len(changes)} kanala değişiklik uygulanacak.\n\n{detail}\n\n'
                    'Bu işlem bellekte uygulanır, Ctrl+Z ile geri alınabilir. Devam?',parent=win):return
            preferences=self._preference_snapshot()
            for _,old,new in changes:
                if old.group!=new.group or old.name!=new.name:
                    oldkey=category_override_key(old)
                    newkey=category_override_key(new)
                    # Do not erase the old name key: another channel may share it.
                    # Transfer known country/scope choices to the renamed name.
                    if oldkey!=newkey:
                        for kind in ('country','scope'):
                            if oldkey in preferences[kind] and newkey not in preferences[kind]:
                                preferences[kind][newkey]=deepcopy(preferences[kind][oldkey])
                    preferences['category'][newkey]=new.group
                    # A name/category change invalidates verification for the new record;
                    # preserve the old key in case another channel still uses it.
                    preferences['verified'].pop(verification_key(new),None)
            try:
                self._commit_preferences(preferences,defer_history=True)
            except (OSError,ValueError) as exc:
                messagebox.showerror('Ayar kaydı başarısız',str(exc),parent=win);return
            self.channels=proposed
            self._record_channel_edit()
            win.destroy()
            self.tree.selection_set([str(i) for i in indices if self.tree.exists(str(i))])
        ttk.Button(frame,text='Önizle ve Uygula',command=apply,style='Primary.TButton').pack(anchor='e',pady=(14,0))

    def smart_sort(self):
        if not self.channels:
            messagebox.showinfo('Liste boş','Önce kanal listesi açın.',parent=self);return
        choices={'TV: Ulusal / Haber / Spor / Çocuk / Belgesel':'tv',
                 'Haber öncelikli':'news','Aile / Çocuk öncelikli':'family',
                 'Favoriler önce':'favorites','Kanal adına göre A-Z':'name_asc',
                 'Kanal adına göre Z-A':'name_desc','Özel kategori sırası':'custom'}
        win=tk.Toplevel(self)
        self.after_idle(lambda d=win:self._theme_dialog(d));win.title('ZapSnap — Akıllı Sıralama');win.geometry('460x230')
        win.transient(self);win.grab_set()
        frame=ttk.Frame(win,padding=16);frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='Sıralama şablonu').pack(anchor='w')
        selected=tk.StringVar(value=next(iter(choices)))
        ttk.Combobox(frame,textvariable=selected,values=list(choices),state='readonly').pack(fill='x',pady=8)
        ttk.Label(frame,text='Özel sıra: kategorileri virgülle ayırın (yalnızca bu işlem için)',wraplength=420).pack(anchor='w')
        custom=tk.StringVar(value=', '.join(self.categories))
        ttk.Entry(frame,textvariable=custom).pack(fill='x',pady=8)
        def apply():
            key=choices[selected.get()]
            try:
                proposed,changed=sort_preview(self.channels,key,
                        custom_categories=[x.strip() for x in custom.get().split(',') if x.strip()])
            except ValueError as exc:
                messagebox.showerror('Şablon hatası',str(exc),parent=win);return
            if not changed:
                messagebox.showinfo('Değişiklik yok','Liste zaten seçilen sıralamada.',parent=win);return
            if not messagebox.askyesno('Sıralama önizlemesi',
                f'{changed} satırın konumu değişecek. Bilinmeyen kategorilerin kendi iç sırası korunur.\n'
                'Özgün dosyaya yazılmaz. Ctrl+Z ile geri alınabilir. Devam?',parent=win):return
            self.channels=proposed
            self._record_channel_edit()
            win.destroy()
        ttk.Button(frame,text='Önizle ve Uygula',style='Primary.TButton',command=apply).pack(anchor='e',pady=8)

    def batch_group(self):
        indices=self.selected_indices()
        if not indices:return
        group=simpledialog.askstring('Toplu kategori değişikliği','Kategori adı:',initialvalue=self.channels[indices[0]].group,parent=self)
        if group is None:return
        group=group.strip()
        proposed=deepcopy(self.channels)
        new=self._preference_snapshot()
        for i in indices:
            proposed[i].group=group
            new['category'][category_override_key(proposed[i])]=group
            key=verification_key(proposed[i])
            old=new['verified'].get(key)
            if isinstance(old,dict) and old.get('category')!=group:
                new['verified'].pop(key,None)
        try:
            self._commit_preferences(new, defer_history=True)
        except (OSError,ValueError) as exc:
            messagebox.showerror('Tercihler kaydedilemedi',str(exc),parent=self)
            return
        self.channels=proposed
        self._record_channel_edit()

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
        new=self._preference_snapshot()
        for i in indices:
            c=self.channels[i]
            new['verified'][verification_key(c)]={'category':c.group,'name':c.name}
            new['category'][category_override_key(c)]=c.group
        try:
            self._commit_preferences(new)
        except (OSError,ValueError) as exc:
            messagebox.showerror('Onay kaydedilemedi',str(exc),parent=self)
            return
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
        self._record_channel_edit();self.show_detail()

    def _replace_warning(self):
        if not self.dirty:return True
        answer = messagebox.askyesnocancel('Kaydedilmemiş değişiklikler',
            'Çalışma listesinde kaydedilmemiş değişiklikler var.\n\n'
            'Evet: Farklı dosyaya kaydet ve devam et\n'
            'Hayır: Kaydetmeden devam et\n'
            'İptal: Çalışmaya dön')
        if answer is None:return False
        if answer is False:
            self._clear_recovery()
            return True
        return self.export() is True

    def show_device_matrix(self):
        from src.devices.zapsnap_device_matrix import matrix_text
        self._show_readonly_report('ZapSnap — Cihaz Uyumluluk Matrisi', matrix_text())

    def inspect_device_compatibility(self):
        """Explicit, read-only inspection of a user-selected channel file."""
        path = filedialog.askopenfilename(title='Uyumluluğunu incelemek istediğiniz dosyayı seçin',
                                           filetypes=[('Tüm dosyalar', '*.*')])
        if not path:
            return
        from src.devices.zapsnap_device_report import inspect_channel_source, format_report
        try:
            report = inspect_channel_source(path)
        except (ValueError, OSError) as exc:
            messagebox.showerror('Dosya uyumluluğu', str(exc))
            return
        self._show_readonly_report('ZapSnap — Dosya Uyumluluk Raporu', format_report(report))

    def preview_device_channels(self):
        """User-requested, read-only, bounded preview. Never adds channels."""
        path = filedialog.askopenfilename(title='Önizlemek istediğiniz kanal dosyasını seçin',
                                           filetypes=[('Tüm dosyalar', '*.*')])
        if not path:
            return
        from src.devices.zapsnap_device_report import inspect_channel_source, format_report
        try:
            report = inspect_channel_source(path, include_preview=True)
        except (ValueError, OSError) as exc:
            messagebox.showerror('Kanal önizlemesi', str(exc))
            return
        self._show_readonly_report('ZapSnap — Salt Okunur Kanal Önizlemesi',
                                   format_report(report, show_preview=True))

    def show_supported_formats(self):
        messagebox.showinfo('Desteklenen biçimler — v0.5.5',
            'M3U/M3U8, uygulama JSON/CSV, VDR channels.conf\n'
            'Dreamstar: lamedb v4 ve sınırlı v5 DVB-S/S2 içeren TAR ve bağımsız dosyalar\n'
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
        path=filedialog.askopenfilename(filetypes=[('Kanal listeleri','*.m3u *.m3u8 *.csv *.json *.tar *.db *.dat *.zip *.scm *.tll *.xml *.conf *.bin *.sdx *.dbm *.chl'),('Tüm dosyalar','*.*')])
        if path:
            self._open_path(path)

    def _open_path(self, path):
        if not self._replace_warning():return
        try:
            kind=detect_file_format(path)
            new=load_file(path)
        except Exception as exc:
            messagebox.showerror('Dosya açılamadı',str(exc));return
        self._clear_recovery()
        self.channels,self.path=new,path;self.analysis_baseline=deepcopy(new);self.edit_history.reset(self.channels);self.unified_history.reset(self.channels, self._preference_snapshot());self.dirty=False;self.filter_group=None;self.active_view=('all','');self.reset_filters(refresh=False);self._update_cas_options();self.refresh()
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
        self._clear_recovery()
        self.path=None;self.analysis_baseline=deepcopy(self.channels);self.edit_history.reset(self.channels);self.unified_history.reset(self.channels, self._preference_snapshot());self.dirty=False;self.filter_group=None;self.active_view=('all','');self.reset_filters(refresh=False);self._update_cas_options();self.refresh()

    def export(self):
        if not self.channels:messagebox.showinfo('Liste boş','Önce kanal listesi açın.');return False
        path=filedialog.asksaveasfilename(defaultextension='.m3u',filetypes=[('M3U','*.m3u'),('M3U8','*.m3u8'),('JSON','*.json'),('CSV','*.csv')])
        if not path:return False
        if Path(path).suffix.lower() in ('.m3u', '.m3u8') and any(c.favorite or groups_for(c) for c in self.channels):
            if not messagebox.askyesno('Dışa aktarma alan uyarısı',
                    'M3U standart favori işaretlerini korumaz. ZapSnap özel liste etiketleri eklenir ancak cihazlar bunları görmeyebilir. Devam etmek istiyor musunuz?'):
                return False
        try:save_file(path,self.channels)
        except Exception as exc:messagebox.showerror('Kaydetme başarısız',str(exc));return False
        self.path=path;self.dirty=False;self.analysis_baseline=deepcopy(self.channels);self.edit_history.reset(self.channels);self.unified_history.reset(self.channels, self._preference_snapshot());self._clear_recovery();self.refresh()
        messagebox.showinfo('Kaydedildi','Liste kaydedildi. Var olan hedefler için zaman damgalı yedek oluşturulur.')
        return True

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
        self._record_channel_edit()
        self.tree.selection_set([str(i) for i in targets if self.tree.exists(str(i))])

    def drag_start(self,event):
        self._drag_start_row=self.tree.identify_row(event.y)
        self._drag_start_y=event.y
        self._drag_snapshot=tuple(self.tree.selection())

    def drag_end(self,event):
        if self.active_view != ('all', '') or self.search.get().strip() or any(f.selected for f in (self.encryption_filter,self.cas_filter,self.quality_filter,self.country_filter,self.scope_filter,self.review_filter)):
            self.status.set('Filtrelenmiş listede sürükleyerek sıralama kapalı. Tüm kanalları gösterip filtreleri sıfırlayın.')
            return
        start=getattr(self,'_drag_start_row','')
        if abs(event.y-getattr(self,'_drag_start_y',event.y)) < 8: return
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
        self._record_channel_edit()
        self.tree.selection_set([str(i) for i in range(insert,insert+len(picked)) if self.tree.exists(str(i))])

    def toggle_favorite(self):
        indices=self.selected_indices()
        if not indices:return
        desired=not all(self.channels[i].favorite for i in indices)
        for i in indices:self.channels[i].favorite=desired
        self._record_channel_edit()

    def edit(self):
        i=self.selected()
        if i is not None:self.show_detail()

    def _all_named_favorites(self):
        names = available_groups(self.channels)
        present = {n.casefold() for n in names}
        return sorted(names + [n for n in self.ui_settings['empty_favorites'] if n.casefold() not in present],key=str.casefold)

    def _save_ui_preferences(self, **changes):
        proposed = {**self.ui_settings, **changes}
        zapsnap_ui_settings.write(self.ui_settings_path, proposed)
        self.ui_settings = zapsnap_ui_settings.normalize(proposed)

    def _remember_panel_widths(self, event=None):
        if self._compact_mode or self.wide_layout.winfo_width() < 1000:return
        try:
            w = self.wide_layout.winfo_width()
            left = self.wide_layout.sashpos(0)
            right = w-self.wide_layout.sashpos(1)
            if 130 <= left <= 650 and 130 <= right <= 650:
                self._save_ui_preferences(pane_widths=[left,right])
        except (OSError, ValueError, tk.TclError):
            self.status.set('Panel konumu kaydedilemedi; mevcut düzen korunuyor.')

    def reset_panel_widths(self):
        try:self._save_ui_preferences(pane_widths=[180,310])
        except (OSError, ValueError) as exc:
            messagebox.showerror('Panel ayarları',str(exc),parent=self);return
        self._set_initial_sashes()

    def set_theme(self, name):
        try:self._save_ui_preferences(theme=name)
        except (OSError, ValueError) as exc:
            messagebox.showerror('Görünüm ayarları',str(exc),parent=self);return
        self._apply_theme()

    def _system_dark(self):
        # Windows system personalization key; elsewhere use a conservative light fallback.
        if os.name != 'nt':return False
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                    r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
                return winreg.QueryValueEx(key,'AppsUseLightTheme')[0] == 0
        except (OSError, ImportError):return False

    def show_keyboard_help(self, event=None):
        """Accessible plain-text shortcut guide; no mutation or network access."""
        messagebox.showinfo('ZapSnap — Klavye Kısayolları',
            'F1: Kısayol yardımı\n'
            'F6 / Shift+F6: Sonraki / önceki panel\n'
            'Ctrl+F: Kanal arama\n'
            'Esc (arama alanında): Aramayı temizle\n'
            'Home / End (kanal tablosunda): İlk / son görünen kanal\n'
            'Ctrl+Z / Ctrl+Y: Geri al / ileri al\n'
            'Tab / Shift+Tab: Alanlar arasında gezinme\n'
            'Görünüm menüsü: Tema, sütunlar ve panel düzeni.', parent=self)
        return 'break'

    def refresh_system_theme(self):
        """Refresh Windows light/dark appearance without changing saved preference."""
        self._apply_theme()
        self.status.set('Tema renkleri yeniden uygulandı.')

    def _theme_native_widgets(self, root, colors):
        """Theme Tk-native widgets in the main workspace and already-open dialogs."""
        for child in root.winfo_children():
            try:
                if isinstance(child, tk.Listbox):
                    child.configure(bg=colors['surface'], fg=colors['ink'],
                                    selectbackground=colors['selected'],
                                    selectforeground=colors['ink'],
                                    highlightcolor=colors['accent'])
                elif isinstance(child, tk.Text):
                    child.configure(bg=colors['inputbg'], fg=colors['ink'],
                                    insertbackground=colors['ink'],
                                    selectbackground=colors['selected'])
                elif isinstance(child, tk.Canvas):
                    child.configure(bg=colors['surface'])
                elif isinstance(child, tk.Menu):
                    child.configure(bg=colors['surface'],fg=colors['ink'],
                                    activebackground=colors['selected'],activeforeground=colors['ink'])
            except tk.TclError:
                pass
            self._theme_native_widgets(child, colors)

    def _theme_dialog(self, dialog):
        """Apply active palette to dialog after its child widgets have been built."""
        if dialog.winfo_exists():
            self._theme_native_widgets(dialog, zapsnap_theme.palette_for(
                self.ui_settings['theme'], self._system_dark()))

    def _apply_theme(self):
        colors = zapsnap_theme.palette_for(self.ui_settings['theme'], self._system_dark())
        bg, surface, text, muted, accent, selected, stripe, inputbg = (
            colors[key] for key in ('bg','surface','ink','muted','accent','selected','stripe','inputbg'))
        style = ttk.Style(self)
        style.configure('.',background=surface,foreground=text)
        for widget in ('TFrame','TLabel','TCheckbutton'):
            style.configure(widget,background=surface,foreground=text)
        style.configure('Section.TLabel',background=surface,foreground=accent)
        style.configure('Status.TLabel',background=bg,foreground=text)
        style.configure('TButton',background=bg,foreground=text)
        style.map('TButton',background=[('active',selected)],foreground=[('disabled',muted)])
        style.configure('Primary.TButton',background=accent,foreground='#ffffff')
        style.configure('TMenubutton',background=bg,foreground=text)
        style.configure('TEntry',fieldbackground=inputbg,foreground=text,insertcolor=text)
        style.configure('TCombobox',fieldbackground=inputbg,foreground=text)
        style.map('TCombobox',fieldbackground=[('readonly',inputbg)],foreground=[('readonly',text)])
        style.configure('TScrollbar',background=colors['border'],troughcolor=bg)
        style.configure('Treeview.Heading',background=bg,foreground=text)
        style.configure('Treeview',background=surface,fieldbackground=surface,foreground=text)
        style.configure('Treeview.Heading',background=bg,foreground=text)
        style.map('Treeview',background=[('selected',selected)],foreground=[('selected',text)])
        style.configure('TNotebook',background=bg)
        style.configure('TNotebook.Tab',background=bg,foreground=text)
        style.map('TNotebook.Tab',background=[('selected',surface)],foreground=[('selected',accent)])
        style.configure('TPanedwindow',background=bg)
        self.configure(bg=bg)
        self.cat_list.configure(bg=surface,fg=text,selectbackground=selected,selectforeground=text)
        self.detail_canvas.configure(bg=surface)
        self.technical_text.configure(bg=inputbg,fg=text,insertbackground=text)
        self.tree.tag_configure('even',background=surface)
        self.tree.tag_configure('odd',background=stripe)
        self._theme_native_widgets(self, colors)

    def manage_favorite_lists(self):
        """Edit named favorites as metadata on selected channels, with undo."""
        from tkinter import simpledialog
        win = tk.Toplevel(self)
        self.after_idle(lambda d=win:self._theme_dialog(d))
        win.title('ZapSnap — Çoklu Favori Listeleri')
        win.geometry('740x420'); win.transient(self)
        panel = ttk.Frame(win, padding=14); panel.pack(fill='both', expand=True)
        ttk.Label(panel, text='Özel favori listeleri', font=('Segoe UI', 12, 'bold')).pack(anchor='w')
        ttk.Label(panel, text='Seçili kanalları birden fazla listeye ekleyebilirsiniz. Eski ★ Favoriler listesi korunur.\n'
                  'Özel listeler JSON/CSV ve ZapSnap M3U alanlarında saklanır; cihazların bu alanı kullanması garanti değildir.',
                  wraplength=475).pack(anchor='w', pady=8)
        names = tk.Listbox(panel, exportselection=False, height=10)
        names.pack(fill='both', expand=True)
        def refresh_lists():
            names.delete(0, 'end')
            for name in self._all_named_favorites():
                count = sum(name.casefold() in {x.casefold() for x in groups_for(c)} for c in self.channels)
                names.insert('end', f'{name}  ({count})')
        def selected_name():
            selected = names.curselection()
            all_names = self._all_named_favorites()
            return all_names[selected[0]] if selected and selected[0] < len(all_names) else None
        def apply_membership(add):
            indexes = self.selected_indices()
            if not indexes:
                messagebox.showinfo('Seçim gerekli', 'Önce ana tablodan kanal seçin.', parent=win); return
            name = selected_name() if not add else simpledialog.askstring('Favori listesi',
                    'Liste adı (yeni veya var olan):', parent=win)
            if not name: return
            try: proposed, count = edit_membership(self.channels, indexes, name, add=add)
            except ValueError as exc:
                messagebox.showerror('Favori listesi', str(exc), parent=win);return
            if not count:return
            if not messagebox.askyesno('Favori düzenlemesini onayla',
                    f'{count} kanal {name} listesine '+('eklenecek.' if add else 'listesinden çıkarılacak.')+
                    '\nBu işlem Ctrl+Z ile geri alınabilir. Devam?',parent=win):return
            self.channels = proposed;self._record_channel_edit();refresh_lists()
        def rename():
            name = selected_name()
            if name is None:return
            new = simpledialog.askstring('Favori listesini yeniden adlandır', 'Yeni ad:', initialvalue=name,parent=win)
            if not new:return
            try: proposed, changed = rename_group(self.channels, name, new)
            except ValueError as exc:
                messagebox.showerror('Liste adı',str(exc),parent=win);return
            if changed or name.casefold() in {n.casefold() for n in self.ui_settings['empty_favorites']}:
                if messagebox.askyesno('Onay',f'{changed} kanalın liste adı değişecek. Devam?',parent=win):
                    names = [new if n.casefold() == name.casefold() else n for n in self.ui_settings['empty_favorites']]
                    try:
                        self._save_ui_preferences(empty_favorites=names)
                    except (OSError, ValueError) as exc:
                        messagebox.showerror('Liste kaydedilemedi',str(exc),parent=win);return
                    self.channels=proposed
                    if changed:self._record_channel_edit()
                    else:self.refresh()
                    refresh_lists()
        def show_selected():
            name=selected_name()
            if name is None:return
            # Show list results as a read-only report without changing filters or channel data.
            lines=[f'{i+1}. {c.name}' for i,c in enumerate(self.channels)
                   if name.casefold() in {x.casefold() for x in groups_for(c)}]
            self._show_readonly_report('Favoriler — '+name, '\n'.join(lines) or 'Bu liste boş.')
        def create_empty():
            proposed = simpledialog.askstring('Boş favori listesi','Yeni liste adı:',parent=win)
            if proposed is None:return
            try:
                name=validate_name(proposed)
                names=self._all_named_favorites()
                if any(name.casefold()==n.casefold() for n in names):
                    raise ValueError('Bu adla bir favori listesi zaten var.')
                self._save_ui_preferences(empty_favorites=self.ui_settings['empty_favorites']+[name])
            except (OSError, ValueError) as exc:
                messagebox.showerror('Liste oluşturulamadı',str(exc),parent=win);return
            self.refresh();refresh_lists()
        def delete_empty():
            name=selected_name()
            if name is None:return
            if any(name.casefold() in {g.casefold() for g in groups_for(c)} for c in self.channels):
                messagebox.showwarning('Liste dolu','Listeyi silmeden önce kanalları bu listeden çıkarın.',parent=win)
                return
            if not messagebox.askyesno('Boş listeyi sil',f'{name} adlı boş liste silinsin mi?',parent=win):return
            try:
                self._save_ui_preferences(empty_favorites=[n for n in self.ui_settings['empty_favorites'] if n.casefold()!=name.casefold()])
            except (OSError, ValueError) as exc:
                messagebox.showerror('Liste silinemedi',str(exc),parent=win);return
            self.refresh();refresh_lists()
        buttons=ttk.Frame(panel);buttons.pack(fill='x',pady=(12,0))
        ttk.Button(buttons,text='Boş Liste Oluştur',command=create_empty).pack(side='left',padx=2)
        ttk.Button(buttons,text='Boş Liste Sil',command=delete_empty).pack(side='left',padx=2)
        buttons_secondary=ttk.Frame(panel);buttons_secondary.pack(fill='x',pady=(5,0))
        ttk.Button(buttons_secondary,text='Seçilenleri Ekle',command=lambda:apply_membership(True)).pack(side='left',padx=2)
        ttk.Button(buttons_secondary,text='Çıkar',command=lambda:apply_membership(False)).pack(side='left',padx=2)
        ttk.Button(buttons_secondary,text='Adlandır',command=rename).pack(side='left',padx=2)
        ttk.Button(buttons_secondary,text='Göster',command=show_selected).pack(side='left',padx=2)
        ttk.Button(buttons_secondary,text='Kapat',command=win.destroy).pack(side='right',padx=2)
        refresh_lists()

    def import_new(self):
        if not self.channels:
            messagebox.showinfo('Eski liste gerekli','Önce mevcut kanal listenizi açın.');return
        path=filedialog.askopenfilename(title='Yeni taranmış listeyi seçin',
                filetypes=[('Listeler','*.m3u *.m3u8 *.csv *.json *.tar')])
        if not path:return
        try:
            fresh=load_file(path)
            conflicts=plan_merge(self.channels,fresh)
        except Exception as exc:
            messagebox.showerror('Karşılaştırılamadı',str(exc));return
        decisions={key:'keep' for key in conflicts}
        if conflicts:
            dialog=tk.Toplevel(self);self.after_idle(lambda d=dialog:self._theme_dialog(d));dialog.title('Birleştirme — Belirsiz Kimlikler')
            dialog.geometry('700x460');dialog.transient(self);dialog.grab_set()
            pane=ttk.Frame(dialog,padding=12);pane.pack(fill='both',expand=True)
            ttk.Label(pane,text=f'{len(conflicts)} kimlik belirsiz. Varsayılan: eski kayıtları koru.',
                      wraplength=650).pack(anchor='w')
            ttk.Label(pane,text='Aşağıdan bir kimlik seçip yeni kayıtların ayrıca eklenmesine izin verebilirsiniz.\n'
                      'Hiçbir eski kayıt otomatik silinmez ve özgün dosyalara yazılmaz.',wraplength=650).pack(anchor='w',pady=7)
            conflict_list=tk.Listbox(pane,exportselection=False);conflict_list.pack(fill='both',expand=True)
            def label(idx):
                key=conflicts[idx]
                old_count=sum(ch.identity()==key for ch in self.channels)
                new_count=sum(ch.identity()==key for ch in fresh)
                return ('EKLE' if decisions[key]=='append' else 'KORU')+f' | {key} (eski: {old_count}, yeni: {new_count})'
            def redraw():
                for i in range(len(conflicts)):
                    if i<conflict_list.size():conflict_list.delete(i)
                    conflict_list.insert(i,label(i))
            redraw()
            def decision(value):
                current=conflict_list.curselection()
                if not current:return
                idx=current[0];decisions[conflicts[idx]]=value
                conflict_list.delete(idx);conflict_list.insert(idx,label(idx));conflict_list.selection_set(idx)
            state={'confirmed':False}
            def confirm():state['confirmed']=True;dialog.destroy()
            actions=ttk.Frame(pane);actions.pack(fill='x',pady=8)
            ttk.Button(actions,text='Mevcutları Koru',command=lambda:decision('keep')).pack(side='left')
            ttk.Button(actions,text='Yeni Kayıtları Ayrı Ekle',command=lambda:decision('append')).pack(side='left',padx=5)
            ttk.Button(actions,text='Vazgeç',command=dialog.destroy).pack(side='right')
            ttk.Button(actions,text='Kararları Onayla',command=confirm).pack(side='right',padx=6)
            self.wait_window(dialog)
            if not state['confirmed']:return
        try:proposed,summary=resolve_merge(self.channels,fresh,decisions)
        except ValueError as exc:messagebox.showerror('Birleştirme',str(exc));return
        if proposed==self.channels:
            messagebox.showinfo('Değişiklik yok','Birleştirilecek yeni bilgi bulunamadı.',parent=self);return
        if messagebox.askyesno('Birleştirme önizlemesi',
                f"Yeni kanal: {summary['added']}\nAdresi/logosu güncellenen: {summary['updated']}\n"
                f"İncelenen belirsiz kimlik: {summary['conflicts']}\n"
                'Mevcut kayıtlar, sıralama ve favoriler korunur.\n'
                'Değişiklikler yalnızca bellekte uygulanır ve Ctrl+Z ile geri alınabilir. Devam?',parent=self):
            self.channels=proposed;self._update_cas_options();self._record_channel_edit()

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
        self.active_view=('all','')
        if refresh:self.refresh()

    def sort_quality(self):
        if not self.channels:return
        order={'8K':0,'4K':1,'FHD':2,'HD':3,'SD':4,'Radyo':5,'Bilinmiyor':6}
        if not messagebox.askyesno('Kaliteye göre sırala',
                'Kanallar kategoriler içinde 8K → 4K → FHD → HD → SD → Radyo sırasına dizilecek. Bu işlem mevcut sıralamayı değiştirir. Devam?'):
            return
        cats={cat:i for i,cat in enumerate(self.categories)}
        self.channels.sort(key=lambda c:(cats.get(c.group,len(cats)),order.get(format_quality(c)[0],7)))
        self._record_channel_edit()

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
        self._record_channel_edit()

    def _show_readonly_report(self, title, body):
        """Show a non-destructive, scrollable analysis report."""
        dialog = tk.Toplevel(self)
        self.after_idle(lambda d=dialog:self._theme_dialog(d))
        dialog.title(title)
        dialog.geometry('760x520')
        dialog.minsize(420, 260)
        dialog.transient(self)
        frame = ttk.Frame(dialog, padding=12)
        frame.pack(fill='both', expand=True)
        ttk.Label(frame, text=title, font=('Segoe UI', 13, 'bold')).pack(anchor='w', pady=(0, 8))
        text_widget = tk.Text(frame, wrap='word', font=('Consolas', 10), undo=False)
        scroll = ttk.Scrollbar(frame, command=text_widget.yview)
        text_widget.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        text_widget.pack(fill='both', expand=True)
        text_widget.insert('1.0', body)
        text_widget.configure(state='disabled')
        buttons = ttk.Frame(dialog, padding=(12, 0, 12, 12))
        buttons.pack(fill='x')
        ttk.Button(buttons, text='Raporu Kopyala', command=lambda: (
            self.clipboard_clear(), self.clipboard_append(body))).pack(side='left')
        ttk.Button(buttons, text='Kapat', command=dialog.destroy).pack(side='right')

    def show_change_report(self):
        if not self.channels and not self.analysis_baseline:
            messagebox.showinfo('Değişiklik raporu', 'Önce bir liste açın.', parent=self)
            return
        report = list_changes(self.analysis_baseline, self.channels)
        labels = (('added', 'Eklenen'), ('removed', 'Çıkarılan'),
                  ('moved', 'Yeri değişen'), ('modified', 'Bilgisi değişen'),
                  ('ambiguous', 'Kimliği belirsiz / tekrar eden'))
        lines = ['Liste açıldığı veya en son kaydedildiği andan itibaren farklar.',
                 'Bu rapor hiçbir kanalı değiştirmez.\n']
        for key, label in labels:
            values = report[key]
            lines.append(f'{label}: {len(values)}')
            lines.extend(f'  • {value}' for value in values[:200])
            if len(values) > 200:
                lines.append(f'  ... ve {len(values)-200} kayıt daha')
            lines.append('')
        self._show_readonly_report('ZapSnap — Değişiklik Raporu', '\n'.join(lines))

    def show_duplicate_report(self):
        if not self.channels:
            messagebox.showinfo('Çift kayıt analizi', 'Önce bir liste açın.', parent=self)
            return
        matches = duplicate_candidates(self.channels, limit=300)
        lines = [f'Olası çift kayıt çifti (en fazla 300 gösterilir): {len(matches)}',
                 'Aynı isim tek başına silme/birleştirme gerekçesi değildir.',
                 'Bu rapor yalnızca inceleme içindir; kanallar silinmez.\n']
        for match in matches[:300]:
            first, second = match['indexes']
            evidence = ', '.join(match['evidence'])
            lines.append(f'{first+1}. {self.channels[first].name}  ↔  '
                         f'{second+1}. {self.channels[second].name}  [{evidence}]')
        if len(matches) > 300:
            lines.append(f'... ve {len(matches)-300} çift daha')
        self._show_readonly_report('ZapSnap — Çift Kayıt Adayları', '\n'.join(lines))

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
        self._record_channel_edit()

    def manage_categories(self):
        win=tk.Toplevel(self)
        self.after_idle(lambda d=win:self._theme_dialog(d))
        win.title('ZapSnap — Kategori Şablonu')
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
            try:self._commit_preferences({'template': list(cats)})
            except (OSError, ValueError) as ex:messagebox.showerror('Kaydedilemedi',str(ex),parent=win);return
            self.filter_group=None;self.active_view=('all','');win.destroy();self.refresh()
            messagebox.showinfo('Kaydedildi','Kategori şablonu kalıcı olarak saklandı.')
        ttk.Button(panel,text='Varsayılan Şablonu Kaydet',command=save).pack(fill='x')

    def undo_category_template(self):
        """Compatibility alias: template shares the unified timeline."""
        return self._apply_unified_history(True)

    def redo_category_template(self):
        return self._apply_unified_history(False)

    def close_app(self):
        if not self._replace_warning():return False
        self._clear_recovery()
        self.destroy()
        return True


if __name__=='__main__':
    app=App()
    from src.updates.update_ui import install_tk
    from src.updates.update_config import CONFIG
    from src.updates import release_updater
    import sys
    app.update_button=install_tk(app,CONFIG,release_updater,close_for_update=app.close_app,auto_check=getattr(sys,'frozen',False))
    if '--smoke-test' in sys.argv:
        report=Path(sys.argv[sys.argv.index('--smoke-test')+1])
        app.withdraw();app.update_idletasks()
        report.write_text(json.dumps(dict(version=CONFIG['version'],channels=len(app.channels),updater=bool(app.update_button.winfo_exists()))),encoding='utf-8')
        app.destroy()
    else:
        app.mainloop()
