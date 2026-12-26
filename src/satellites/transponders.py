"""Independent Enigma2 worldwide transponder catalog; never invents services."""
from dataclasses import dataclass
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener
import hashlib
import os
import tempfile
import xml.etree.ElementTree as ET

from src.satellites.catalog import cache_path, CatalogError

SOURCE = 'https://raw.githubusercontent.com/OpenPLi/tuxbox-xml/master/xml/satellites.xml'
MAX_BYTES = 16 * 1024 * 1024
MAX_ROWS = 100_000


@dataclass(frozen=True)
class Transponder:
    satellite: str
    position: int
    frequency_khz: int
    symbol_rate: int
    polarization: str
    system: str
    fec_code: str
    modulation_code: str
    attributes: tuple


@dataclass(frozen=True)
class TransponderCatalog:
    rows: tuple
    checksum: str


def parse_transponders(raw: bytes) -> TransponderCatalog:
    if len(raw) > MAX_BYTES:
        raise CatalogError('XML katalog çok büyük.')
    try:
        xml = raw.decode('utf-8-sig')
        if '<!DOCTYPE' in xml or '<!ENTITY' in xml:
            raise CatalogError('DTD ve XML entity tanımları kabul edilmez.')
        root = ET.fromstring(xml)
        if root.tag != 'satellites':
            raise CatalogError('Enigma2 satellites.xml bekleniyor.')
        rows = []
        for sat in root:
            name = sat.attrib['name'].strip()
            position = int(sat.attrib['position'])
            # OpenPLi uses tenths of a degree with adjacent band slots
            # (e.g. 1801); preserve these source values without rounding.
            if sat.tag != 'sat' or not name or len(name) > 250 or not -1801 <= position <= 1801:
                raise CatalogError('Geçersiz uydu kaydı.')
            for tp in sat:
                if tp.tag != 'transponder' or len(tp):
                    raise CatalogError('Geçersiz transponder elemanı.')
                freq = int(tp.attrib['frequency'])
                rate = int(tp.attrib['symbol_rate'])
                pol = int(tp.attrib['polarization'])
                system = int(tp.attrib.get('system', '0'))
                if not 100_000 <= freq <= 100_000_000 or not 1 <= rate <= 200_000_000 or pol not in range(4) or system not in range(3):
                    raise CatalogError('Geçersiz transponder parametresi.')
                rows.append(Transponder(name, position, freq, rate, ('H','V','L','R')[pol],
                                        ('DVB-S','DVB-S2','DVB-S2X')[system],
                                        tp.attrib.get('fec_inner', ''), tp.attrib.get('modulation', ''),
                                        tuple(sorted(tp.attrib.items()))))
                if len(rows) > MAX_ROWS:
                    raise CatalogError('Transponder kayıt sınırı aşıldı.')
        if not rows:
            raise CatalogError('XML kataloğunda transponder bulunamadı.')
        return TransponderCatalog(tuple(rows), hashlib.sha256(raw).hexdigest())
    except (ET.ParseError, UnicodeError, KeyError, ValueError) as exc:
        if isinstance(exc, CatalogError):
            raise
        raise CatalogError('Transponder XML şeması okunamadı.') from exc


def transponder_path():
    return cache_path().with_name('transponders.xml')


def read_file(path):
    with Path(path).open('rb') as file:
        return file.read(MAX_BYTES + 1)


def install_transponders(raw, dest=None):
    result = parse_transponders(raw)
    dest = Path(dest) if dest is not None else transponder_path()
    dest.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as file:
            temp = Path(file.name)
            file.write(raw)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp, dest)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return result


def load_transponders():
    return parse_transponders(read_file(transponder_path()))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def download_transponders():
    # Explicit button only. Fixed HTTPS destination; no arbitrary URLs or redirects.
    with build_opener(NoRedirect()).open(Request(SOURCE, headers={'User-Agent': 'ZapSnap'}), timeout=20) as response:
        return install_transponders(response.read(MAX_BYTES + 1))
