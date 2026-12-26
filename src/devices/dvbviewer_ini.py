"""Read-only DVBViewer channels INI importer (Channel0..N sections).

Validated against two public DVB-T exports (emitel.ini, lublin_lcn.ini).
Source files are never modified; device write-back is unsupported.
"""
import configparser
import re

FAMILY = 'DVBViewer INI'
_TUNER_TYPES = {'0': 'DVB-C', '1': 'DVB-S', '2': 'DVB-T'}
_SECTION_RE = re.compile(r'^Channel[0-9]+$')


def matches(data):
    """Identify a DVBViewer INI header by signature, never by extension."""
    if isinstance(data, bytes):
        try:
            text = data[:4096].decode('utf-8-sig', errors='ignore')
        except UnicodeError:
            return False
    else:
        text = str(data)[:4096]
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines or lines[0] != '[Channel0]':
        return False
    keys = set()
    for line in lines[1:40]:
        if line.startswith('['):
            break
        if '=' in line:
            keys.add(line.split('=', 1)[0].strip().casefold())
    return {'tunertype', 'frequency', 'sid'} <= keys


def _int(section, key, lo=0, hi=10**9):
    raw = section.get(key, '').strip()
    if not re.fullmatch(r'-?[0-9]+', raw):
        raise ValueError(f'DVBViewer INI sayısal alan geçersiz: {key}')
    value = int(raw)
    if not lo <= value <= hi:
        raise ValueError(f'DVBViewer INI değer aralık dışı: {key}')
    return value


def read_ini(text):
    from src.devices.device_import import channel
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    try:
        parser.read_string(text)
    except configparser.Error as exc:
        raise ValueError('DVBViewer INI ayrıştırılamadı.') from exc
    sections = parser.sections()
    if not sections:
        raise ValueError('DVBViewer INI kanal bölümü bulunamadı.')
    if len(sections) > 50_000:
        raise ValueError('DVBViewer INI kanal sayısı sınırı aşıldı.')
    rows = []
    seen = set()
    for index, sec_name in enumerate(sections):
        if not _SECTION_RE.fullmatch(sec_name) or sec_name in seen:
            raise ValueError('DVBViewer INI bölüm adı geçersiz veya yinelenmiş.')
        seen.add(sec_name)
        sec = parser[sec_name]
        tuner = sec.get('tunertype', '').strip()
        delivery = _TUNER_TYPES.get(tuner)
        if delivery is None:
            raise ValueError('DVBViewer INI desteklenmeyen tuner türü.')
        raw_freq = _int(sec, 'frequency', 1, 50_000_000)
        freq_mhz = raw_freq / 1000 if delivery in ('DVB-T', 'DVB-C') else raw_freq
        sid = _int(sec, 'sid', 0, 65535)
        onid = _int(sec, 'networkid', 0, 65535) if 'networkid' in sec else 0
        tsid = _int(sec, 'streamid', 0, 65535) if 'streamid' in sec else 0
        vpid = _int(sec, 'vpid', 0, 8191) if 'vpid' in sec else 0
        apid = _int(sec, 'apid', 0, 8191) if 'apid' in sec else 0
        enc_flags = _int(sec, 'encrypted', 0, 65535) if 'encrypted' in sec else None
        lcn = _int(sec, 'lcn', 0, 65535) if 'lcn' in sec else 0
        name = sec.get('name', '').strip()
        pos = lcn if lcn > 0 else index + 1
        service_type = 2 if vpid == 0 and apid > 0 else 1
        attrs = dict(
            device_program_number=pos,
            source_list=delivery,
            delivery_system=delivery,
            frequency_mhz=freq_mhz,
            service_id=sid,
            original_network_id=onid,
            transport_stream_id=tsid,
            video_pid=vpid,
            audio_pid=apid,
            service_type=service_type,
            favorite_state='unknown',
        )
        if enc_flags is not None:
            attrs['encrypted_flags'] = enc_flags
            attrs['encryption'] = 'scrambled' if enc_flags & 1 else 'FTA'
        if sec.get('category', '').strip():
            attrs['category'] = sec.get('category', '').strip()
        if sec.get('root', '').strip():
            attrs['root'] = sec.get('root', '').strip()
        if lcn > 0:
            attrs['lcn'] = lcn
        if not name:
            name = f'(Adsız servis #{pos})'
            attrs['name_missing'] = True
        rows.append(channel(name, 'dvbviewer-ini', sec_name, dict(sec), **attrs))
    return rows
