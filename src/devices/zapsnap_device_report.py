"""Read-only format compatibility check; never interprets a filename as proof of support."""
from collections import Counter
from pathlib import Path
import hashlib
import zipfile
import tarfile
import sqlite3
import re
import csv
import xml.etree.ElementTree as ET

MAX_SOURCE_BYTES = 64 * 1024 * 1024


def inspect_channel_source(path, *, include_preview=False):
    """Return a privacy-minimised diagnostic; do not change source or local settings.

    Unsupported formats produce a *negative* result. Only successful parsing is
    reported as supported. Device exports are always read-only in ZapSnap.
    """
    source = Path(path)
    if not source.is_file() or source.is_symlink():
        raise ValueError('Düzenli ve bağlantı olmayan bir dosya seçin.')
    size = source.stat().st_size
    if size > MAX_SOURCE_BYTES:
        raise ValueError('Dosya inceleme sınırı olan 64 MiB değerini aşıyor.')
    with source.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    from src.devices.zapsnap_schema_probe import schema_evidence
    with source.open('rb') as stream:
        evidence = schema_evidence(stream.read(128))
    from src.channels.zapsnap_legacy_core import detect_file_format, load_file
    kind = detect_file_format(source)
    result = {'supported': False, 'source_name': source.name, 'size_bytes': size,
              'sha256': digest, 'detected_kind': kind, 'device_export_supported': False,
              'channel_count': 0, 'family': '', 'warnings': [], 'error': '',
              'schema_version': evidence['version'], 'diagnostic_code': ''}
    try:
        if kind == 'lamedb' and evidence['family'] == 'Enigma2' and not evidence['verified_reader'] and evidence['version'] != 'lamedb v5':
            result['family'] = 'Enigma2'
            result['diagnostic_code'] = 'UNSUPPORTED_SCHEMA_VERSION'
            result['error'] = 'Enigma2 ' + evidence['version'] + ': doğrulanmış okuyucu henüz bulunmuyor.'
            return result
        if kind == 'device':
            from src.devices.device_import import load_device_file
            channels, family = load_device_file(source)
            attrs = [row.get('attrs', {}) for row in channels]
        elif kind == 'lamedb':
            from src.devices.dreamstar_import import parse_enigma_lamedb
            channels, _ = parse_enigma_lamedb(source.read_bytes())
            family = 'Enigma2 ' + evidence['version']
            attrs = [row.get('attrs', {}) for row in channels]
        else:
            channels = load_file(source)
            family = {'json':'ZapSnap JSON', 'csv':'ZapSnap CSV', 'm3u':'M3U/M3U8'}[kind]
            attrs = [getattr(row, 'attrs', {}) for row in channels]
        enigma_diagnostics = None
        if kind == 'device' and family.startswith('Dreamstar'):
            from src.devices.dreamstar_import import inspect_backup
            _, enigma_diagnostics = inspect_backup(source)
        if not channels:
            raise ValueError('Kanal kaydı bulunamadı.')
        if len(channels) > 50000:
            raise ValueError('Kanal sayısı sınırını aşıyor.')
        # Only aggregate metadata. Do not disclose channel names, URLs or device PII.
        sources = Counter(str(a.get('source_list', '')) for a in attrs if a.get('source_list'))
        result.update(supported=True, diagnostic_code='VERIFIED_READ',
                      schema_version=(('lamedb v' + str(enigma_diagnostics['schema_version'])) if enigma_diagnostics else evidence['version']),
                      channel_count=len(channels), family=family,
                      source_list_count=len(sources))
        if family == 'Samsung SCM 1201':
            result['schema_version'] = 'SCM 1201'
        elif family == 'LG binary TLL (ACT)':
            variants={name.split(':',1)[0] for name in sources}
            result['schema_version'] = 'ACT ' + ', '.join(sorted(variants))
            if variants & {'LK450','LT380H','LW4500','LX9500','PN6500','PT353'}:
                result['warnings'].append('Bu ACT profillerinde firmware CRC, favori sırası ve şifreleme doğrulanmadı.')
            if 'LT380H' in variants:
                result['warnings'].append('Otel TV ek bloğu yapısal olarak doğrulandı, kanal olarak okunmadı.')
        elif family in ('LG binary TLL (ACT/DVB-S)', 'CMDB analog cable'):
            result['schema_version'] = ', '.join(sorted(sources))
        elif family == 'SatcoDX 103/105':
            result['schema_version'] = ', '.join(sorted(sources))
        elif family == 'SDX CDX JSON V100':
            result['schema_version'] = 'CDX V100'
        elif family == 'CHMAX v1 JSON':
            result['schema_version'] = 'CHMAX v1'
        elif family in ('Toshiba chmgt ZIP','Philips ChannelMap Setup/Broadcast XML'):
            result['schema_version'] = ', '.join(sorted(sources))
        elif family == 'Sony KDL SdbXml 1.2.0':
            result['schema_version'] = 'FormatVer 1.2.0 (CRC)'
        elif family == 'Sony Bravia MediaTek XML (DVB-C)':
            result['schema_version'] = 'MediaTek DVB-C XML'
            result['warnings'].append('Serileştirilmiş RF/favori bölümü okunmadı; yalnızca açık servis alanları kullanıldı.')
        elif family == 'Philips ChannelMap 1.1 binary backup':
            result['schema_version'] = 'ChannelMap 1.1 binary ' + ', '.join(sorted(sources))
            skipped=max((a.get('unsupported_record_count',0) for a in attrs),default=0)
            if skipped:
                result['warnings'].append(f'Analog/karasal {skipped} kayıt bu okuyucu tarafından alınmadı.')
            result['warnings'].append('TV/radyo türü ve kesin yörünge derecesi doğrulanmadı; cihaz geri yazma kapalı.')
        elif family == 'Philips ChannelMap 30 binary backup':
            result['schema_version'] = 'ChannelMap 30 binary backup ' + ', '.join(sorted(sources))
            if any(a.get('tv_manifest_crc_mismatch') for a in attrs):
                result['warnings'].append('tv.db CRC manifestle uyuşmadı; tüm aktif servis kimlikleri, numaraları ve türleri ikili tablolarla eşleşti.')
            for key,label in (('android_name_conflict_count','Android ad farkı'),('map_name_conflict_count','Kablo haritası ad farkı'),('map_only_record_count','Yalnız kablo haritasında bulunan, alınmayan kayıt')):
                count=max((a.get(key,0) for a in attrs),default=0)
                if count:result['warnings'].append(f'{label}: {count}')
        elif family == 'Philips ChannelMap 30 binary':
            result['schema_version'] = 'ChannelMap 30 binary ' + ', '.join(sorted(sources))
            result['warnings'].append('Yalnız dijital ikili kayıtlar; eşlik eden veritabanları ve favoriler okunmadı.')
        elif family == 'Toshiba settingsDB SQLite':
            result['schema_version'] = 'settingsDB DVB-S/analog'
        elif family == 'Grundig CONFIG XML':
            result['schema_version'] = 'CONFIG ' + ', '.join(sorted(sources))
        elif family == 'DVBViewer INI':
            result['schema_version'] = 'INI ' + ', '.join(sorted(sources))
        elif family == 'Philips Repair XML':
            result['schema_version'] = 'Repair XML ' + ', '.join(sorted(sources))
        if any(a.get('name_missing') for a in attrs):
            result['warnings'].append('Bazı etkin hizmetlerin ad alanı boş; adsız servis olarak işaretlendiler.')
        if include_preview:
            # Explicit on-screen preview only; diagnostics remain privacy-minimised.
            result['preview_names'] = [safe_preview_name(
                row.get('name', '') if isinstance(row, dict) else getattr(row, 'name', ''))
                for row in channels[:12]]
            result['preview_total'] = len(channels)
        if enigma_diagnostics is not None:
            result['enigma2'] = {
                'transponder_count': enigma_diagnostics['transponder_count'],
                'bouquet_count': len(enigma_diagnostics['bouquets']),
                'matched_favorite_count': sum(1 for a in attrs if a.get('favorite_state') == 'yes'),
                'index_present': enigma_diagnostics['bouquet_index_present'],
                'index_entries': enigma_diagnostics['bouquet_indexed_count'],
            }
            if not enigma_diagnostics['bouquet_index_present']:
                result['warnings'].append('Bouquet dizini bulunamadı; favori kapsamı eksik olabilir.')
            elif enigma_diagnostics['bouquet_indexed_count'] != len(enigma_diagnostics['bouquets']):
                result['warnings'].append('Bouquet diziniyle arşivdeki favori dosyaları birebir örtüşmüyor.')
        if kind in ('device', 'lamedb'):
            result['warnings'].append('Cihaza geri yükleme/dışa aktarma doğrulanmadı; yalnızca içe aktarma destekleniyor.')
            if any(a.get('favorite_state', 'unknown') == 'unknown' for a in attrs):
                result['warnings'].append('Bazı favori üyelikleri bilinmiyor; korunacağı garanti edilemez.')
        else:
            result['warnings'].append('Genel liste biçimi bir televizyonun yerel yedeği değildir.')
    except (ValueError, OSError, UnicodeError, KeyError, TypeError, IndexError,
            zipfile.BadZipFile, tarfile.TarError, sqlite3.DatabaseError,
            csv.Error, ET.ParseError) as exc:
        # Avoid embedding vendor field values or arbitrary source bytes in error text.
        from src.devices.dreamstar_import import UnsupportedV5Variant
        from src.devices.panasonic_svl import SvlChecksumError
        if isinstance(exc, SvlChecksumError):
            result.update(family='Panasonic SVL', diagnostic_code='INVALID_SVL_CRC',
                          error='Panasonic SVL: dosya CRC-32 doğrulamasından geçmedi.')
            return result
        result['diagnostic_code'] = ('UNSUPPORTED_SCHEMA_VARIANT' if isinstance(exc, UnsupportedV5Variant)
                                     else 'INVALID_ARCHIVE' if isinstance(exc, (zipfile.BadZipFile, tarfile.TarError))
                                     else 'SCHEMA_NOT_VERIFIED')
        result['error'] = type(exc).__name__ + ': Dosya şeması doğrulanamadı veya desteklenmiyor.'
    return result


