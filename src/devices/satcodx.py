"""Read-only fixed-width SATCODX103/105 and CDX JSON object-stream formats.

Layout documentation and byte-pinned samples: ChanSort's SatcoDX/SdxJson
test suites, commit 8f9bb206. Independently implemented, no device writer.
"""
import json
import re

TEXT_FAMILY = 'SatcoDX 103/105'
JSON_FAMILY = 'SDX CDX JSON V100'
MAX_RECORDS = 50_000


def text_matches(blob):
    return blob.startswith(b'SATCODX')


def json_matches(blob):
    return re.match(rb'\s*\{\s*"satellite_object_\d+"\s*:', blob[:8192].removeprefix(b'\xef\xbb\xbf')) is not None


def decimal(raw, minimum, maximum):
    if not raw.isdigit():
        raise ValueError('SatcoDX sayısal alan geçersiz.')
    n=int(raw)
    if not minimum<=n<=maximum:
        raise ValueError('SatcoDX alan sınırı geçersiz.')
    return n


def read_text(blob):
    from src.devices.device_import import channel, dvb_name
    rows=[]
    version=blob[:10]
    if version not in (b'SATCODX103',b'SATCODX105'):
        raise ValueError('SatcoDX sürümü doğrulanmadı.')
    width=127 if version.endswith(b'103') else 132
    # Parse bounded fixed-size records, not arbitrary lines or offsets in
    # arbitrary binary files. This also avoids repeated scans of long input.
    offset=0
    while offset<len(blob):
        if blob[offset:offset+1]==b'\0':
            if version!=b'SATCODX105' or blob[offset+1:].strip(b' \0'):
                raise ValueError('SatcoDX sonlandırıcı geçersiz.')
            break
        r=blob[offset:offset+width]
        offset+=width
        if len(r)!=width or r[:10]!=version:
            raise ValueError('SatcoDX kayıt boyutu veya sürümü geçersiz.')
        if blob[offset:offset+2]==b'\r\n':
            offset+=2
        elif blob[offset:offset+1]==b'\n':
            offset+=1
        elif offset!=len(blob):
            raise ValueError('SatcoDX kayıt ayırıcı geçersiz.')
        if len(rows)>=MAX_RECORDS or r[28:29] not in (b'T',b'R',b'D') or r[42:43] not in (b'0',b'1'):
            raise ValueError('SatcoDX yayın türü veya kayıt sınırı geçersiz.')
        freq=decimal(r[33:42],1_000_000,30_000_000)
        rate=decimal(r[69:74],1,99999)
        position=decimal(r[51:55],0,3600)
        raw_name=(r[43:51]+r[115:width]).rstrip(b'\x00 _')
        if version.endswith(b'103') and raw_name[:1] not in (b'\x15',b'\x11') and (not raw_name or raw_name[0]>=32):
            name=raw_name.decode('cp1252',errors='replace').strip()
        else:
            name=dvb_name(raw_name).strip()
        sat=r[10:28].decode('ascii',errors='strict').rstrip(' _\0')
        attrs=dict(source_list='SATCODX'+version[-3:].decode(),device_program_number=len(rows)+1,
                   delivery_system='DVB-S',satellite=sat,orbital_position_code=position,
                   frequency_mhz=freq/1000,symbol_rate=rate,polarization='H' if r[42:43]==b'1' else 'V',
                   service_type={b'T':1,b'R':2,b'D':12}[r[28:29]],
                   broadcast_system_code=r[29:33].decode('ascii'),
                   fec_code=r[74:75].decode('ascii'))
        direction=re.search(r'\((\d+(?:\.\d+)?)([EW])\)$',sat)
        if direction and round(float(direction[1])*10)==position:
            attrs['orbital_position']=f'{position/10:.1f}'+direction[2]
        for field,lo,hi in [('service_id',87,92),('original_network_id',92,97),('transport_stream_id',97,102),
                            ('video_pid',75,79),('audio_pid',79,83),('pcr_pid',83,87)]:
            value=r[lo:hi]
            if value.strip(b'_ '):
                attrs[field]=decimal(value,0,65535 if hi-lo==5 else 8191)
        if r[111:115]==b'LCKD':
            attrs['encryption']='scrambled'
        elif r[111:115]!=b'____':
            raise ValueError('SatcoDX bilinmeyen şifreleme kodu.')
        # An unspecified crypto code is not proof of free-to-air reception.
        if not name:
            attrs['name_missing']=True
            name=f'(Adsız servis #{len(rows)+1})'
        rows.append(channel(name,'satcodx',len(rows)+1,{'encoded_name':raw_name},**attrs))
    return rows


def unique_pairs(pairs):
    obj={}
    for k,v in pairs:
        if k in obj and (k not in ('t2mi_pg','t2mi_plp_id','t2mi_payload_pid') or type(obj[k]) is not type(v) or obj[k]!=v):
            raise ValueError('CDX JSON çakışan/yinelenen alan.')
        obj[k]=v
    return obj


def strict_int(value, minimum=0, maximum=65535):
    if type(value) is not int or not minimum<=value<=maximum:
        raise ValueError('CDX JSON sayısal alan geçersiz.')
    return value


