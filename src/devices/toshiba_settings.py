"""Read-only Toshiba CLONE settingsDB schema (EASI/DVB/Analog/ChanData)."""
import sqlite3
from src.devices.toshiba_chmgt import integer,text

FAMILY='Toshiba settingsDB SQLite'
SCHEMA={
    'EASISerTable':{'m_handle','m_rsn','m_name_serialized'},
    'DVBSerTable':{'m_handle','m_channel_no','m_onid','m_tsid','m_id','m_type','m_provider_serialized'},
    'AnalogSerTable':{'m_handle','m_channel_no','m_name_serialized'},
    'ChanDataTable':{'handle','frequency','symbol_rate','channel_no','network'},
    'TADTunerDataTable':{'channel','frequency_in_multiples_of_10Hz'},
}


def matches(names):
    return set(SCHEMA)<=names


def read_settings(blob):
    from src.devices.device_import import memory_db,records,tables,plain,channel
    data={}
    try:
        with memory_db(blob) as c:
            if not matches(tables(c)):raise ValueError('Toshiba settingsDB tablo şeması eksik.')
            if [plain(r[0]) for r in c.execute('PRAGMA quick_check')]!=['ok']:
                raise ValueError('Toshiba settingsDB bütünlük denetimi başarısız.')
            for table,fields in SCHEMA.items():
                if not fields<={plain(r[1]) for r in c.execute(f'PRAGMA table_info("{table}")')}:
                    raise ValueError('Toshiba settingsDB alan şeması eksik.')
                data[table]=records(c,table)
    except sqlite3.Error as exc:raise ValueError('Toshiba settingsDB okunamadı.') from exc
    def index(table,field):
        result={}
        for record in data[table]:
            key=integer(record[field],0,0xffffffff)
            if key in result:raise ValueError('Toshiba settingsDB yinelenen kayıt kimliği.')
            result[key]=record
        return result
    easi=index('EASISerTable','m_handle');dvb=index('DVBSerTable','m_handle')
    analog=index('AnalogSerTable','m_handle');tuning=index('ChanDataTable','handle')
    tuner=index('TADTunerDataTable','channel')
    rows=[]
    for handle,e in easi.items():
        d=dvb.get(handle);a=analog.get(handle)
        if (d is None)==(a is None):raise ValueError('Toshiba settingsDB kanal referansı eksik/belirsiz.')
        rec=d if d is not None else a
        tp=tuning.get(integer(rec['m_channel_no'],0,0xffffffff))
        if tp is None:raise ValueError('Toshiba settingsDB tuning referansı eksik.')
        pos=integer(e['m_rsn'],0,50000);name=text(e['m_name_serialized'])
        attrs=dict(device_program_number=pos,favorite_state='unknown')
        if d is not None:
            # Actual sample packs DVB service type in high 16 bits of m_tsid.
            typ=integer(d['m_type'],0,255);packed=integer(d['m_tsid'],0,0xffffffff)
            if packed>>16!=typ:raise ValueError('Toshiba settingsDB TSID kodlaması doğrulanmadı.')
            freq=integer(tp['frequency'],1000000,30000000)
            if tp['network']!=34:raise ValueError('Toshiba settingsDB yayın türü doğrulanmadı.')
            attrs.update(source_list='DVB-S',delivery_system='DVB-S',frequency_mhz=freq/1000,
                         symbol_rate=integer(tp['symbol_rate'],1,100000),service_id=integer(d['m_id']),
                         service_type=typ,original_network_id=integer(d['m_onid']),
                         transport_stream_id=packed&0xffff,provider=text(d['m_provider_serialized']))
        else:
            t=tuner.get(integer(tp['channel_no'],0,0xffffffff))
            if t is None:raise ValueError('Toshiba settingsDB analog tuner referansı eksik.')
            attrs.update(source_list='analog',delivery_system='analog',service_type=1,
                         frequency_mhz=integer(t['frequency_in_multiples_of_10Hz'],3000000,100000000)/100000)
        if not name:name=f'(Adsız servis #{pos})';attrs['name_missing']=True
        rows.append(channel(name,'toshiba-settingsdb',handle,dict(easi=e,service=rec,tuning=tp),**attrs))
    return rows
