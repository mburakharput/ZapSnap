"""Read-only channel importers, selected schemas verified with public device exports.
No device-format writer. Source bytes are never modified on disk.
"""
from contextlib import contextmanager
import csv
import base64
import hashlib
import io
import json
import re
import sqlite3
import tarfile
import zipfile
from pathlib import Path, PurePosixPath
from src.devices.zapsnap_device_readers import Reader, run_reader
from src.devices import samsung_scm, lg_binary_tll, satcodx, grundig_config, lg_satellite_tll, cmdb_analog, chmax, philips_channelmap, toshiba_chmgt, toshiba_settings, sony_new, philips_binary, philips_legacy_binary, philips_map30_bundle, dvbviewer_ini, philips_repair_xml
from src.devices.hisense_servicelist import matches as matches_servicelist, read_servicelist, FAMILY as SERVICELIST_FAMILY
from src.devices.panasonic_svl import MAGIC as PANASONIC_MAGIC, FAMILY as PANASONIC_FAMILY, read_svl
from src.devices.zapsnap_philips_readers import matches_mtk, read_mtk, matches_android_tv, read_android_tv, attach_mtk_favorites, attach_android_favorites
import xml.etree.ElementTree as ET

LIMIT = 64 * 1024 * 1024
MAX_ROWS = 50000


def raw_json(value):
    if isinstance(value, bytes):
        return {'hex': value.hex()}
    if isinstance(value, dict):
        return {k: raw_json(v) for k,v in value.items()}
    return value


def number(value, default=0):
    try: return int(value)
    except (TypeError, ValueError): return default


def plain(value):
    if value is None: return ''
    if isinstance(value, bytes): return value.decode('utf-8', errors='replace').rstrip('\0')
    return str(value).rstrip('\0')


def dvb_name(data):
    """Common explicitly tagged DVB encodings; untagged UTF-8 or Latin-1 fallback.
    Original bytes are always retained alongside display text.
    """
    if not isinstance(data, bytes): return plain(data)
    data=data.rstrip(b'\0')
    encoding='utf-8'
    if data[:1]==b'\x15': data=data[1:]
    elif data[:1]==b'\x11': data=data[1:];encoding='utf-16-be'
    elif data[:1]==b'\x10' and len(data)>=3 and data[1]==0:
        encoding='iso8859-'+str(data[2]);data=data[3:]
    elif data and 1<=data[0]<=11:
        encoding='iso8859-'+str(data[0]+4);data=data[1:]
    try: return data.decode(encoding)
    except (UnicodeError,LookupError): return data.decode('latin-1')


def channel(name, family, record_id, raw, **attrs):
    info={'source_format':family,'source_record_id':str(record_id),
          'source_raw':raw_json(raw),'encryption':'unknown','favorite_state':'unknown'}
    info.update(attrs)
    if number(info.get('service_type'))==2: info['broadcast_format']='RD'
    return {'name':name,'tvg_id':f'{family}:{record_id}','favorite':bool(info.get('favorites')),'attrs':info}


def finish(rows, family):
    if not rows: raise ValueError(f'{family}: kanal kaydı bulunamadı.')
    if len(rows)>MAX_ROWS: raise ValueError('Kanal sayısı sınırı aşıldı.')
    for index,row in enumerate(rows,1): row['attrs']['source_order']=index
    return rows, family


