"""Conservative RF-only comparison against a world transponder snapshot.

Never mutates channels, predicts service names, or proposes retuning by itself.
Orbit labels are physical coordinates; OpenPLi position codes can instead
contain band-specific offsets, so the labels take precedence.
"""
from bisect import bisect_left,bisect_right
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal,InvalidOperation
import csv
import io
import re
from src.satellites.transponders import csv_value

FEC={'0':'Otomatik','1':'1/2','2':'2/3','3':'3/4','4':'5/6','5':'7/8',
     '6':'8/9','7':'3/5','8':'4/5','9':'9/10','10':'6/7','15':'Yok'}
MODULATION={'0':'Otomatik','1':'QPSK','2':'8PSK','3':'QAM16','4':'16APSK','5':'32APSK'}
STREAM_FIELDS=('is_id','pls_mode','pls_code','t2mi_plp_id','t2mi_pid')
STATUS={'exact':'RF eşleşiyor','near':'Yakın RF adayı','ambiguous':'Birden fazla aday',
        'stream_unknown':'Akış bilgisi eksik','no_match':'Katalogda RF eşleşmesi yok',
        'missing':'RF alanları eksik/belirsiz','non_satellite':'Uydu yayını değil'}


def code_label(code, mapping):
    return mapping.get(str(code),f'Kod {code}' if str(code) else 'Belirtilmemiş')


def orbit_values(value):
    """Only unambiguous E/W coordinates stated in text, not a satellite guess."""
    values=set()
    for match in re.finditer(r'(?<![\d.])(\d{1,3}(?:[.,]\d)?)\s*°?\s*([EW])\b',str(value or ''),re.I):
        number=Decimal(match[1].replace(',','.'))
        if number<=180:
            values.add(int(number*10)*(-1 if match[2].upper()=='W' else 1))
    return values


def orbit_label(value):
    if value is None:return ''
    return f'{abs(value)/10:.1f}°'+('W' if value<0 else 'E')


def rf_orbit(row):
    # A single physical position in the source label, never a band slot code.
    match=re.match(r"^\s*(\d{1,3}(?:[.,]\d)?\s*°?\s*[EW])\b",row.satellite,re.I)
    values=orbit_values(match[1]) if match else set()
    return next(iter(values)) if len(values)==1 else None


def rf_band(row):
    found=re.search(r'\b(C|Ku|Ka)-band\b',row.satellite,re.I)
    return {'c':'C','ku':'Ku','ka':'Ka'}[found[1].lower()] if found else ''


def stream_label(row):
    attrs=dict(row.attributes)
    return ' · '.join(f'{key}={attrs[key]}' for key in STREAM_FIELDS if key in attrs)


def number_scaled(value, factor, minimum, maximum):
    if isinstance(value,bool) or value is None:return None
    try:
        raw=Decimal(str(value).strip())*factor
        if not raw.is_finite() or not minimum<=raw<=maximum or raw!=raw.to_integral_value():return None
        return int(raw)
    except (InvalidOperation,ValueError,OverflowError):
        return None


def channel_orbit(attrs):
    values=orbit_values(attrs.get('orbital_position'))
    satellite=str(attrs.get('satellite') or '')
    lead=re.match(r'^\s*(\d{1,3}(?:[.,]\d)?\s*°?\s*[EW])\b',satellite,re.I)
    if lead:values.update(orbit_values(lead[1]))
    else:
        # A suffix such as 'Astra 2E' can be a spacecraft name, not an
        # orbital position; only decimal or degree-marked suffixes qualify.
        suffix=re.search(r'(\d{1,3}(?:[.,]\d\s*°?\s*|\s*°\s*)[EW])\s*$',satellite,re.I)
        if suffix:values.update(orbit_values(suffix[1]))
    if attrs.get('orbital_position_tenths') not in (None,''):
        explicit=number_scaled(attrs['orbital_position_tenths'],1,-1800,1800)
        if explicit is None:return None
        values.add(explicit)
    return next(iter(values)) if len(values)==1 else None


def polarization(value):
    m=re.fullmatch(r'([HVLR])(?:\s*-\s*[^\r\n]+)?',str(value or '').strip(),re.I)
    return m[1].upper() if m else ''


@dataclass(frozen=True)
class AuditRow:
    index: int
    name: str
    orbit: int|None
    frequency_khz: int|None
    symbol_rate: int|None
    polarization: str
    status: str
    candidates: tuple=()


