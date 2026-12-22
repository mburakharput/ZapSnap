"""Read-only readers for specific, evidence-checked Philips ChannelMap exports.

Only ChannelMap_125 MtkChannelList.xml and ChannelMap_30 Android TV
channels SQLite schemas are supported. No write-back or brand-based guesswork.
"""

def _text(element, key):
    value = element.findtext(key)
    return value.strip() if isinstance(value, str) else ''


def _integer(value, default=None):
    try:
        if value is None or value == '': return default
        return int(value)
    except (ValueError, TypeError):
        return default


def matches_mtk(root):
    if root.tag != 'service_list_transfer':
        return False
    lists = root.find('service_list_infos')
    if lists is None or not lists.findall('service_list_info'):
        return False
    return all(group.get('service_list_id') and group.get('service_list_type') and
               group.findall('service_info') for group in lists.findall('service_list_info'))


def read_mtk(root, make_channel):
    if not matches_mtk(root):
        raise ValueError('Philips ChannelMap 125: beklenen XML şeması yok.')
    output = []
    seen = set()
    for group in root.find('service_list_infos').findall('service_list_info'):
        scope = group.get('service_list_id')
        for entry in group.findall('service_info'):
            name = _text(entry, 'service_name')
            record = _text(entry, 'record_id')
            if not name or not record or record in seen or len(name)>1024 or len(record)>512:
                raise ValueError('Philips ChannelMap 125: eksik/yinelenen/uzun kanal kimliği.')
            seen.add(record)
            raw = {child.tag: (child.text or '') for child in entry}
            encrypted = _integer(raw.get('scrambled'))
            output.append(make_channel(name, 'philips-channelmap-125', record, raw,
                device_program_number=_integer(raw.get('major_channel_number')),
                service_id=_integer(raw.get('service_id')),
                service_type=_integer(raw.get('sdt_service_type')),
                transport_stream_id=_integer(raw.get('transport_stream_id')),
                original_network_id=_integer(raw.get('original_network_id')),
                frequency_mhz=_integer(raw.get('frequency')),
                symbol_rate=_integer(raw.get('symbol_rate')),
                satellite=raw.get('satelliteName',''),
                source_list=scope,
                encryption='scrambled' if encrypted else 'FTA' if encrypted == 0 else 'unknown'))
    return output


REQUIRED_ANDROID = {'_id','type','service_type','original_network_id',
                    'transport_stream_id','service_id','display_number','display_name'}


def matches_android_tv(names, columns):
    return 'channels' in names and REQUIRED_ANDROID <= columns


def read_android_tv(conn, make_channel, fetch_records, get_tables):
    if 'channels' not in get_tables(conn):
        raise ValueError('Philips ChannelMap 30: channels tablosu yok.')
    names = {r[1].decode('utf-8') if isinstance(r[1],bytes) else r[1]
             for r in conn.execute('PRAGMA table_info("channels")')}
    if not matches_android_tv(get_tables(conn), names):
        raise ValueError('Philips ChannelMap 30: beklenen Android TV şeması yok.')
    rows=[];seen=set()
    for r in fetch_records(conn, 'channels'):
        record = r['_id']
        if record in seen or record is None:
            raise ValueError('Philips ChannelMap 30: yinelenen kanal kimliği.')
        seen.add(record)
        raw = dict(r)
        name = raw.get('display_name')
        if isinstance(name, bytes): name=name.decode('utf-8', errors='replace')
        if not isinstance(name,str) or not name.strip() or len(name)>1024:
            raise ValueError('Philips ChannelMap 30: geçersiz kanal adı.')
        typ = raw.get('type')
        srv = raw.get('service_type')
        if isinstance(typ,bytes): typ=typ.decode('utf-8',errors='replace')
        if isinstance(srv,bytes): srv=srv.decode('utf-8',errors='replace')
        num=raw.get('display_number')
        if isinstance(num,bytes): num=num.decode('utf-8',errors='replace')
        service_type = 2 if srv == 'SERVICE_TYPE_AUDIO' else 1 if srv == 'SERVICE_TYPE_AUDIO_VIDEO' else None
        rows.append(make_channel(name.strip(), 'philips-channelmap-30', record, raw,
            device_program_number=_integer(num),service_id=raw.get('service_id'),
            original_network_id=raw.get('original_network_id'),
            transport_stream_id=raw.get('transport_stream_id'),
            service_type=service_type,source_list=typ or '',
            favorite_state='unknown',encryption='unknown'))
    return rows


# Companion favorite mappings are opt-in, read-only and schema-specific.
def _favorite_label(value):
    import re
    if not isinstance(value, str) or not re.fullmatch(r'(?:0x[0-9a-fA-F]{2})(?:\s+0x[0-9a-fA-F]{2})*', value):
        raise ValueError('Philips favori liste adı geçersiz.')
    raw = bytes(int(part,16) for part in value.split())
    if len(raw)>256 or len(raw)%2:
        raise ValueError('Philips favori liste adı boyutu geçersiz.')
    return raw.decode('utf-16-le', errors='strict').rstrip('\x00').strip()