def safe_members(blob, kind):
    members={};total=0
    if kind=='zip':
        archive=zipfile.ZipFile(io.BytesIO(blob))
        entries=((m.orig_filename,m.file_size,m.is_dir(),m) for m in archive.infolist())
    else:
        archive=tarfile.open(fileobj=io.BytesIO(blob),mode='r:')
        entries=((m.name,m.size,m.isdir(),m) for m in archive)
    with archive:
        for index,(name,size,is_dir,member) in enumerate(entries):
            if index>=512: raise ValueError('Arşiv üye sayısı sınırı aşıldı.')
            path=PurePosixPath(name)
            if path.is_absolute() or '..' in path.parts or '\\' in name or ':' in name:
                raise ValueError('Güvensiz arşiv yolu.')
            if kind=='tar' and not (member.isfile() or member.isdir()): raise ValueError('Özel arşiv üyesi desteklenmiyor.')
            if kind=='zip' and ((member.external_attr >> 16)&0o170000)==0o120000: raise ValueError('Arşiv bağlantısı desteklenmiyor.')
            if is_dir: continue
            total+=size
            if size>LIMIT or total>LIMIT: raise ValueError('Arşiv açılmış boyut sınırı aşıldı.')
            key=str(path)
            if key in members: raise ValueError('Yinelenen arşiv dosyası.')
            stream=archive.open(member) if kind=='zip' else archive.extractfile(member)
            with stream: data=stream.read(LIMIT+1)
            if len(data)!=size: raise ValueError('Eksik arşiv dosyası.')
            members[key]=data
    return members


@contextmanager
def memory_db(blob):
    if not blob.startswith(b'SQLite format 3\0'): raise ValueError('SQLite başlığı bulunamadı.')
    # Normalize WAL flags only on the private memory copy of standalone exports.
    copy=blob[:18]+b'\x01\x01'+blob[20:]
    conn=sqlite3.connect(':memory:')
    try:
        conn.deserialize(copy)
        conn.text_factory=bytes
        conn.row_factory=sqlite3.Row
        conn.execute('PRAGMA trusted_schema=OFF')
        conn.execute('PRAGMA query_only=ON')
        conn.set_progress_handler(lambda: 1, 10000000)
        yield conn
    finally:
        conn.close()


def records(conn,table):
    if not re.fullmatch(r'[A-Za-z0-9_]+',table): raise ValueError('Geçersiz tablo adı.')
    cur=conn.execute('SELECT * FROM "'+table+'"')
    result=cur.fetchmany(MAX_ROWS+1)
    if len(result)>MAX_ROWS: raise ValueError('Tablo kayıt sınırı aşıldı.')
    return [dict(r) for r in result]


