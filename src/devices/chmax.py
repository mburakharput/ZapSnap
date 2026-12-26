"""Read-only CHMAX v1 concatenated JSON objects (verified Android receiver export)."""
import json
import re
from collections import defaultdict

FAMILY='CHMAX v1 JSON'
MAX_OBJECTS=100000


def matches(blob):
    return re.match(rb'\s*\{\s*"Type"\s*:\s*"index"',blob[:8192].removeprefix(b'\xef\xbb\xbf')) is not None


def pairs(items):
    result={}
    for k,v in items:
        if k in result:
            raise ValueError('CHMAX yinelenen JSON alanı.')
        result[k]=v
    return result


def integer(value,lo=0,hi=65535):
    if type(value) is not int or not lo<=value<=hi:
        raise ValueError('CHMAX sayısal alan geçersiz.')
    return value


def label(value,empty=False):
    if value is None and empty:return ''
    if not isinstance(value,str) or len(value)>1024 or (not empty and not value.strip()):
        raise ValueError('CHMAX metin alanı geçersiz.')
    return value.strip()


def read_chmax(blob):
    from src.devices.device_import import channel
    text=blob.decode('utf-8-sig')
    def invalid_constant(_):
        raise ValueError('CHMAX geçersiz JSON sabiti.')
    decoder=json.JSONDecoder(object_pairs_hook=pairs,parse_constant=invalid_constant)
    groups=defaultdict(list);offset=0;count=0
    while offset<len(text):
        while offset<len(text) and text[offset].isspace():offset+=1
        if offset==len(text):break
        try:obj,offset=decoder.raw_decode(text,offset)
        except RecursionError as exc:raise ValueError('CHMAX JSON derinlik sınırı.') from exc
        if not isinstance(obj,dict) or obj.get('Type') not in ('index','fav','sat','tp','ch') or (count==0 and obj.get('Type')!='index'):
            raise ValueError('CHMAX nesne yapısı geçersiz.')
        count+=1
        if count>MAX_OBJECTS:raise ValueError('CHMAX nesne sınırı.')
        groups[obj['Type']].append(obj)
    if len(groups['index'])!=1 or integer(groups['index'][0].get('Ver'),1,1)!=1:
        raise ValueError('CHMAX v1 başlığı gerekli.')
    header=groups['index'][0]
    def index(items):
        result={}
        for obj in items:
            key=integer(obj.get('Index'),0,50000)
            if key in result:raise ValueError('CHMAX yinelenen indeks.')
            result[key]=obj
        return result
    sats=index(groups['sat']);tps=index(groups['tp']);favs=index(groups['fav'])
    channels={}
    for obj in groups['ch']:
        typ=obj.get('TVType')
        if typ not in ('TV','Radio'):raise ValueError('CHMAX yayın türü geçersiz.')
        key=(typ,integer(obj.get('Index'),0,49999))
        if key in channels:raise ValueError('CHMAX kanal indeksi yineleniyor.')
        channels[key]=obj
    for key,actual in [('Sat',len(sats)),('TP',len(tps)),('FAV',len(favs)),
                       ('ChTV',sum(k[0]=='TV' for k in channels)),('CHRadio',sum(k[0]=='Radio' for k in channels))]:
        if integer(header.get(key),0,50000)!=actual:raise ValueError('CHMAX sayaç uyuşmazlığı.')
    if len(channels)>50000:raise ValueError('CHMAX kanal sınırı.')
    for typ in ('TV','Radio'):
        ids={i for t,i in channels if t==typ}
        if ids!=set(range(len(ids))):raise ValueError('CHMAX kanal indeksleri kesintili.')
    for sat in sats.values():
        label(sat.get('Name'));integer(sat.get('Angle'),0,3600)
    for tp in tps.values():
        if integer(tp.get('SatIndex')) not in sats:raise ValueError('CHMAX uydu referansı eksik.')
        integer(tp.get('Freq'),1000,30000);integer(tp.get('SR'),1,100000)
        if tp.get('Pol') not in ('H','V','L','R'):raise ValueError('CHMAX polarizasyon geçersiz.')
    memberships=defaultdict(list)
    for fi,fav in favs.items():
        name=label(fav.get('Name'))
        for typ,field in [('TV','TVChs'),('Radio','RadioChs')]:
            ids=fav.get(field)
            if not isinstance(ids,list) or len(ids)>50000:raise ValueError('CHMAX favori listesi geçersiz.')
            seen=set()
            for rank,idx in enumerate(ids,1):
                key=(typ,integer(idx,0,49999))
                if key not in channels or key in seen:raise ValueError('CHMAX favori referansı geçersiz.')
                seen.add(key);memberships[key].append(dict(list=name,position=rank,source_list_id=fi))
    rows=[]
    for (typ,idx),obj in channels.items():
        tp=tps.get(integer(obj.get('TPIndex')))
        if tp is None:raise ValueError('CHMAX transponder referansı eksik.')
        sat=sats[tp['SatIndex']];ang=sat['Angle']
        audio=obj.get('Audio')
        if not isinstance(audio,list) or len(audio)>128 or any(not isinstance(a,dict) for a in audio):
            raise ValueError('CHMAX ses kaydı geçersiz.')
        name=label(obj.get('Name'),empty=True)
        attrs=dict(source_list=typ,delivery_system='DVB-S',device_program_number=idx+1,
                   service_type=1 if typ=='TV' else 2,service_id=integer(obj.get('SID')),satellite=sat['Name'],
                   orbital_position=f'{(3600-ang if ang>1800 else ang)/10:.1f}'+('W' if ang>1800 else 'E'),
                   frequency_mhz=tp['Freq'],symbol_rate=tp['SR'],polarization=tp['Pol'],
                   fec=label(tp.get('FEC'),empty=True),provider=label(obj.get('Provider'),empty=True),
                   encryption='scrambled' if integer(obj.get('CA')) else 'FTA',
                   favorites=memberships[(typ,idx)],favorite_state='known',
                   locked=bool(integer(obj.get('Lock'),0,1)),skipped=bool(integer(obj.get('Skip'),0,1)),
                   hidden=bool(integer(obj.get('Hide'),0,1)))
        for field,key in [('VideoPID','video_pid'),('PcrPID','pcr_pid')]:
            if obj.get(field) is not None:attrs[key]=integer(obj[field],0,8191)
        if audio:attrs['audio_pid']=integer(audio[0].get('PID'),0,8191)
        if not name:name=f'(Adsız servis #{idx+1})';attrs['name_missing']=True
        rows.append(channel(name,'chmax-v1',f'{typ}:{idx}',dict(channel=obj,transponder=tp,satellite=sat),**attrs))
    return rows
