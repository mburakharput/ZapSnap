"""Read-only analysis presentation for the Qt workspace.

No Qt imports or file I/O; preserves the existing channel-analysis logic.
"""
from collections import Counter

from src.channels.zapsnap_analysis import duplicate_candidates


def analyze_channels(channels, *, sample_limit=80):
    if not isinstance(sample_limit, int) or sample_limit < 1:
        raise ValueError('Geçersiz örnek sayısı')
    channels = list(channels)
    groups = Counter(str(getattr(c, 'group', '') or '').strip() for c in channels)
    duplicates = duplicate_candidates(channels, limit=sample_limit)
    return {
        'total': len(channels),
        'unnamed': sum(not str(getattr(c, 'name', '') or '').strip() for c in channels),
        'without_group': groups.get('', 0),
        'favorites': sum(bool(getattr(c, 'favorite', False)) for c in channels),
        'groups': sorted(((name, count) for name, count in groups.items() if name),
                         key=lambda x: (-x[1], x[0].casefold())),
        'duplicate_count': len(duplicates),
        'duplicates': [
            {'first': a + 1, 'second': b + 1,
             'first_name': str(getattr(channels[a], 'name', '') or ''),
             'second_name': str(getattr(channels[b], 'name', '') or ''),
             'evidence': tuple(item['evidence'])}
            for item in duplicates for a, b in (item['indexes'],)
        ],
        'sample_limit': sample_limit,
    }


def render_analysis(analysis):
    out = [f'Toplam kanal: {analysis["total"]}',
           f'Favori kanal: {analysis["favorites"]}',
           f'Kanal adı boş: {analysis["unnamed"]}',
           f'Kategori atanmamış: {analysis["without_group"]}', '',
           'KATEGORİLER']
    out.extend(f'{name}: {count}' for name, count in analysis['groups'])
    if not analysis['groups']:
        out.append('Henüz kategori bulunmuyor.')
    out.extend(['', 'OLASI MÜKERRERLER (yalnızca inceleme)'])
    if not analysis['duplicates']:
        out.append('Olası mükerrer bulunamadı.')
    for item in analysis['duplicates']:
        out.append(f'{item["first"]}. {item["first_name"]} ↔ '
                   f'{item["second"]}. {item["second_name"]} '
                   f'[{", ".join(item["evidence"])}]')
    if analysis['duplicate_count'] >= analysis['sample_limit']:
        out.append(f'İlk {analysis["sample_limit"]} olası çift gösteriliyor.')
    out.append('\nBu rapor herhangi bir kanalı silmez veya birleştirmez.')
    return '\n'.join(out)
