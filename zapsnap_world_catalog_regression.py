"""Verify a locally held, pinned OpenPLi XML file without modifying it."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from src.satellites.transponders import parse_transponders, read_file, satellite_options

MANIFEST = Path(__file__).resolve().parent/'data'/'world-transponder-regression.json'


def check(path):
    expected=json.loads(MANIFEST.read_text(encoding='utf-8'))
    path=Path(path)
    data=read_file(path)
    if hashlib.sha256(data).hexdigest()!=expected['sha256']:
        raise ValueError('Sabit kaynak SHA-256 uyuşmuyor.')
    parsed=parse_transponders(data)
    actual={
        'declared_date': parsed.declared_date,
        'satellite_band_count': len(satellite_options(parsed.rows)),
        'transponder_count': len(parsed.rows),
        'systems': dict(Counter(r.system for r in parsed.rows)),
        'polarizations': dict(Counter(r.polarization for r in parsed.rows))
    }
    if any(expected[k]!=v for k,v in actual.items()):
        raise ValueError('Dünya transponder regresyonu uyuşmuyor.')
    if read_file(path)!=data:
        raise ValueError('Kaynak dosya değişti.')
    return actual


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('xml',help='Pinned local satellites.xml')
    args=parser.parse_args()
    try:
        result=check(args.xml)
    except (OSError,ValueError) as exc:
        print('FAIL:',exc)
        return 1
    print('PASS:',result['satellite_band_count'],'uydu/bant;',result['transponder_count'],'transponder')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
