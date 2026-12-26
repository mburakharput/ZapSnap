"""Strict, read-only regression against locally held and byte-pinned device samples.

Never publishes samples, prints channels, modifies the input or assumes write support.
Run: python -m zapsnap_real_fixture_regression --root PATH/format-research
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
from collections import Counter

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / 'data' / 'real-device-regression.json'


def check(root, manifest=None, loader=None, *, expected_count=21):
    if manifest is None:
        manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    if loader is None:
        from src.devices.device_import import load_device_file
        loader = load_device_file
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Güvenli örnek klasörü gerekli.')
    samples = manifest.get('samples', [])
    if len(samples) != expected_count or len({item['path'] for item in samples}) != expected_count:
        raise ValueError(f'{expected_count} sabit örnek bekleniyor.')
    results=[]
    for item in samples:
        name=item['path']
        relative=PurePosixPath(name)
        if relative.is_absolute() or '..' in relative.parts or '\\' in name or ':' in name:
            raise ValueError('Güvensiz örnek yolu.')
        target=root.joinpath(*relative.parts)
        if any(p.is_symlink() for p in (root, *target.parents, target)):
            results.append({'path':name,'status':'unsafe'});continue
        if not target.is_file():
            results.append({'path':name,'status':'missing'});continue
        if target.stat().st_size != item['size']:
            results.append({'path':name,'status':'size_mismatch'});continue
        sha=hashlib.sha256()
        with target.open('rb') as f:
            for buf in iter(lambda:f.read(65536),b''):sha.update(buf)
        if sha.hexdigest()!=item['sha256']:
            results.append({'path':name,'status':'sha256_mismatch'});continue
        try:
            rows, _ = loader(target)
            actual='read_only_verified'
            count=len(rows)
            # Optional real-schema oracle: companion list membership only for
            # the two explicitly verified Philips exports.
            favorite_count=sum(bool(row.get('favorite')) for row in rows)
            radio_count=sum(row.get('attrs', {}).get('service_type') == 2 for row in rows)
            list_counts=Counter(row.get('attrs', {}).get('source_list') for row in rows)
            source_lists=set(list_counts)
        except ValueError:
            actual='unsupported_or_companion';count=0;favorite_count=0;radio_count=0;source_lists=set();list_counts={}
        except Exception:
            # Unexpected parser crashes are not classed as expected unsupported formats.
            actual='parser_error';count=0;favorite_count=0;radio_count=0;source_lists=set();list_counts={}
        status='pass' if (actual==item['status'] and count==item['channels']
                          and ('favorite_channels' not in item or favorite_count==item['favorite_channels'])
                          and ('radio_channels' not in item or radio_count==item['radio_channels'])
                          and ('source_list' not in item or source_lists=={item['source_list']})
                          and ('source_list_counts' not in item or list_counts==item['source_list_counts'])) else 'parser_regression'
        results.append({'path':name,'status':status,'channels':count})
    # Verify all passed sources again after the entire run, including companion
    # files that may have been read by a later import.
    for item, result in zip(samples, results):
        if result['status'] != 'pass':
            continue
        target = root.joinpath(*PurePosixPath(item['path']).parts)
        if (target.is_symlink() or not target.is_file() or target.stat().st_size != item['size']):
            result['status'] = 'source_changed'
            continue
        with target.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != item['sha256']:
                result['status'] = 'source_changed'
    return results


def main():
    parser=argparse.ArgumentParser(description='Read-only real-device fixture regression')
    parser.add_argument('--root',required=True,help='Local format-research folder')
    parser.add_argument('--extended', action='store_true', help='Two pinned Hisense ServiceList samples')
    parser.add_argument('--binary', action='store_true', help='Twelve pinned SCM and TLL samples')
    parser.add_argument('--sdx-config', action='store_true', help='Six pinned SDX and Grundig CONFIG samples')
    parser.add_argument('--lg-sat-cmdb', action='store_true', help='Seven pinned LG satellite TLL and CMDB analog samples')
    parser.add_argument('--legacy-device',action='store_true',help='Six pinned CHMAX, Philips and Toshiba examples')
    parser.add_argument('--sony-toshiba',action='store_true',help='Four pinned Sony and Toshiba exports')
    parser.add_argument('--philips-binary',action='store_true',help='Three pinned Philips binary exports')
    parser.add_argument('--philips-legacy',action='store_true',help='Two pinned Philips ChannelMap 1.1 backup subsets')
    parser.add_argument('--philips-map30-bundle',action='store_true',help='Pinned complete Philips ChannelMap 30 backup subset')
    args=parser.parse_args()
    if sum((args.extended,args.binary,args.sdx_config,args.lg_sat_cmdb,args.legacy_device,args.sony_toshiba,args.philips_binary,args.philips_legacy,args.philips_map30_bundle))>1:
        parser.error('Select one fixture set.')
    if args.philips_map30_bundle:
        results=check(args.root,json.loads((ROOT / 'data' / 'philips-map30-bundle-regression.json').read_text(encoding='utf-8')),expected_count=1)
    elif args.philips_legacy:
        results=check(args.root,json.loads((ROOT / 'data' / 'philips-legacy-regression.json').read_text(encoding='utf-8')),expected_count=2)
    elif args.philips_binary:
        results=check(args.root,json.loads((ROOT / 'data' / 'philips-binary-regression.json').read_text(encoding='utf-8')),expected_count=3)
    elif args.sony_toshiba:
        results=check(args.root,json.loads((ROOT / 'data' / 'sony-toshiba-regression.json').read_text(encoding='utf-8')),expected_count=4)
    elif args.legacy_device:
        results=check(args.root,json.loads((ROOT / 'data' / 'legacy-device-regression.json').read_text(encoding='utf-8')),expected_count=6)
    elif args.lg_sat_cmdb:
        results=check(args.root, json.loads((ROOT / 'data' / 'lg-sat-cmdb-regression.json').read_text(encoding='utf-8')), expected_count=7)
    elif args.sdx_config:
        results=check(args.root, json.loads((ROOT / 'data' / 'sdx-config-regression.json').read_text(encoding='utf-8')), expected_count=6)
    elif args.binary:
        results=check(args.root, json.loads((ROOT / 'data' / 'binary-device-regression.json').read_text(encoding='utf-8')), expected_count=12)
    elif args.extended:
        results=check(args.root, json.loads((ROOT / 'data' / 'extended-device-regression.json').read_text(encoding='utf-8')), expected_count=2)
    else:
        results=check(args.root)
    for result in results:
        print(f"{result['status']}: {result['path']}" +
              (f" ({result['channels']} channels)" if result.get('channels') else ''))
    passed=sum(r['status']=='pass' for r in results)
    print(f'PASS {passed}/{len(results)}; sample bytes and channel names are not logged')
    return 0 if passed==len(results) else 1


if __name__=='__main__':
    raise SystemExit(main())
