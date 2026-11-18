"""Pure column layout rules; keep identifying channel name visible at all times."""
COLUMNS = ('no', 'favorite', 'name', 'quality', 'group', 'confidence', 'reason',
           'country', 'scope', 'satellite', 'frequency', 'encryption', 'cas')


def normalize_layout(visible=None, order=None):
    if visible is None:
        visible = list(COLUMNS)
    if order is None:
        order = list(COLUMNS)
    if not isinstance(visible, list) or not isinstance(order, list):
        raise ValueError('Sütun tercihleri liste olmalı.')
    if any(not isinstance(item, str) or item not in COLUMNS for item in visible + order):
        raise ValueError('Bilinmeyen sütun adı.')
    if len(set(visible)) != len(visible) or len(set(order)) != len(order):
        raise ValueError('Tekrarlanan sütun adı.')
    if 'name' not in visible:
        raise ValueError('Kanal adı sütunu gizlenemez.')
    if len(order) != len(COLUMNS) or set(order) != set(COLUMNS):
        raise ValueError('Eksik sütun sırası.')
    return {'column_visible': list(visible), 'column_order': list(order)}


def display_columns(visible, order):
    layout = normalize_layout(visible, order)
    return [key for key in layout['column_order'] if key in layout['column_visible']]


def shift_column(order, key, direction):
    if key not in COLUMNS or direction not in (-1, 1):
        raise ValueError('Geçersiz sütun taşıma isteği.')
    current = normalize_layout(order=list(order))['column_order']
    index = current.index(key)
    target = index + direction
    if 0 <= target < len(current):
        current[index], current[target] = current[target], current[index]
    return current
