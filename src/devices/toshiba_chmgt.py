"""Read-only Toshiba SL863G multi-database ZIP, verified DVB-S and analog only."""
from collections import defaultdict

FAMILY='Toshiba chmgt ZIP'
CH='chmgt_type001/chmgt.db'
SYS='dvb_type001/dvbSysData.db'
MAIN='dvb_type001/dvbMainData.db'


def matches(members):
    return any(k in members for k in (CH,SYS,MAIN))


def integer(value,lo=0,hi=65535):
    if type(value) is not int or not lo<=value<=hi:
        raise ValueError('Toshiba sayısal alan geçersiz.')
    return value


def text(value):
    if not isinstance(value,(str,bytes)):raise ValueError('Toshiba metin alanı geçersiz.')
    if isinstance(value,bytes):
        try:value=value.decode('utf-8')
        except UnicodeError:value=value.decode('latin-1')
    if len(value)>1024:raise ValueError('Toshiba metin alanı uzun.')
    return ''.join(c for c in value if not 0x80<=ord(c)<=0x9f).strip('\0 ')


def read_zip(members):
    import sqlite3
    from src.devices.device_import import memory_db,records,channel,tables,plain
    if not {CH,SYS,MAIN}<=members.keys():
        raise ValueError('Toshiba yedeği için üç veritabanı birlikte gerekli.')
    def load(blob,schemas):
        with memory_db(blob) as c:
            if not set(schemas)<=tables(c):raise ValueError('Toshiba tablo şeması eksik.')
            if c.execute('PRAGMA quick_check').fetchall()[0][0] not in ('ok',b'ok'):
                raise ValueError('Toshiba SQLite bütünlük denetimi başarısız.')
            out={}
            for table,required in schemas.items():
                cols={plain(r[1]) for r in c.execute(f'PRAGMA table_info("{table}")')}
                if not required<=cols:raise ValueError('Toshiba alan şeması eksik.')
                out[table]=records(c,table)
            return out
    common={'channel_handle','channel_number','list_bits','channel_label','frequency'}
    try:
        sys=load(members[SYS],{'satellite':{'satellite_id','satellite_name','orbital_position','west_east_flag','frequency','polarization','symbol_rate'}})
        main=load(members[MAIN],{'services':{'satellite_id','original_network_id','transport_stream_id','service_id','free_CA_mode'}})
        lists=load(members[CH],{'EuroATVChanList':common,'EuroDTVChanList':common,
                 'EuroSATChanList':common|{'sat_id','onid','tsid','sid','dvb_service_type','channel_order'}})
    except sqlite3.Error as exc:raise ValueError('Toshiba veritabanı okunamadı.') from exc
    if lists['EuroDTVChanList']:
        raise ValueError('Toshiba dolu kablo/karasal tablosu doğrulanmadı.')
    tps=defaultdict(set)
    for r in sys['satellite']:
        # Unused table slots need not represent a valid tuning entry.
        sat,frequency=r['satellite_id'],r['frequency']
        if type(sat) is not int or type(frequency) is not int or frequency<1000000:continue
        tps[sat,frequency].add((r['satellite_name'],r['orbital_position'],r['west_east_flag'],r['symbol_rate'],r['polarization']))
    cas=defaultdict(set)
    for r in main['services']:
        key=(r['satellite_id'],r['original_network_id'],r['transport_stream_id'],r['service_id'])
        cas[key].add(r['free_CA_mode'])
    rows=[]
    for table,source in [('EuroATVChanList','analog'),('EuroSATChanList','DVB-S')]:
        seen=set()
        for r in lists[table]:
            bits=integer(r['list_bits'],0,0xffffffff)
            typ=bits&0x30000
            if source=='analog' and not bits&0x10000:continue
            if typ not in (0x10000,0x20000):raise ValueError('Toshiba yayın türü belirsiz.')
            key=integer(r['channel_handle'],1,0x7fffffff)
            if key in seen:raise ValueError('Toshiba yinelenen kanal kimliği.')
            seen.add(key)
            pos=integer(r['channel_number'],0 if source=='analog' else 1,50000)
            name=text(r['channel_label'])
            attrs=dict(device_program_number=pos,source_list=source if source=='analog' else source+(':TV' if typ==0x10000 else ':Radio'),
                       delivery_system=source,service_type=2 if typ==0x20000 else 1,
                       favorite_state='known',favorites=[f'FAV{i+1}' for i in range(4) if bits&(0x100000<<i)],
                       locked=bool(bits&0x20000000))
            if source=='analog':
                attrs['frequency_mhz']=integer(r['frequency'],30_000_000,1_000_000_000)/1_000_000
            else:
                freq=integer(r['frequency'],1_000_000,30_000_000)
                sat_id=integer(r['sat_id']);tp=tps[sat_id,freq]
                if len(tp)!=1:raise ValueError('Toshiba uydu/transponder referansı eksik/belirsiz.')
                sat,angle,direction,rate,pol=next(iter(tp))
                attrs.update(satellite=text(sat),orbital_position=f'{integer(angle,0,1800)/10:.1f}'+('E' if integer(direction,0,1) else 'W'),
                             frequency_mhz=freq/1000,symbol_rate=integer(rate,1,100000000)/1000,
                             polarization='HV'[integer(pol,0,1)],service_id=integer(r['sid']),
                             original_network_id=integer(r['onid']),transport_stream_id=integer(r['tsid']),
                             dvb_service_type=integer(r['dvb_service_type']))
                values=cas[sat_id,r['onid'],r['tsid'],r['sid']]
                if len(values)>1:raise ValueError('Toshiba şifreleme referansı belirsiz.')
                if values:attrs['encryption']='scrambled' if integer(next(iter(values)),0,1) else 'FTA'
            if not name:name=f'(Adsız servis #{pos})';attrs['name_missing']=True
            rows.append(channel(name,'toshiba-chmgt',f'{table}:{key}',r,**attrs))
    return rows
