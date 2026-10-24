from pathlib import Path
import json,urllib.request,hashlib
ROOT=Path(__file__).resolve().parents[1]
for item in json.loads((ROOT/'test-fixtures.json').read_text(encoding='utf-8'))['fixtures']:
    url=item['url']
    if not url.startswith('https://raw.githubusercontent.com/PredatH0r/ChanSort/'):raise SystemExit('Unapproved fixture source')
    destination=ROOT/'format-research/upstream/source'/item['path']
    if not destination.resolve().is_relative_to((ROOT/'format-research/upstream/source').resolve()):raise SystemExit('Unsafe fixture path')
    if destination.is_file() and hashlib.sha256(destination.read_bytes()).hexdigest()==item['sha256']:continue
    data=urllib.request.urlopen(url,timeout=60).read(64*1024**2)
    if hashlib.sha256(data).hexdigest()!=item['sha256']:raise SystemExit('Fixture checksum mismatch')
    destination.parent.mkdir(parents=True,exist_ok=True);destination.write_bytes(data)
