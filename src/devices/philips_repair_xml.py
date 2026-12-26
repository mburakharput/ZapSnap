"""Read-only Philips Repair XML importer (<ChannelMap> and <ECSM><ChannelMap>).

Validated against two public exports: CM_TPM1013E_LA_CK.xml (analog/DVB-C)
and CM_T923E_LA_CK.xml (DVB-S). Source files are never modified.
"""
import re
import xml.etree.ElementTree as ET

FAMILY = 'Philips Repair XML'
_MEDIA = {'dvbs': 'DVB-S', 'dvbc': 'DVB-C', 'dvbt': 'DVB-T', 'analog': 'analog'}
_BARE_AMP_RE = re.compile(r'&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)')
_CTRL_RE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f]')
_ORBIT_RE = re.compile(r'(\d{1,3}(?:\.\d+)?)\s*([EW])\b', re.I)


def _decode(blob):
    return blob.decode('utf-16' if blob.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig')


def looks_like_repair_xml(blob):
    """Cheap signature check before generic XML parsing (handles bare '&' in names)."""
    if not isinstance(blob, (bytes, bytearray)):
        return False
    raw = bytes(blob[:2048])
    if not (raw.lstrip().startswith(b'<') or raw.startswith((b'\xff\xfe', b'\xfe\xff', b'\xef\xbb\xbf<'))):
        return False
    try:
        text = _decode(raw)
    except UnicodeError:
        return False
    head = text.upper()
    if '<!DOCTYPE' in head or '<!ENTITY' in head:
        return False
    return ('<ECSM>' in head or '<CHANNELMAP>' in head) and 'PRESETNUMBER=' in head


def _int(node, key, default=0, lo=0, hi=10**9):
    raw = (node.get(key) or '').strip()
    if not raw:
        return default
    if not re.fullmatch(r'[0-9]+', raw):
        raise ValueError(f'Philips Repair XML sayısal alan geçersiz: {key}')
    value = int(raw)
    if not lo <= value <= hi:
        raise ValueError(f'Philips Repair XML değer aralık dışı: {key}')
    return value


def _clean_text(value):
    return ' '.join(_CTRL_RE.sub(' ', str(value or '')).replace('\r', ' ').replace('\n', ' ').split())


def read_blob(blob):
    from src.devices.device_import import channel
    text = _decode(blob)
    upper = text.upper()
    if '<!DOCTYPE' in upper or '<!ENTITY' in upper:
        raise ValueError('DTD/ENTITY içeren XML kabul edilmez.')
    # Certain Philips Repair exports omit escaping bare '&' in channel names.
    sanitized = _BARE_AMP_RE.sub('&amp;', text)
    root = ET.fromstring(sanitized)
    if root.tag == 'ECSM':
        cmap = root.find('ChannelMap')
        variant = 'ECSM'
    elif root.tag == 'ChannelMap':
        cmap = root
        variant = 'ChannelMap'
    else:
        raise ValueError('Philips Repair XML kök etiketi desteklenmiyor.')
    if cmap is None:
        raise ValueError('Philips Repair XML ChannelMap düğümü bulunamadı.')
    entries = cmap.findall('Channel')
    if not entries:
        raise ValueError('Philips Repair XML kanal kaydı bulunamadı.')
    if len(entries) > 50_000:
        raise ValueError('Philips Repair XML kanal sayısı sınırı aşıldı.')
    rows = []
    for index, entry in enumerate(entries, 1):
        setup = entry.find('Setup')
        bcast = entry.find('Broadcast')
        if setup is None or bcast is None:
            raise ValueError('Philips Repair XML Setup/Broadcast düğümü eksik.')
        medium = (bcast.get('medium') or '').strip().casefold()
        delivery = _MEDIA.get(medium)
        if delivery is None:
            raise ValueError('Philips Repair XML desteklenmeyen yayın türü.')
        preset = _int(setup, 'presetnumber', default=index, lo=0, hi=65535)
        raw_freq = _int(bcast, 'frequency', lo=0, hi=50_000_000)
        freq_mhz = (raw_freq / 1000) if delivery in ('DVB-C', 'DVB-T', 'analog') and raw_freq >= 1000 else raw_freq
        raw_rate = _int(bcast, 'symbolrate', default=0, lo=0, hi=100_000_000)
        symbol_rate = (raw_rate / 1000) if delivery == 'DVB-C' and raw_rate >= 100000 else raw_rate
        name = _clean_text(setup.get('name'))
        attrs = dict(
            device_program_number=preset,
            source_list=delivery,
            delivery_system=delivery,
            frequency_mhz=freq_mhz,
            service_id=_int(bcast, 'serviceID', lo=0, hi=65535),
            original_network_id=_int(bcast, 'ONID', lo=0, hi=65535),
            transport_stream_id=_int(bcast, 'TSID', lo=0, hi=65535),
            repair_xml_variant=variant,
            favorite_state='unknown',
        )
        if symbol_rate:
            attrs['symbol_rate'] = symbol_rate
        if bcast.get('modulation'):
            attrs['modulation'] = _clean_text(bcast.get('modulation'))
        sat_name = _clean_text(bcast.get('satellitename'))
        if sat_name:
            attrs['satellite'] = sat_name
            match = _ORBIT_RE.search(sat_name)
            if match and float(match.group(1)) <= 180:
                attrs['orbital_position'] = f'{float(match.group(1)):.1f}{match.group(2).upper()}'
        if not name:
            name = f'(Adsız servis #{preset})'
            attrs['name_missing'] = True
        rows.append(channel(name, 'philips-repair-xml', f'{delivery}:{index}:{preset}',
                            {'Setup': dict(setup.attrib), 'Broadcast': dict(bcast.attrib)}, **attrs))
    return rows
