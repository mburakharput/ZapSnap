"""TV Kanal Düzenleyici v0.4 — güvenli kanal düzenleme prototipi."""
import csv
import json
import os
import re
import shutil
import tempfile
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

APP_TITLE = 'TV Kanal Düzenleyici v0.4'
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


def load_file(path):
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix in ('.m3u', '.m3u8'):
        return load_m3u(p)
    if suffix == '.json':
        rows = json.loads(p.read_text(encoding='utf-8-sig'))
        if not isinstance(rows, list):
            raise ValueError('JSON kök öğesi kanal dizisi olmalı.')
        return [Channel(**{k: v for k, v in row.items() if k in Channel.__dataclass_fields__}) for row in rows]
    if suffix == '.csv':
        with p.open(encoding='utf-8-sig', newline='') as f:
            return [Channel(name=r.get('name',''), url=r.get('url',''), tvg_id=r.get('tvg_id',''),
                group=r.get('group',''), logo=r.get('logo',''),
                favorite=str(r.get('favorite','')).lower() in ('true','1','yes'),
                attrs=json.loads(r.get('attrs') or '{}')) for r in csv.DictReader(f)]
    raise ValueError('Desteklenen biçimler: M3U, M3U8, CSV, JSON.')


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
    'Yerel Kanallar', 'Dini Kanallar', 'Radyo', 'Diğer']
CATEGORY_KEYWORDS = {
    'Spor Kanalları': ['spor', 'sport', 'football', 'futbol', 'beinsports', 'eurosport', 'aspor', 'ssport'],
    'Haber Kanalları': ['haber', 'news', 'cnnturk', 'ntv', 'haberturk', 'ahaber', 'halktv', 'tele1'],
    'Çocuk Kanalları': ['cocuk', 'kids', 'minika', 'cartoon', 'disney', 'baby', 'nickelodeon'],
    'Müzik Kanalları': ['muzik', 'music', 'kralpop', 'powerturk', 'dreamturk', 'numberone'],
    'Belgesel': ['belgesel', 'documentary', 'discovery', 'natgeo', 'history', 'animalplanet'],
    'Sinema ve Dizi': ['sinema', 'cinema', 'movie', 'film', 'dizi', 'series'],
    'Dini Kanallar': ['diyanet', 'kur an', 'kuran', 'ilahiyat'],
    'Yerel Kanallar': ['yerel', 'local'],
    'Ulusal Kanallar': ['trt1', 'atv', 'kanald', 'showtv', 'nowtv', 'startv', 'tv8'],
}

def norm_name(value):
    import unicodedata
    value = unicodedata.normalize('NFKD', value.casefold())
    value = ''.join(ch for ch in value if not unicodedata.combining(ch))
    return ''.join(ch for ch in value if ch.isalnum())


def guess_category(channel, categories):
    if channel.group and channel.group.strip() in categories:
        return channel.group.strip(), 'Dosyadan'
    name = norm_name(channel.name)
    if not name:
        return 'Diğer', 'Belirsiz'
    for group, words in CATEGORY_KEYWORDS.items():
        if group in categories and any(norm_name(w) in name for w in words):
            return group, 'Adından tahmin'
    return 'Diğer', 'Belirsiz'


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
        ('Paket', field_value(channel, 'package'))]
    return '\n'.join(f'{key}: {value or "—"}' for key, value in keys)


