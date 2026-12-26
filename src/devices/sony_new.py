"""Read-only Sony KDL 1.2.0 and Bravia MediaTek XML profiles.

The serialized Java sections in MediaTek exports are never deserialized,
executed or used to guess RF parameters. Only the explicit XML service list
is read; a bounded class signature distinguishes it from Philips XML.
"""
import base64
import re

KDL_FAMILY='Sony KDL SdbXml 1.2.0'
MTK_FAMILY='Sony Bravia MediaTek XML (DVB-C)'
JAVA_MAGIC=b'\xac\xed\x00\x05'
SONY_CLASS=b'com.sony.dtv.broadcast.middleware.servicedatabase.data.TransferServiceListInfoList'


def java_header(root):
    summary=root.findtext('./internal/summary') or ''
    # Only decode the small, constant-size stream header; never instantiate Java.
    prefix=''.join(summary[:256].split())[:128]
    try:
        header=base64.b64decode(prefix[:len(prefix)//4*4],validate=True)
    except (ValueError,TypeError):return b''
    return header


def mtk_matches(root):
    if root.tag!='service_list_transfer':return False
    return java_header(root).startswith(JAVA_MAGIC+b'sr\x00'+bytes([len(SONY_CLASS)])+SONY_CLASS)


def uint(raw,maximum=0xffffffff):
    if not isinstance(raw,str) or not re.fullmatch(r'(?:[0-9]{1,10}|0x[0-9a-fA-F]{1,8})',raw):
        raise ValueError('Sony sayısal alan geçersiz.')
    value=int(raw,16 if raw.startswith('0x') else 10)
    if value>maximum:raise ValueError('Sony sayısal alan aralık dışında.')
    return value


def read_mtk(root):
    from src.devices.device_import import channel
    if not mtk_matches(root):raise ValueError('Sony MediaTek imzası doğrulanmadı.')
    groups=root.findall('./service_list_infos/service_list_info')
    if len(groups)!=1:raise ValueError('Sony MediaTek bir kablo servis listesi bekleniyor.')
    group=groups[0];scope=group.get('service_list_id','')
    if group.get('service_list_type')!='SERVICE_LIST_TYPE_DVB_CABLE' or not re.fullmatch(r'SERVICE_LIST_CABLE/[0-9]{1,8}',scope):
        raise ValueError('Sony MediaTek yayın türü doğrulanmadı.')
    rows=[];seen=set()
    for entry in group:
        if entry.tag!='service_info' or len(entry)>64 or any(len(x) for x in entry):
            raise ValueError('Sony MediaTek servis nesnesi geçersiz.')
        raw={}
        for child in entry:
            if child.tag in raw:raise ValueError('Sony MediaTek yinelenen servis alanı.')
            raw[child.tag]=child.text or ''
        record=raw.get('record_id','')
        if not re.fullmatch(re.escape('service://'+scope+'/')+r'[0-9]{1,10}',record) or record in seen:
            raise ValueError('Sony MediaTek servis kaydı kimliği geçersiz.')
        seen.add(record)
        name=raw.get('service_name','').strip()
        if len(name)>1024:raise ValueError('Sony MediaTek kanal adı uzun.')
        pos=uint(raw.get('major_channel_number'),65535)
        typ=uint(raw.get('sdt_service_type'),255)
        visible=uint(raw.get('visible_service'),3)
        # 0x0A is advanced-codec digital radio, not a different TV list.
        attrs=dict(device_program_number=pos,service_type=2 if typ in (2,10) else typ,
                   dvb_service_type=typ,delivery_system='DVB-C',source_list='DVB-C',
                   visible_service_code=visible,favorite_state='unknown')
        if not name:name=f'(Adsız servis #{pos})';attrs['name_missing']=True
        rows.append(channel(name,'sony-bravia-mtk',record,raw,**attrs))
        if len(rows)>50000:raise ValueError('Sony kanal sınırı.')
    return rows


def kdl_matches(root):
    return root.tag=='SdbRoot' and root.findtext('./SdbXml/FormatVer')=='1.2.0'


def crc_table():
    vals=[]
    for i in range(256):
        n=i<<24
        for _ in range(8):
            n=((n<<1)^(0x04c11db7 if n&0x80000000 else 0))&0xffffffff
        vals.append(n)
    return tuple(vals)


_CRC=crc_table()


def kdl_checksum(data):
    # Normal (non-reflected) CRC-32, init/xor-out all ones. Scope excludes
    # newline after SdbXml. CRLF is normalized according to the format.
    try:xml=data.decode('utf-8-sig').replace('\r\n','\n').encode('utf-8')
    except UnicodeError as exc:raise ValueError('Sony KDL UTF-8 bekleniyor.') from exc
    start=xml.find(b'<SdbXml>');end=xml.find(b'</SdbXml>')
    if start<0 or end<start:raise ValueError('Sony KDL CRC alanı eksik.')
    crc=0xffffffff
    for byte in xml[start:end+len(b'</SdbXml>')]:
        crc=((crc<<8)&0xffffffff)^_CRC[(crc>>24)^byte]
    return crc^0xffffffff


def arrays(node,required,expected=None):
    if node is None:raise ValueError('Sony KDL dizi tablosu eksik.')
    out={}
    for child in node:
        if 'loop' not in child.attrib:continue
        n=uint(child.get('loop'),50000)
        if expected is None:expected=n
        if n!=expected or child.tag in out or len(child):raise ValueError('Sony KDL dizi uzunluğu/alanı geçersiz.')
        lines=(child.text or '').strip('\r\n').split('\n') if n else []
        if len(lines)!=n:raise ValueError('Sony KDL dizi kayıt sayısı geçersiz.')
        out[child.tag]=[x.rstrip('\r') for x in lines]
    if not set(required)<=out.keys():raise ValueError('Sony KDL zorunlu dizi alanı eksik.')
    return out


def indexed(data,key):
    values={}
    for i,v in enumerate(data[key]):
        ident=uint(v)
        if ident in values:raise ValueError('Sony KDL yinelenen kayıt kimliği.')
        values[ident]={k:a[i] for k,a in data.items()}
    return values


def read_kdl(root,blob):
    from src.devices.device_import import channel
    if not kdl_matches(root) or uint(root.findtext('CheckSum'))!=kdl_checksum(blob):
        raise ValueError('Sony KDL sürüm/CRC doğrulaması başarısız.')
    rows=[];groups=set()
    for group in root.find('SdbXml'):
        if group.tag in ('FormatVer','Country'):continue
        if group.tag not in ('SdbC','SdbGS') or group.tag in groups:
            raise ValueError('Sony KDL yayın grubu doğrulanmadı.')
        groups.add(group.tag)
        source='DVB-C' if group.tag=='SdbC' else 'DVB-S'
        muxnode=group.find('Multiplex')
        muxdata=arrays(muxnode,('MuxRowId','Onid','Tsid'))
        n=len(muxdata['MuxRowId'])
        muxdata.update(arrays(muxnode.find('RfParam'),('Freq',),n))
        rf=arrays(muxnode.find('RfParam/'+('DvbC' if source=='DVB-C' else 'DvbS')),('SymbolRate',),n)
        muxdata.update(rf)
        mux=indexed(muxdata,'MuxRowId')
        services=indexed(arrays(group.find('Service'),('ServiceRowId','Type','Name','Onid','Tsid','Sid','MuxRowId','Attribute')),'ServiceRowId')
        programmes=arrays(group.find('Programme'),('ServiceRowId','No','Flag','ListNo','MuxRowId'))
        seen=set();positions=set()
        for i,rawid in enumerate(programmes['ServiceRowId']):
            key=uint(rawid);pos=uint(programmes['No'][i],50000)
            if not pos or key in seen or pos in positions or key not in services or uint(programmes['ListNo'][i])!=0:
                raise ValueError('Sony KDL program referansı/sırası geçersiz.')
            seen.add(key);positions.add(pos)
            svc=services[key];mid=uint(svc['MuxRowId'])
            if mid not in mux or uint(programmes['MuxRowId'][i]) not in (65535,mid):
                raise ValueError('Sony KDL transponder referansı geçersiz.')
            tp=mux[mid];freq=uint(tp['Freq'])/1000;rate=uint(tp['SymbolRate'])/1000
            if not (30<=freq<=1000 if source=='DVB-C' else 1000<=freq<=30000) or not 0<rate<=100000:
                raise ValueError('Sony KDL RF parametresi geçersiz.')
            typ=uint(svc['Type'],255);name=svc['Name'].strip()
            attrs=dict(device_program_number=pos,source_list=source,delivery_system=source,
                       service_type=2 if typ in (2,10) else typ,dvb_service_type=typ,
                       service_id=uint(svc['Sid'],65535),frequency_mhz=freq,symbol_rate=rate,
                       encryption='scrambled' if uint(svc['Attribute'])&8 else 'FTA',
                       favorites=[f'FAV{j+1}' for j in range(4) if uint(programmes['Flag'][i])&(1<<j)],
                       favorite_state='known')
            for field,target in [('Onid','original_network_id'),('Tsid','transport_stream_id')]:
                value=uint(svc[field])
                if value<=65535:attrs[target]=value
            if source=='DVB-S':
                pol=tp.get('Pola')
                if pol not in ('H_L','V_R'):raise ValueError('Sony KDL polarizasyon kodu geçersiz.')
                attrs['polarization_code']=pol
                # H/L and V/R are ambiguous without LNB configuration.
            if not name:name=f'(Adsız servis #{pos})';attrs['name_missing']=True
            if len(name)>1024:raise ValueError('Sony KDL kanal adı uzun.')
            rows.append(channel(name,'sony-kdl-120',f'{source}:{key}',dict(service=svc,multiplex=tp,
                           programme={k:v[i] for k,v in programmes.items()}),**attrs))
            if len(rows)>50000:raise ValueError('Sony kanal sınırı.')
    return rows