def audit_channels(channels, catalog, *, frequency_tolerance_khz=2000, rate_tolerance=250000):
    """One result per input row; tolerances are search aids, not proof of tuning."""
    if not 0<=frequency_tolerance_khz<=10000 or not 0<=rate_tolerance<=1000000:
        raise ValueError('RF karşılaştırma toleransı sınır dışında.')
    grouped=defaultdict(list)
    for row in catalog:
        orbit=rf_orbit(row)
        if orbit is not None:
            grouped[orbit,row.polarization].append(row)
    index={}
    for key,rows in grouped.items():
        ordered=sorted(rows,key=lambda r:r.frequency_khz)
        index[key]=([r.frequency_khz for r in ordered],ordered)
    result=[]
    for i,channel in enumerate(channels,1):
        attrs=channel.attrs if isinstance(channel.attrs,dict) else {}
        delivery=str(attrs.get('delivery_system','')).upper()
        orbit=channel_orbit(attrs)
        freq=number_scaled(attrs.get('frequency_mhz'),1000,100000,100000000)
        rate=number_scaled(attrs.get('symbol_rate'),1000,1,200000000)
        pol=polarization(attrs.get('polarization'))
        args=(i,str(channel.name),orbit,freq,rate,pol)
        if delivery.startswith(('DVB-C','DVB-T','ANALOG','ATSC','ISDB','IP')):
            result.append(AuditRow(*args,'non_satellite'));continue
        if orbit is None or freq is None or rate is None or not pol:
            result.append(AuditRow(*args,'missing'));continue
        system=str(attrs.get('system','')).upper()
        if system not in ('DVB-S','DVB-S2','DVB-S2X'):
            # Many device readers use DVB-S as a family label; only a stated
            # S2/S2X delivery type can safely narrow the search here.
            system=delivery if delivery in ('DVB-S2','DVB-S2X') else ''
        frequencies,rows=index.get((orbit,pol),([],[]))
        lower=bisect_left(frequencies,freq-frequency_tolerance_khz)
        upper=bisect_right(frequencies,freq+frequency_tolerance_khz)
        candidates=[]
        for row in rows[lower:upper]:
            if abs(row.symbol_rate-rate)>rate_tolerance or (system and row.system!=system):continue
            raw=dict(row.attributes)
            if any(attrs.get(key) not in (None,'') and str(attrs[key])!=raw.get(key) for key in STREAM_FIELDS):
                continue
            candidates.append(row)
        exact=[r for r in candidates if (r.frequency_khz,r.symbol_rate)==(freq,rate)]
        chosen=tuple(exact or candidates)
        if not chosen:status='no_match'
        elif len(chosen)>1:status='ambiguous'
        elif any(key in dict(chosen[0].attributes) and attrs.get(key) in (None,'') for key in STREAM_FIELDS):
            status='stream_unknown'
        else:status='exact' if exact else 'near'
        result.append(AuditRow(*args,status,chosen))
    return tuple(result)


def export_audit_csv(rows):
    out=io.StringIO(newline='')
    writer=csv.writer(out)
    writer.writerow(('index','channel','orbit','frequency_khz','symbol_rate','polarization','status',
                     'candidate_count','candidate_details'))
    for r in rows:
        candidates=' | '.join(f'{t.satellite}; {t.frequency_khz} kHz; {t.symbol_rate} sym/s; {t.system}; {stream_label(t)}' for t in r.candidates)
        writer.writerow((r.index,csv_value(r.name),orbit_label(r.orbit),r.frequency_khz,r.symbol_rate,r.polarization,
                         r.status,len(r.candidates),csv_value(candidates)))
    return out.getvalue()


@dataclass(frozen=True)
class RfSuggestion:
    """Read-only proposed RF correction for a unique near-match carrier."""
    index: int
    channel: str
    old_frequency_khz: int
    new_frequency_khz: int
    old_symbol_rate: int
    new_symbol_rate: int
    polarization: str
    satellite: str
    system: str


def suggest_rf_updates(audit_rows) -> tuple[RfSuggestion, ...]:
    """Return conservative RF adjustment suggestions without mutating any channel.

    Only unambiguous single-candidate 'near' results are emitted.
    """
    suggestions = []
    for row in audit_rows:
        if row.status != 'near' or len(row.candidates) != 1:
            continue
        if row.frequency_khz is None or row.symbol_rate is None:
            continue
        cand = row.candidates[0]
        if (cand.frequency_khz, cand.symbol_rate) == (row.frequency_khz, row.symbol_rate):
            continue
        suggestions.append(RfSuggestion(
            index=row.index,
            channel=row.name,
            old_frequency_khz=row.frequency_khz,
            new_frequency_khz=cand.frequency_khz,
            old_symbol_rate=row.symbol_rate,
            new_symbol_rate=cand.symbol_rate,
            polarization=row.polarization,
            satellite=cand.satellite,
            system=cand.system,
        ))
    return tuple(suggestions)


def export_suggestions_csv(suggestions) -> str:
    """Export read-only RF update suggestions to a spreadsheet-safe CSV."""
    out = io.StringIO(newline='')
    writer = csv.writer(out)
    writer.writerow((
        'index', 'channel', 'old_frequency_khz', 'new_frequency_khz', 'delta_khz',
        'old_symbol_rate', 'new_symbol_rate', 'polarization', 'satellite', 'system',
    ))
    for s in suggestions:
        writer.writerow((
            s.index, csv_value(s.channel), s.old_frequency_khz, s.new_frequency_khz,
            s.new_frequency_khz - s.old_frequency_khz, s.old_symbol_rate, s.new_symbol_rate,
            s.polarization, csv_value(s.satellite), s.system,
        ))
    return out.getvalue()