def attach_mtk_favorites(channels, root):
    """Map observed ChannelMap_125 UniqueID '<record number>2' to record_id suffix.

    A mismatched or ambiguous companion raises rather than assigning a favorite to
    an unrelated channel. Only schema-matched MTK rows may be updated.
    """
    from decimal import Decimal, InvalidOperation
    if root.tag != 'FavoriteListMAP':
        raise ValueError('Philips Favorite.xml kök şeması geçersiz.')
    if len(channels)>50000 or len(root)>32:
        raise ValueError('Philips favori boyut sınırı aşıldı.')
    mapping={}
    for row in channels:
        if row['attrs'].get('source_format') != 'philips-channelmap-125':
            raise ValueError('Philips favorileri yalnızca ChannelMap 125 kanalları içindir.')
        record=row['attrs']['source_record_id']
        suffix=record.rsplit('/',1)[-1]
        if not suffix.isascii() or not suffix.isdecimal() or suffix in mapping:
            raise ValueError('Philips kanal kayıt kimliği belirsiz.')
        mapping[suffix]=row
    seen_lists=set()
    pending={key:[] for key in mapping}
    for entry in root:
        if entry.tag!='FavoriteList':
            raise ValueError('Philips favori liste şeması beklenmiyor.')
        index=entry.get('Index')
        if not index or not index.isascii() or not index.isdecimal() or index in seen_lists:
            raise ValueError('Philips favori liste kimliği yineleniyor.')
        seen_lists.add(index)
        label=_favorite_label(entry.get('Name')) or ('Favori '+index)
        seen_ids=set()
        if len(entry)>50000: raise ValueError('Philips favori kayıt sınırı aşıldı.')
        for fav in entry:
            if fav.tag!='FavoriteChannel':
                raise ValueError('Philips favori kanal şeması beklenmiyor.')
            uid=fav.findtext('UniqueID')
            if uid is None or not uid.isascii() or not uid.isdecimal() or not uid.endswith('2'):
                raise ValueError('Philips favori kanal kimliği geçersiz.')
            suffix=uid[:-1]
            if not suffix or suffix not in mapping or uid in seen_ids:
                raise ValueError('Philips favori kanal eşleştirmesi belirsiz.')
            seen_ids.add(uid)
            rank=fav.findtext('FavNumber')
            try:
                pos=Decimal(rank)
                if not pos.is_finite() or pos<0: raise ValueError()
            except (InvalidOperation,TypeError,ValueError):
                raise ValueError('Philips favori sırası geçersiz.') from None
            pending[suffix].append({'list':label,'position':str(pos),'source_list_id':index})
    for suffix, row in mapping.items():
        values=pending[suffix]
        row['attrs']['favorites']=values
        row['attrs']['favorite_state']='known'
        row['favorite']=bool(values)
    return {'lists':len(seen_lists),'memberships':sum(map(len,pending.values()))}


def attach_android_favorites(channels, conn, get_tables):
    """Attach ChannelMap_30 list.db favorites using verified Android _id links."""
    import re
    names=get_tables(conn)
    if 'List' not in names: raise ValueError('Philips list.db List tablosu eksik.')
    mapping={}
    for row in channels:
        if row['attrs'].get('source_format')!='philips-channelmap-30':
            raise ValueError('Philips list.db yalnızca ChannelMap 30 içindir.')
        key=int(row['attrs']['source_record_id'])
        if key in mapping: raise ValueError('Philips kanal kimliği yineleniyor.')
        mapping[key]=row
    pending={k:[] for k in mapping}
    lists=conn.execute('SELECT list_id,list_name FROM "List"').fetchmany(33)
    if len(lists)>32: raise ValueError('Philips liste sayısı sınırı aşıldı.')
    seen=set()
    for list_id, name in lists:
        if not isinstance(list_id,int) or list_id<=0 or list_id>32 or list_id in seen:
            raise ValueError('Philips liste kimliği geçersiz.')
        seen.add(list_id)
        # Observed ChannelMap_30 layout: list IDs 1-4 = TList1-4,
        # 5-8 = CList1-4, 9-12 = SList1-4. Unknown sets fail closed.
        if list_id <= 4: table='TList'+str(list_id)
        elif list_id <= 8: table='CList'+str(list_id-4)
        elif list_id <= 12: table='SList'+str(list_id-8)
        else: raise ValueError('Philips list.db tanınmayan liste numarası.')
        if table not in names:
            raise ValueError('Philips list.db üyelik tablosu eksik.')
        label=name.decode('utf-8',errors='strict') if isinstance(name,bytes) else name
        if not isinstance(label,str) or len(label)>128: raise ValueError('Philips liste adı geçersiz.')
        label=label.strip() or 'Favori '+str(list_id)
        seen_channel=set()
        entries=conn.execute('SELECT channel_id,rank FROM "'+table+'"').fetchmany(50001)
        if len(entries)>50000: raise ValueError('Philips favori üyelik sınırı aşıldı.')
        for cid,rank in entries:
            if not isinstance(cid,int) or cid not in mapping or cid in seen_channel:
                raise ValueError('Philips list.db kanal eşleştirmesi geçersiz.')
            seen_channel.add(cid)
            pending[cid].append({'list':label,'position':str(rank),'source_list_id':list_id})
    for cid,row in mapping.items():
        values=pending[cid]
        row['attrs']['favorites']=values
        row['attrs']['favorite_state']='known'
        row['favorite']=bool(values)
    return {'lists':len(seen),'memberships':sum(map(len,pending.values()))}