def safe_preview_name(name):
    """Remove invisible controls; cap user-supplied text before showing it."""
    text = str(name)
    text = ''.join(ch if ch.isprintable() and ch not in '\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069' else ' ' for ch in text)
    return text[:80] + ('…' if len(text) > 80 else '')


def format_report(report, *, show_preview=False):
    lines = [
        'ZapSnap — Salt Okunur Dosya Uyumluluk Raporu',
        'Dosya: ' + report['source_name'],
        'Boyut (bayt): ' + str(report['size_bytes']),
        'SHA-256: ' + report['sha256'],
        'Tanıma sonucu: ' + ('DOĞRULANDI' if report['supported'] else 'DESTEKLENMİYOR / DOĞRULANAMADI'),
        'Biçim: ' + (report['family'] or report['detected_kind']),
        'Şema sürümü: ' + (report.get('schema_version') or 'Belirlenemedi'),
        'Tanılama kodu: ' + (report.get('diagnostic_code') or 'YOK'),
        'Kanal sayısı: ' + str(report['channel_count']),
        'Cihaza dışa aktarma: DESTEKLENMİYOR',
    ]
    if report.get('enigma2'):
        info = report['enigma2']
        lines.extend(('Enigma2 transponder: ' + str(info['transponder_count']),
                      'Bouquet dosyası: ' + str(info['bouquet_count']),
                      'Eşleşen favori kanal: ' + str(info['matched_favorite_count']),
                      'Bouquet dizini: ' + ('VAR' if info['index_present'] else 'YOK')))
    if show_preview and report.get('supported') and 'preview_names' in report:
        lines.append('')
        lines.append('Yalnızca bu pencerede gösterilen kanal önizlemesi (en fazla 12):')
        lines.extend(f'{index}. {name}' for index, name in enumerate(report['preview_names'], 1))
        remaining = report['preview_total'] - len(report['preview_names'])
        if remaining > 0:
            lines.append(f'… {remaining} kayıt daha (gösterilmiyor).')
    for warning in report.get('warnings', []):
        lines.append('Uyarı: ' + warning)
    if report.get('error'):
        lines.append('Tanılama: ' + report['error'])
    lines.append('Dosya değiştirilmedi. Biçim desteği marka/model genel uyumluluğu anlamına gelmez.')
    return '\n'.join(lines)
