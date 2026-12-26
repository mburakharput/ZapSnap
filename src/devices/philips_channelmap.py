"""Read-only Philips legacy Setup/Broadcast XML profiles, independently validated."""
import re

FAMILY='Philips ChannelMap Setup/Broadcast XML'


def matches(root):
    return root.tag=='ChannelMap' and (root.find('./Channel/Setup') is not None or root.find('SatelliteListcopy') is not None)


def integer(node,key,lo=0,hi=65535):
    raw=node.get(key,'')
    if not re.fullmatch(r'[0-9]{1,10}',raw) or not lo<=int(raw)<=hi:
        raise ValueError('Philips ChannelMap sayısal alan geçersiz: '+key)
    return int(raw)


def decode_name(raw):
    if raw is None or len(raw)>5120:raise ValueError('Philips ad alanı eksik/uzun.')
    parts=raw.split()
    if len(parts)%2 or any(not re.fullmatch(r'0x[0-9a-fA-F]{2}',p) for p in parts):
        raise ValueError('Philips UTF-16LE alanı geçersiz.')
    return bytes(int(p,16) for p in parts).decode('utf-16-le').split('\0',1)[0].strip()


def read_map(root):
    from src.devices.device_import import channel
    rows=[];seen=set();kind=None
    for entry in root:
        if entry.tag=='SatelliteListcopy' and entry.text in ('true','false'):
            continue
        if entry.tag!='Channel' or [x.tag for x in entry]!=['Setup','Broadcast']:
            raise ValueError('Philips ChannelMap kayıt şeması geçersiz.')
        setup,broadcast=entry
        if len(setup) or len(broadcast) or integer(broadcast,'ChannelType')!=3:
            raise ValueError('Philips ChannelMap yayın şeması doğrulanmadı.')
        pos=integer(setup,'ChannelNumber',1,50000)
        freq=integer(broadcast,'Frequency',30,30000)
        rate=integer(broadcast,'SymbolRate',0,100000000)
        name=decode_name(setup.get('ChannelName'))
        attrs=dict(device_program_number=pos,frequency_mhz=freq,service_type=integer(broadcast,'ServiceType',1,2),
                   service_id=integer(broadcast,'Sid'),original_network_id=integer(broadcast,'Onid'),
                   transport_stream_id=integer(broadcast,'Tsid'),locked=bool(integer(setup,'ChannelLock',0,1)),
                   hidden=bool(integer(setup,'UserHidden',0,1) or integer(broadcast,'SystemHidden',0,1)),
                   favorite_state='unknown')
        raw_fav=integer(setup,'FavoriteNumber',0,50000)
        # Separate Favorite.xml is not mapped for this legacy variant.
        if raw_fav:attrs.update(favorites=[dict(list='FAV1',position=raw_fav)],favorite_state='known')
        if 'SatelliteName' in setup.attrib:
            source='DVB-S'
            if not 1000<=freq<=30000 or not 1<=rate<=100000 or 'DecoderType' in broadcast.attrib:
                raise ValueError('Philips uydu parametreleri geçersiz.')
            attrs.update(satellite=decode_name(setup.get('SatelliteName')),symbol_rate=rate,
                         polarization_code=integer(broadcast,'Polarization',0,1),lnb_number=integer(broadcast,'LNBNumber'))
            # Raw polarization is retained; direction mapping is not independently verified.
            m=re.search(r'\b(\d{1,3}(?:\.\d)?)([EW])$',attrs['satellite'],re.I)
            if m and float(m[1])<=180:attrs['orbital_position']=f'{float(m[1]):.1f}'+m[2].upper()
            key=str(pos)
        else:
            decoder=integer(broadcast,'DecoderType')
            source={2:'DVB-C',16:'DVB-T'}.get(decoder)
            if source is None or not 30<=freq<=1000 or (source=='DVB-C' and not 100000<=rate<=100000000) or (source=='DVB-T' and rate!=0):
                raise ValueError('Philips kablo/karasal parametreleri doğrulanmadı.')
            key=str(integer(broadcast,'UniqueID',1,1000000000))
            if source=='DVB-C':attrs['symbol_rate']=rate/1000
            attrs['encryption']='scrambled' if integer(setup,'Scrambled',0,1) else 'FTA'
        if kind is not None and kind!=source or key in seen:
            raise ValueError('Philips karma veya yinelenen kanal kaydı.')
        kind=source;seen.add(key)
        attrs.update(source_list=source,delivery_system=source)
        if not name:name=f'(Adsız servis #{pos})';attrs['name_missing']=True
        rows.append(channel(name,'philips-channelmap-legacy',f'{source}:{key}',{'Setup':setup.attrib,'Broadcast':broadcast.attrib},**attrs))
        if len(rows)>50000:raise ValueError('Philips kanal sınırı.')
    return rows