def read_json(blob):
    from src.devices.device_import import channel
    bom=3 if blob.startswith(b'\xef\xbb\xbf') else 0
    text=blob.decode('utf-8-sig')
    decoder=json.JSONDecoder(object_pairs_hook=unique_pairs)
    cursor=0; objects={}; header_offset=None
    try:
        while cursor<len(text):
            while cursor<len(text) and text[cursor].isspace():
                cursor+=1
            if cursor==len(text): break
            begin=cursor
            obj,cursor=decoder.raw_decode(text,cursor)
            if not isinstance(obj,dict) or len(obj)!=1 or len(objects)>=MAX_RECORDS+20_000:
                raise ValueError('CDX JSON nesne yapısı geçersiz.')
            key,val=next(iter(obj.items()))
            if key in objects or not isinstance(val,dict):
                raise ValueError('CDX JSON yinelenen/geçersiz nesne.')
            if key=='database_header_object':
                header_offset=bom+len(text[:begin].encode('utf-8'))
            objects[key]=val
        header=objects['database_header_object']
        if header.get('szMark')!='CDX' or header.get('sDataBaseVer')!=100 or header.get('szDatabaseName')!='MSTDatabaseV1.00.sdx':
            raise ValueError('CDX JSON V100 imzası bulunamadı.')
        if header.get('uiOriginalSize')!=header_offset or header.get('uiFileLength')!=header_offset:
            raise ValueError('CDX JSON başlık uzunluğu uyuşmuyor.')
        # The observed V100 sets the CRC field to zero. Other CRC schemes
        # aren't validated and are not accepted.
        if header.get('uiCRC32')!=0:
            raise ValueError('CDX JSON doğrulanmamış CRC sürümü.')
        sats={};tps={};programs=[]
        for k,obj in objects.items():
            m=re.fullmatch(r'satellite_object_(\d+)',k)
            if m:
                idx=int(m[1]); satname=obj['SatName']
                if idx in sats or not isinstance(satname,str) or not satname.strip():
                    raise ValueError('CDX JSON uydu kaydı geçersiz.')
                pos=strict_int(obj['SatAngle'],0,1800)
                west=strict_int(obj['uiSet']['uiBit']['SatDir'],0,1)
                sats[idx]=(satname,f'{pos/10:.1f}'+('W' if west else 'E'))
                continue
            m=re.fullmatch(r'transponder_object_(\d+)',k)
            if m:
                fl=obj['stFlag']
                idx=strict_int(fl['TPIndex'])
                if idx in tps or obj.get('usStartCode')!=43690:
                    raise ValueError('CDX JSON transponder kaydı geçersiz.')
                tps[idx]=(strict_int(fl['SatIndex']),strict_int(obj['Freq'],1000,30000),
                          strict_int(obj['SR'],1,100000),strict_int(fl['POL'],0,1))
                continue
            m=re.fullmatch(r'program_(tv|radio)_object_(\d+)',k)
            if m:
                programs.append((m[1],int(m[2]),obj))
            elif re.fullmatch(r'fav_list_object_\d+',k):
                # Active positional favorites require a separate verified
                # example. Do not silently drop them or claim no favorites.
                if obj.get('sNoOfTVFavor')!=0 or obj.get('sNoOfRadioFavor')!=0:
                    raise ValueError('CDX JSON etkin favori şeması doğrulanmadı.')
        for k, n in [('sSatellite',len(sats)),('sTransponder',len(tps)),
                     ('sTVNumber',sum(k=='tv' for k,_,_ in programs)),('sRadioNumber',sum(k=='radio' for k,_,_ in programs))]:
            if strict_int(header[k],0,MAX_RECORDS)!=n:
                raise ValueError('CDX JSON başlık sayısı uyuşmuyor.')
        for service in ('tv','radio'):
            indices=sorted(i for k,i,_ in programs if k==service)
            if indices!=list(range(len(indices))):
                raise ValueError('CDX JSON program dizini geçersiz.')
        rows=[]
        for kind,i,obj in programs:
            if obj.get('uiStartCode')!=21845 or obj.get('FavBit')!=0:
                raise ValueError('CDX JSON program imzası/favori durumu doğrulanmadı.')
            name=obj['ServiceName']
            if not isinstance(name,str) or not name.strip() or len(name)>256:
                raise ValueError('CDX JSON kanal adı geçersiz.')
            ref=obj['stProgNo']['unShort']
            sid=strict_int(ref['sLo16'])
            sat_index,freq,rate,pol=tps[strict_int(ref['sHi16'])]
            sat,orbital=sats[sat_index]
            audio=obj['AudioArray']
            selected=strict_int(obj['AudioSelected'],0,255)
            attrs=dict(source_list=kind,device_program_number=i+1,service_id=sid,service_type=2 if kind=='radio' else 1,
                       frequency_mhz=freq,symbol_rate=rate,polarization='HV'[pol],satellite=sat,orbital_position=orbital,
                       delivery_system='DVB-S',video_pid=strict_int(obj['VideoPID'],0,8191),pcr_pid=strict_int(obj['PCRPID'],0,8191),
                       transport_stream_id=strict_int(obj['TSID']),original_network_id=strict_int(obj['ONID']))
            if isinstance(audio,list) and selected<len(audio):
                attrs['audio_pid']=strict_int(audio[selected]['PID'],0,8191)
            rows.append(channel(name,'sdx-cdx-json',f'{kind}:{i}',{'tp_index':ref['sHi16']},**attrs))
        return rows
    except (KeyError,TypeError,IndexError,RecursionError,UnicodeError) as exc:
        raise ValueError('CDX JSON şeması doğrulanamadı.') from exc