def tables(conn):
    return {plain(r[0]) for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def samsung_name(value):
    if not isinstance(value,bytes): return plain(value)
    # Samsung stores byte-swapped UTF-16 code units inside UTF-8 TEXT.
    text=value.decode('utf-8',errors='strict').rstrip('\0')
    return text.encode('utf-16-be',errors='surrogatepass').decode('utf-16-le',errors='replace').rstrip('\0')


def samsung_db(blob, scope):
    with memory_db(blob) as c:
        names=tables(c)
        if not {'SRV','SRV_DVB','CHNL'}<=names: raise ValueError('Desteklenmeyen Samsung veritabanı şeması (DVB bekleniyor).')
        channels={r['chId']:r for r in records(c,'CHNL')}
        dvb={r['srvId']:r for r in records(c,'SRV_DVB')}
        favorites={}
        if 'SRV_FAV' in names:
            for f in records(c,'SRV_FAV'): favorites.setdefault(f['srvId'],[]).append({'list':f['fav'],'position':f['pos']})
        rows=[]
        for r in records(c,'SRV'):
            if r.get('elim') or r['srvId'] not in dvb: continue
            ch=channels.get(r['chId'])
            if ch is None: raise ValueError('Samsung: kanal referansı eksik.')
            d=dvb[r['srvId']]
            rows.append(channel(samsung_name(r['srvName']),'samsung-tizen',f'{scope}:{r["srvId"]}',{'service':r,'dvb':raw_json(d),'channel':raw_json(ch)},
                device_program_number=r['major'],service_id=r['progNum'],service_type=r['srvType'],
                frequency_mhz=number(ch.get('freq'))/1000,transport_stream_id=r.get('tsid'),original_network_id=d.get('onid'),
                video_pid=r.get('vidPid'),encryption='scrambled' if r.get('scrambled') else 'FTA',
                favorites=favorites.get(r['srvId'],[]),favorite_state='known',source_list=scope))
        rows.sort(key=lambda r:number(r['attrs']['device_program_number']))
        return rows


def tcl_db(blob):
    with memory_db(blob) as c:
        if not {'PrograminfoTbl','MuxInfoTbl','AtrributeTbl'}<=tables(c): raise ValueError('TCL DtvData şeması desteklenmiyor.')
        mux={r['u16MuxTblID']:r for r in records(c,'MuxInfoTbl')}
        attributes={r['u32Index']:r for r in records(c,'AtrributeTbl')}
        rows=[]
        for r in records(c,'PrograminfoTbl'):
            a=attributes.get(r['u32Index'],{})
            if a.get('IsDelete'): continue
            m=mux.get(r['u16MuxTblID'])
            if m is None: raise ValueError('TCL: transponder referansı eksik.')
            rows.append(channel(dvb_name(r['ServiceName']),'tcl-dtvdata',r['u32Index'],{'program':r,'attributes':raw_json(a),'mux':raw_json(m)},
                device_program_number=r['ProgNum'],service_id=r['ServiceID'],service_type=a.get('RealServiceType'),
                source_list=str(r.get('u8DtvRoute')),frequency_mhz=number(m.get('Freq'))/1000,
                symbol_rate=m.get('SymbolRate'),original_network_id=m.get('OriginalNetworkId'),transport_stream_id=m.get('TransportStreamId'),
                video_pid=r.get('VideoPID'),favorites=['A'] if a.get('IsFavor') else [],favorite_state='known',
                encryption='scrambled' if a.get('IsScramble') else 'FTA'))
        rows.sort(key=lambda r:(r['attrs']['source_list'],number(r['attrs']['device_program_number'])))
        return rows


def hisense_db(blob):
    with memory_db(blob) as c:
        names=tables(c);rows=[]
        for n in sorted(names):
            if not re.fullmatch(r'svl_[1-6]',n): continue
            fields={r['svl_rec_id']:r for r in records(c,n+'_data_dvb')} if n+'_data_dvb' in names else {}
            tsname=n.replace('svl_','tsl_');ts={r['tsl_rec_id']:r for r in records(c,tsname)} if tsname in names else {}
            tuning={}
            for suffix in ('sat_dig','cab_dig','ter_dig'):
                t=tsname+'_data_'+suffix
                if t in names:
                    for entry in records(c,t): tuning[entry['tsl_rec_id']]=(entry,suffix)
            for r in records(c,n):
                d=fields.get(r['svl_rec_id'],{});m=ts.get(r['tsl_rec_id'],{})
                tp,delivery=tuning.get(r['tsl_rec_id'],({},''))
                bits=(number(r.get('nw_mask'))>>4)&15
                rows.append(channel(plain(r['ac_name']),'hisense-channeldb',f'{n}:{r["svl_rec_id"]}',{'service':r,'dvb':raw_json(d),'mux':raw_json(m),'tuning':raw_json(tp)},
                    frequency_mhz=number(tp.get('freq'))/(1 if delivery=='sat_dig' else 1000000),symbol_rate=tp.get('sym_rate'),
                    device_program_number=(number(r['channel_id'])&0xffffffff)>>18,source_list=n,service_id=r['prog_id'],
                    original_network_id=m.get('t_desc.on_id'),transport_stream_id=m.get('t_desc.ts_id'),
                    service_type=d.get('sdt_service_type') or r.get('e_serv_type'),favorites=[chr(65+i) for i in range(4) if bits&(1<<i)],favorite_state='known',
                    encryption=('scrambled' if d['b_free_ca_mode'] else 'FTA') if 'b_free_ca_mode' in d else 'unknown'))
        rows.sort(key=lambda r:(r['attrs']['source_list'],r['attrs']['device_program_number']))
        return rows


def xml_root(blob):
    # Decode XML first so UTF-16 DTDs cannot bypass the entity/doctype restriction.
    text=blob.decode('utf-16' if blob.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig')
    if '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper(): raise ValueError('DTD/ENTITY içeren XML kabul edilmez.')
    return ET.fromstring(text)


def lg_xml(root):
    rows=[]
    for group in root.findall('./CHANNEL/*'):
        for i,item in enumerate(group.findall('ITEM')):
            raw={e.tag:e.text or '' for e in item}
            if 'prNum' not in raw or 'vchName' not in raw: raise ValueError('LG: eksik kanal alanı.')
            if number(raw.get('isDeleted')) or number(raw['prNum'])==-1: continue
            name=dvb_name(bytes.fromhex(raw['hexVchName'])) if raw.get('hexVchName') else raw['vchName']
            attrs={'device_program_number':number(raw['prNum'])&0x3fff,'service_id':number(raw.get('service_id')),
                'original_network_id':number(raw.get('original_network_id')),'transport_stream_id':number(raw.get('transport_id')),
                'service_type':number(raw.get('serviceType')),'source_list':group.tag+':'+raw.get('sourceIndex',''),
                'frequency_mhz':number(raw.get('frequency'))/(1 if raw.get('sourceIndex')=='7' else 1000),
                'favorites':[chr(65+n) for n in range(8) if number(raw.get('mapType'))==1 and number(raw.get('mapAttr'))&(1<<n)],
                'favorite_positions':{k:v for k,v in raw.items() if k.startswith('favoriteIdx')},'favorite_state':'known'}
            rows.append(channel(name,'lg-globalclone-xml',f'{group.tag}:{i}',raw,**attrs))
    rows.sort(key=lambda r:(r['attrs']['source_list'],r['attrs']['device_program_number']))
    return rows


def lg_json(root):
    data=json.loads(root.findtext('./CHANNEL/legacybroadcast'))
    if not isinstance(data.get('channelList'),list): raise ValueError('LG JSON kanal dizisi eksik.')
    rows=[]
    for i,r in enumerate(data['channelList']):
        if r.get('deleted'): continue
        name=r.get('channelName') or dvb_name(base64.b64decode(r.get('chNameBase64',''),validate=True))
        if not isinstance(name,str): raise ValueError('LG JSON kanal adı geçersiz.')
        freq=number(r.get('frequency'));source=r.get('sourceIndex','')
        rows.append(channel(name,'lg-globalclone-json',i,r,
            device_program_number=number(r.get('majorNumber'))&0x3fff,source_list=source,
            service_id=number(r.get('SVCID')) or number(r.get('programNum')),service_type=r.get('serviceType'),
            frequency_mhz=freq/(1000 if 100000<=freq<1000000 else 1),
            original_network_id=r.get('ONID'),transport_stream_id=r.get('TSID'),
            video_pid=number(r.get('videoPid'))&0x1fff,audio_pid=number(r.get('audioPid'))&0x1fff,
            encryption='scrambled' if r.get('scrambled') else 'FTA'))
    rows.sort(key=lambda r:(r['attrs']['source_list'],r['attrs']['device_program_number']))
    return rows


def sony_xml(root):
    version=root.findtext('./SdbXml/FormateVer')
    if version!='1.1.0': raise ValueError('Sony: yalnızca FormateVer 1.1.0 dizi biçimi destekleniyor.')
    rows=[]
    for group in root.findall('./SdbXml/*'):
        service=group.find('Service')
        if service is None: continue
        arrays={e.tag:(e.text or '').strip('\r\n').splitlines() for e in service if 'loop' in e.attrib}
        if not {'Name','No','ui2_svl_rec_id'}<=arrays.keys(): raise ValueError('Sony servis alanları eksik.')
        count=len(arrays['Name'])
        if any(len(v)!=count for v in arrays.values()): raise ValueError('Sony servis dizilerinin uzunlukları eşleşmiyor.')
        multiplex=group.find('Multiplex')
        mux_arrays={e.tag:(e.text or '').strip().splitlines() for e in multiplex if 'loop' in e.attrib} if multiplex is not None else {}
        mux={}
        if 'MuxID' in mux_arrays:
            for j,key in enumerate(mux_arrays['MuxID']):
                mux[key]={k:v[j] for k,v in mux_arrays.items() if j<len(v)}
        ts_descr=group.find('TS_Descr')
        ts_arrays={e.tag:(e.text or '').strip().splitlines() for e in ts_descr if 'loop' in e.attrib} if ts_descr is not None else {}
        if len(ts_arrays.get('Onid',[]))==len(mux):
            for j,m in enumerate(mux.values()):
                m['onid']=ts_arrays['Onid'][j]
                if j<len(ts_arrays.get('Tsid',[])): m['tsid']=ts_arrays['Tsid'][j]
        dvb=service.find('dvb_info')
        dvb_arrays={e.tag:(e.text or '').strip().splitlines() for e in dvb if 'loop' in e.attrib} if dvb is not None else {}
        for i in range(count):
            raw={k:v[i] for k,v in arrays.items()};no=number(raw['No'])
            extras={k:v[i] for k,v in dvb_arrays.items() if i<len(v)}
            m=mux.get(raw.get('MuxID'),{})
            raw['dvb_info']=extras
            raw['multiplex']=m
            if raw.get('b_deleted_by_user')=='0': continue
            # This version uses reverse boolean deletion flags; retain remaining flags raw.
            rows.append(channel(raw['Name'],'sony-sdb-e110',f'{group.tag}:{raw["ui2_svl_rec_id"]}',raw,
                device_program_number=no>>18,service_id=number(raw.get('ui2_prog_id')),
                source_list=group.tag,sony_service_class=no&3,
                service_type=number(extras.get('ui1_sdt_service_type')),frequency_raw=m.get('SysFreq',m.get('ui4_freq')),
                frequency_mhz=number(m.get('SysFreq',m.get('ui4_freq')))/(1 if group.tag.endswith('s') else 1000000),
                symbol_rate=number(m.get('ui4_sym_rate'))/(1 if group.tag.endswith('s') else 1000),
                original_network_id=number(m.get('onid')),transport_stream_id=number(m.get('tsid')),
                favorites=[chr(65+j) for j in range(4) if number(raw.get('ui4_nw_mask'))&(1<<(j+4))],favorite_state='known'))
    return rows


def sharp_csv(text):
    lines=text.splitlines();start=None
    for i,line in enumerate(lines[:12]):
        cols=[c.strip().casefold() for c in next(csv.reader([line]))]
        if 'channel name' in cols and ('channel number' in cols or 'lcn' in cols): start=i;break
    if start is None: raise ValueError('Sharp CSV başlığı tanınmadı.')
    reader=csv.DictReader(lines[start:]);reader.fieldnames=[c.strip().casefold() for c in reader.fieldnames]
    rows=[]
    for i,r in enumerate(reader):
        if not r.get('channel name'): continue
        attrs={'device_program_number':number(r.get('channel number',r.get('lcn'))),'source_list':'satellite',
               'service_type': {'radio':2,'dtv':1}.get((r.get('service type') or '').strip().casefold(),number(r.get('service type'))),'satellite':r.get('satname') or '',
               'favorite_state':'unknown'}
        for key,out in [('frequency','frequency_mhz'),('frequency(mhz)','frequency_mhz'),('symbol rate','symbol_rate'),('symbolrate(ks/s)','symbol_rate'),('serviceid','service_id'),('ts id','transport_stream_id'),('orig network id','original_network_id')]:
            if r.get(key): attrs[out]=number(r[key])
        if r.get('free or scramble') is not None: attrs['encryption']='scrambled' if r['free or scramble'].strip() in ('1','Scramble') else 'FTA'
        if r.get('polarity'):
            attrs['polarization']='H' if r['polarity'].strip() in ('0','H') else 'V'
        if r.get('transponder'):
            parts=r['transponder'].split()
            if len(parts)==3:
                attrs.update(frequency_mhz=number(parts[0]),polarization=parts[1],symbol_rate=number(parts[2]))
        if 'channel number' not in r:
            attrs['physical_index']=attrs.pop('device_program_number')
        rows.append(channel(r['channel name'].strip(),'sharp-channel-csv',i,r,**attrs))
    return rows


def vdr_conf(text):
    rows=[]
    for i,line in enumerate(text.splitlines()):
        if not line.strip() or line.startswith((':','#')): continue
        fields=line.split(':')
        if len(fields)<13: raise ValueError('VDR: eksik kanal alanları.')
        label=fields[0].split(';',1)[0].split(',',1)[0]
        rows.append(channel(label,'vdr-channels-conf',i,{'line':line},frequency_raw=fields[1],source_list=fields[3],
            symbol_rate=number(fields[4]),service_id=number(fields[9]),original_network_id=number(fields[10]),transport_stream_id=number(fields[11])))
    return rows


def _philips_android_columns(blob):
    with memory_db(blob) as conn:
        return {plain(r[1]) for r in conn.execute('PRAGMA table_info("channels")')} if 'channels' in tables(conn) else set()


def _read_philips_android(blob):
    with memory_db(blob) as conn:
        return read_android_tv(conn, channel, records, tables)


def load_device_file(path):
    p=Path(path)
    if p.is_symlink() or not p.is_file(): raise ValueError('Düzenli, bağlantı olmayan cihaz dosyası gerekli.')
    with p.open('rb') as f: blob=f.read(LIMIT+1)
    if len(blob)>LIMIT: raise ValueError('Dosya 64 MiB sınırını aşıyor.')
    digest=hashlib.sha256(blob).hexdigest()
    if blob.startswith(PANASONIC_MAGIC):
        if any(Path(str(p)+suffix).exists() for suffix in ('-wal', '-shm')): raise ValueError('WAL/SHM yan dosyası var; bağımsız SVL dışa aktarımı gerekli.')
        result=finish(read_svl(blob, encrypted=True), PANASONIC_FAMILY)
    elif blob.startswith(b'PK'):
        members=safe_members(blob,'zip')
        if any(n.endswith(('-wal','-shm')) for n in members): raise ValueError('WAL/SHM içeren arşiv yerine tamamlanmış cihaz dışa aktarımı gerekli.')
        candidates=[(name,b) for name,b in members.items() if b.startswith(b'SQLite format 3\0')]
        rows=[]
        for name,b in candidates:
            with memory_db(b) as c: known={'SRV','SRV_DVB','CHNL'}<=tables(c)
            if known: rows.extend(samsung_db(b,name))
        philips_anchor=philips_legacy_binary.zip_anchor(members)
        if philips_anchor:
            if rows or samsung_scm.matches(members) or toshiba_chmgt.matches(members):
                raise ValueError('Belirsiz karma Philips arşivi.')
            reader=philips_map30_bundle if members[philips_anchor].startswith(philips_map30_bundle.MAGIC) else philips_legacy_binary
            result=finish(reader.read_zip(members,philips_anchor),reader.FAMILY)
        elif toshiba_chmgt.matches(members):
            if rows or samsung_scm.matches(members):raise ValueError('Belirsiz karma Toshiba arşivi.')
            result=finish(toshiba_chmgt.read_zip(members),toshiba_chmgt.FAMILY)
        elif samsung_scm.matches(members):
            if rows:
                raise ValueError('Belirsiz karma SCM/Tizen arşivi.')
            result=finish(samsung_scm.read_scm(members), samsung_scm.FAMILY)
        else:
            result=finish(rows,'Samsung Tizen DVB ZIP')
    elif tarfile.is_tarfile(p):
        members=safe_members(blob,'tar')
        if any(n.endswith(('-wal','-shm')) for n in members): raise ValueError('WAL/SHM içeren arşiv desteklenmiyor.')
        targets=[b for name,b in members.items() if PurePosixPath(name).name.lower()=='dtvdata.db']
        if len(targets)==1: result=finish(tcl_db(targets[0]),'TCL/Thomson DtvData TAR')
        elif any(n in members for n in ('enigma_db/lamedb', 'enigma_db/lamedb5')):
            from src.devices.dreamstar_import import load_dreamstar
            result=finish(load_dreamstar(p), 'Dreamstar Enigma2 TAR')
        else: raise ValueError('TAR içinde desteklenen TCL veya Dreamstar kanal verisi bulunamadı.')
    elif blob.startswith(b'SQLite format 3\0'):
        if any(Path(str(p)+suffix).exists() for suffix in ('-wal', '-shm')): raise ValueError('WAL/SHM yan dosyası var; tamamlanmış bağımsız cihaz dışa aktarımı gerekli.')
        with memory_db(blob) as c: names=tables(c)
        sqlite_readers = (
            Reader('toshiba-settingsdb',toshiba_settings.FAMILY,toshiba_settings.matches,toshiba_settings.read_settings),
            Reader("hisense-servicelist", SERVICELIST_FAMILY, matches_servicelist, read_servicelist),
            Reader('panasonic-svl', PANASONIC_FAMILY,
                   lambda n: {'SVL', 'TSL'} <= n, read_svl),
            Reader('samsung-tizen', 'Samsung Tizen DVB SQLite',
                   lambda n: {'SRV', 'SRV_DVB', 'CHNL'} <= n,
                   lambda data: samsung_db(data, p.name)),
            Reader('tcl-dtvdata', 'TCL/Thomson DtvData SQLite',
                   lambda n: {'PrograminfoTbl', 'MuxInfoTbl', 'AtrributeTbl'} <= n,
                   tcl_db),
            Reader('hisense-svl', 'Hisense channel.db (svl)',
                   lambda n: any(re.fullmatch(r'svl_[1-6]', key) for key in n),
                   hisense_db),
            Reader('philips-android-tv', 'Philips ChannelMap 30 Android TV SQLite',
                   lambda n: 'channels' in n and _philips_android_columns(blob) >=
                       {'_id','type','service_type','original_network_id','transport_stream_id',
                        'service_id','display_number','display_name'},
                   lambda data: _read_philips_android(data)),
        )
        rows, family = run_reader(sqlite_readers, names, blob)
        result = finish(rows, family)
    elif p.name == philips_map30_bundle.ANCHOR and blob.startswith(philips_map30_bundle.MAGIC):
        result=finish(philips_map30_bundle.read_directory(p,blob),philips_map30_bundle.FAMILY)
    elif p.name == philips_legacy_binary.ANCHOR and blob[:4] == b'\x01\0\x01\0':
        result=finish(philips_legacy_binary.read_directory(p,blob),philips_legacy_binary.FAMILY)
    elif philips_binary.matches(p.name):
        result=finish(philips_binary.read_binary(blob,p.name),philips_binary.FAMILY)
    elif satcodx.text_matches(blob):
        result=finish(satcodx.read_text(blob),satcodx.TEXT_FAMILY)
    elif chmax.matches(blob):
        result=finish(chmax.read_chmax(blob),chmax.FAMILY)
    elif satcodx.json_matches(blob):
        result=finish(satcodx.read_json(blob),satcodx.JSON_FAMILY)
    elif philips_repair_xml.looks_like_repair_xml(blob):
        result=finish(philips_repair_xml.read_blob(blob),philips_repair_xml.FAMILY)
    elif blob.lstrip().startswith(b'<') or blob.startswith((b'\xff\xfe',b'\xfe\xff')) or blob.startswith(b'\xef\xbb\xbf<'):
        root=xml_root(blob)
        xml_readers = (
            Reader('sony-kdl-120',sony_new.KDL_FAMILY,sony_new.kdl_matches,lambda r:sony_new.read_kdl(r,blob)),
            Reader('sony-bravia-mtk',sony_new.MTK_FAMILY,sony_new.mtk_matches,sony_new.read_mtk),
            Reader('philips-legacy-channelmap',philips_channelmap.FAMILY,philips_channelmap.matches,philips_channelmap.read_map),
            Reader('grundig-config',grundig_config.FAMILY,grundig_config.matches,grundig_config.read_config),
            Reader('lg-legacybroadcast', 'LG GlobalClone JSON-in-XML TLL',
                   lambda r: r.tag == 'TLLDATA' and r.find('./CHANNEL/legacybroadcast') is not None,
                   lg_json),
            Reader('lg-globalclone', 'LG GlobalClone XML TLL',
                   lambda r: r.tag == 'TLLDATA' and r.find('./CHANNEL/legacybroadcast') is None,
                   lg_xml),
            Reader('sony-sdb-110', 'Sony sdb.xml FormateVer 1.1.0',
                   lambda r: r.tag == 'SdbRoot' and r.findtext('./SdbXml/FormateVer') == '1.1.0',
                   sony_xml),
            Reader('philips-mtk-125', 'Philips ChannelMap 125 MtkChannelList XML',
                   lambda r: matches_mtk(r) and (r.find('internal') is None or
                       sony_new.java_header(r).startswith(sony_new.JAVA_MAGIC+b'sr\x00Vcom.mediatek.dtv.')), lambda r: read_mtk(r, channel)),
        )
        rows, family = run_reader(xml_readers, root, root)
        result = finish(rows, family)
    elif lg_satellite_tll.matches(blob):
        result=finish(lg_satellite_tll.read_tll(blob),lg_satellite_tll.FAMILY)
    elif cmdb_analog.matches(blob):
        result=finish(cmdb_analog.read_cmdb(blob),cmdb_analog.FAMILY)
    elif lg_binary_tll.matches(blob):
        result=finish(lg_binary_tll.read_tll(blob), lg_binary_tll.FAMILY)
    else:
        try: text=blob.decode('utf-8-sig')
        except UnicodeDecodeError:
            if b'Channel Name' not in blob[:8192]: raise ValueError('Tanınmayan ikili cihaz biçimi.')
            text=blob.decode('cp1252')
        header = text.splitlines()[:30]
        text_readers = (
            Reader('dvbviewer-ini', dvbviewer_ini.FAMILY,
                   lambda lines: dvbviewer_ini.matches('\n'.join(lines)),
                   dvbviewer_ini.read_ini),
            Reader('sharp-csv', 'Sharp/Hisense CSV',
                   lambda lines: any('channel name' in line.casefold() for line in lines[:12]),
                   sharp_csv),
            Reader('vdr-channels', 'VDR channels.conf',
                   lambda lines: any(len(line.split(':')) >= 13 and line.split(':')[3][:1] in ('S', 'C', 'T', 'A')
                                     for line in lines if not line.startswith((':', '#'))),
                   vdr_conf),
        )
        rows, family = run_reader(text_readers, header, text)
        result = finish(rows, family)
    # Match only exact, explicitly named Philips companion files. Other device
    # formats are never influenced by adjacent files. All mutations remain in RAM.
    if result[1] == 'Philips ChannelMap 125 MtkChannelList XML' and p.name == 'MtkChannelList.xml':
        companion=p.with_name('Favorite.xml')
        if companion.is_symlink(): raise ValueError('Philips favori dosyası bağlantı olamaz.')
        if companion.is_file():
            with companion.open('rb') as f: favorite_blob=f.read(LIMIT+1)
            if len(favorite_blob)>LIMIT: raise ValueError('Philips favori dosyası büyük.')
            attach_mtk_favorites(result[0],xml_root(favorite_blob))
    if result[1] == 'Philips ChannelMap 30 Android TV SQLite' and p.name == 'tv.db':
        companion=p.with_name('list.db')
        if companion.is_symlink(): raise ValueError('Philips liste dosyası bağlantı olamaz.')
        if companion.is_file():
            with companion.open('rb') as f: favorite_blob=f.read(LIMIT+1)
            if len(favorite_blob)>LIMIT: raise ValueError('Philips liste dosyası büyük.')
            with memory_db(favorite_blob) as conn:
                attach_android_favorites(result[0],conn,tables)
    for row in result[0]:
        row['attrs']['source_sha256']=digest
        row['attrs']['device_export_supported']=False
    return result