def read_categories():
    if CONFIG_PATH.exists():
        data = json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
        cats = data.get('categories')
        if isinstance(cats, list) and cats and all(isinstance(x, str) and x.strip() for x in cats):
            return list(dict.fromkeys(cats))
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


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry('1330x790')
        self.minsize(970,590)
        self.channels = []
        try:
            self.categories = read_categories()
        except Exception:
            self.categories = list(DEFAULT_CATEGORIES)
        self.path = None
        self.status = tk.StringVar(value='Bir kanal listesi açın veya örnek listeyi yükleyin.')
        self.search = tk.StringVar()
        self.search.trace_add('write', lambda *_: self.refresh())
        self.filter_group = None
        self.encryption_filter = tk.StringVar(value="Tümü")
        self.cas_filter = tk.StringVar(value="Tümü")
        self.show_satellite = tk.BooleanVar(value=True)
        self.show_frequency = tk.BooleanVar(value=True)
        self.dirty = False
        self.images = {}
        self.logo_jobs = queue.Queue()
        self.logo_busy = False
        self.catalog = []
        self._load_catalog()
        self._make_ui()
        self.protocol('WM_DELETE_WINDOW', self.close_app)
        self.after(400, self._poll_logo_jobs)
        self.after(1500, self._auto_logo_check)

    def _make_ui(self):
        style = ttk.Style(self)
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('Treeview', rowheight=34, font=('Segoe UI',10))
        style.configure('Treeview.Heading', font=('Segoe UI',10,'bold'))
        self.configure(bg='#f2f5f9')
        top = ttk.Frame(self,padding=10)
        top.pack(fill='x')
        ttk.Label(top, text='📺 TV Kanal Düzenleyici', font=('Segoe UI',17,'bold')).pack(side='left',padx=(0,20))
        for label, fn in [('📂 Aç',self.open_file),('Örnek Liste',self.load_demo),
                          ('Karşılaştır',self.import_new),('💾 Farklı Kaydet',self.export),
                          ('Kategoriler',self.manage_categories),('Logoları Güncelle',self.update_catalog)]:
            ttk.Button(top,text=label,command=fn).pack(side='left',padx=3)
        searchbar = ttk.Frame(self,padding=(12,4,12,8))
        searchbar.pack(fill='x')
        ttk.Label(searchbar,text='Kanal ara:').pack(side='left')
        ttk.Entry(searchbar,textvariable=self.search,width=36).pack(side='left',padx=(7,15))
        for txt,fn in [('↑',lambda:self.move(-1)),('↓',lambda:self.move(1)),
                       ('Favori ★',self.toggle_favorite),('Otomatik Grupla',self.auto_group),
                       ('Şablona Göre Sırala',self.sort_categories)]:
            ttk.Button(searchbar,text=txt,command=fn).pack(side='left',padx=3)
        filterbar=ttk.Frame(self,padding=(12,0,12,8));filterbar.pack(fill='x')
        ttk.Label(filterbar,text='Şifre durumu:').pack(side='left')
        status_box=ttk.Combobox(filterbar,textvariable=self.encryption_filter,values=['Tümü','Şifresiz','Şifreli','Bilinmiyor'],state='readonly',width=13)
        status_box.pack(side='left',padx=(6,12));status_box.bind('<<ComboboxSelected>>',lambda _:self.refresh())
        ttk.Label(filterbar,text='Şifre sistemi:').pack(side='left')
        self.cas_box=ttk.Combobox(filterbar,textvariable=self.cas_filter,values=['Tümü'],state='readonly',width=17)
        self.cas_box.pack(side='left',padx=(6,14));self.cas_box.bind('<<ComboboxSelected>>',lambda _:self.refresh())
        ttk.Checkbutton(filterbar,text='Uydu sütunu',variable=self.show_satellite,command=self._toggle_columns).pack(side='left',padx=8)
        ttk.Checkbutton(filterbar,text='Frekans sütunu',variable=self.show_frequency,command=self._toggle_columns).pack(side='left',padx=8)
        layout = ttk.Panedwindow(self,orient='horizontal')
        layout.pack(fill='both',expand=True,padx=10,pady=4)
        left = ttk.Frame(layout,padding=8)
        middle = ttk.Frame(layout,padding=6)
        right = ttk.Frame(layout,padding=12)
        layout.add(left,weight=1)
        layout.add(middle,weight=5)
        layout.add(right,weight=2)
        ttk.Label(left,text='KATEGORİLER',font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(4,10))
        self.cat_list=tk.Listbox(left,exportselection=False,font=('Segoe UI',10),activestyle='none')
        self.cat_list.pack(fill='both',expand=True)
        self.cat_list.bind('<<ListboxSelect>>',self._select_category)
        ttk.Button(left,text='Kategori şablonunu düzenle',command=self.manage_categories).pack(fill='x',pady=10)
        ttk.Label(middle,text='KANAL LİSTESİ',font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(4,10))
        list_area=ttk.Frame(middle)
        list_area.pack(fill='both',expand=True)
        cols=('no','favorite','name','quality','group','satellite','frequency','encryption','cas')
        self.tree=ttk.Treeview(list_area,columns=cols,show='headings',selectmode='extended')
        for key,title,width in [('no','No',45),('favorite','★',35),('name','Kanal',235),
                                 ('quality','Kalite',100),('group','Kategori',155),
                                  ('satellite','Uydu',115),('frequency','Frekans MHz',115),
                                  ('encryption','Durum',100),('cas','Şifreleme Sistemi',160)]:
            self.tree.heading(key,text=title)
            self.tree.column(key,width=width,minwidth=40,stretch=key in ('name','group'))
        self.tree.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(list_area,orient='vertical',command=self.tree.yview)
        scroll.pack(side='right',fill='y')
        self.tree.configure(yscrollcommand=scroll.set)
        hscroll=ttk.Scrollbar(middle,orient='horizontal',command=self.tree.xview)
        hscroll.pack(fill='x');self.tree.configure(xscrollcommand=hscroll.set)
        self.tree.bind('<<TreeviewSelect>>',lambda _:self.show_detail())
        self.tree.bind('<ButtonPress-1>',self.drag_start,add='+')
        self.tree.bind('<ButtonRelease-1>',self.drag_end,add='+')
        self.tree.bind('<Double-1>',lambda _:self.edit())
        ttk.Label(middle,text='Ctrl/Shift ile çoklu seçim • Kanalları sürükleyerek sırala',foreground='#526379').pack(anchor='w',pady=(8,0))
        ttk.Label(right,text='KANAL AYRINTILARI',font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(4,12))
        self.logo_label=ttk.Label(right,text='Logo yok',anchor='center')
        self.logo_label.pack(fill='x',pady=(0,10),ipady=16)
        self.detail_name=tk.StringVar()
        self.detail_group=tk.StringVar()
        self.detail_logo=tk.StringVar()
        self.detail_id=tk.StringVar()
        self.detail_url=tk.StringVar()
        self.detail_quality=tk.StringVar(value='Kalite: —')
        for heading,var in [('Kanal adı',self.detail_name),('Kategori',self.detail_group),
                            ('Kanal kimliği',self.detail_id),('Logo adresi (HTTPS)',self.detail_logo),
                            ('Yayın adresi',self.detail_url)]:
            ttk.Label(right,text=heading).pack(anchor='w',pady=(8,2))
            ttk.Entry(right,textvariable=var).pack(fill='x')
        ttk.Label(right,textvariable=self.detail_quality,foreground='#435673').pack(anchor='w',pady=(12,8))
        self.detail_encryption=tk.StringVar(value='Şifreleme: —')
        ttk.Label(right,textvariable=self.detail_encryption,wraplength=245,foreground='#435673').pack(anchor='w',pady=(0,8))
        ttk.Label(right,text='UYDU VE FREKANS BİLGİLERİ',font=('Segoe UI',9,'bold')).pack(anchor='w',pady=(3,3))
        self.technical_text=tk.Text(right,height=9,width=26,wrap='word',font=('Segoe UI',9),state='disabled')
        self.technical_text.pack(fill='x',pady=(0,8))
        ttk.Button(right,text='Seçili Kanalı Kaydet',command=self.apply_detail).pack(fill='x',pady=(2,8))
        ttk.Button(right,text='Seçilenleri Kategoriye Taşı',command=self.batch_group).pack(fill='x')
        ttk.Button(right,text='Seçilenlere Logo Eşleştir',command=self.match_selected_logos).pack(fill='x',pady=8)
        ttk.Label(right,text='Logo: PNG dosyaları önizlenir. SVG/JPG adresleri kaydedilir, önizlenmez.',
                  wraplength=220,foreground='#526379').pack(anchor='w',pady=8)
        ttk.Label(self,textvariable=self.status,anchor='w',padding=10).pack(fill='x')
        self._refresh_categories()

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

    def _toggle_columns(self):
        hidden=[]
        if not self.show_satellite.get(): hidden.append('satellite')
        if not self.show_frequency.get(): hidden.append('frequency')
        self.tree.configure(displaycolumns=[x for x in self.tree['columns'] if x not in hidden])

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
        if self.cas_filter.get() not in options:self.cas_filter.set('Tümü')

    def refresh(self,update_categories=True):
        previous=self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        term=self.search.get().casefold()
        for i,c in enumerate(self.channels):
            if self.filter_group=='__favorites__' and not c.favorite:continue
            if self.filter_group not in (None,'__favorites__') and c.group!=self.filter_group:continue
            if term and term not in (' '.join([c.name,c.group,c.tvg_id,satellite_display(c),field_value(c,'frequency_mhz')])).casefold():continue
            state,cas=encryption_info(c)
            if self.encryption_filter.get()!='Tümü' and self.encryption_filter.get()!=state:continue
            cas_wanted=self.cas_filter.get()
            if cas_wanted!='Tümü' and cas_wanted.casefold() not in [x.casefold() for x in ([cas]+[v.strip() for v in re.split(r'[,;/+]',cas)])]:continue
            q,source=format_quality(c)
            short='?' if source=='Ölçülmedi' else '≈' if source=='İsimden tahmin' else ''
            self.tree.insert('','end',iid=str(i),values=(i+1,'★' if c.favorite else '',c.name,short+q,c.group,
                 satellite_display(c),field_value(c,'frequency_mhz') or '—',state,cas))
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
        self.dirty=True
        self.refresh()
        self.tree.selection_set(str(i))
        self.show_detail()

    def batch_group(self):
        indices=self.selected_indices()
        if not indices:return
        group=simpledialog.askstring('Toplu kategori değişikliği','Kategori adı:',initialvalue=self.channels[indices[0]].group,parent=self)
        if group is None:return
        for i in indices:self.channels[i].group=group.strip()
        self.dirty=True;self.refresh()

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

    def open_file(self):
        path=filedialog.askopenfilename(filetypes=[('Desteklenen dosyalar','*.m3u *.m3u8 *.csv *.json'),('Tüm dosyalar','*.*')])
        if not path or not self._replace_warning():return
        try:new=load_file(path)
        except Exception as exc:messagebox.showerror('Dosya açılamadı',str(exc));return
        self.channels,self.path=new,path;self.dirty=False;self.filter_group=None;self._update_cas_options();self.refresh()

    def load_demo(self):
        if not self._replace_warning():return
        self.channels=[Channel('TRT 1 HD','https://example.invalid/trt1','TRT1.tr','Ulusal Kanallar'),
                       Channel('Kanal D HD','https://example.invalid/kanald','KanalD.tr','Ulusal Kanallar'),
                       Channel('TRT Spor','https://example.invalid/trtspor','TRTSpor.tr','Spor Kanalları'),
                       Channel('TRT Çocuk SD','https://example.invalid/cocuk','TRTCocuk.tr','Çocuk Kanalları'),
                       Channel('TRT Müzik','https://example.invalid/muzik','TRTMuzik.tr','Müzik Kanalları')]
        self.path=None;self.dirty=False;self.filter_group=None;self._update_cas_options();self.refresh()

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
        path=filedialog.askopenfilename(title='Yeni taranmış listeyi seçin',filetypes=[('Listeler','*.m3u *.m3u8 *.csv *.json')])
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

    def auto_group(self):
        if not self.channels:return
        suggestions=[(c,*guess_category(c,self.categories)) for c in self.channels]
        changes=[(c,g,reason) for c,g,reason in suggestions if c.group!=g]
        confident=sum(reason!='Belirsiz' for _,_,reason in changes)
        if not messagebox.askyesno('Otomatik gruplandırma',
            f'{len(changes)} kanalın kategorisi değişebilir.\n{confident} eşleşme mevcut grup/ad ipuçlarına dayalı.\n\n'
            'Belirsizler Diğer grubuna gider. Manuel tercihlerin üzerine yazılabilir. Devam?'):
            return
        for c,g,_ in changes:c.group=g
        self.dirty=True;self.refresh()

    def sort_categories(self):
        if not self.channels:return
        rank={name:i for i,name in enumerate(self.categories)}
        if not messagebox.askyesno('Şablona göre sırala','Kanallar kategori sırasına göre gruplanacak. Mevcut kategori içi sıra korunur. Devam?'):
            return
        self.channels.sort(key=lambda c:rank.get(c.group,len(rank)))
        self.dirty=True;self.refresh()

    def manage_categories(self):
        win=tk.Toplevel(self)
        win.title('Kategori Şablonu — v0.3')
        win.geometry('540x470');win.transient(self);win.grab_set()
        panel=ttk.Frame(win,padding=14);panel.pack(fill='both',expand=True)
        ttk.Label(panel,text='Varsayılan kategori sırası',font=('Segoe UI',11,'bold')).pack(anchor='w')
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
        if self._replace_warning():self.destroy()


if __name__=='__main__':
    App().mainloop()
