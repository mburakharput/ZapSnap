"""Centralized, testable Tk color palettes and focus grouping."""

PALETTES = {
    'light': {
        'bg': '#f3f6f7', 'surface': '#ffffff', 'ink': '#283b46',
        'muted': '#647b88', 'accent': '#477d79', 'selected': '#dbece8',
        'stripe': '#f6f9fa', 'inputbg': '#f8fafb', 'border': '#d7e2e6',
    },
    'dark': {
        'bg': '#151c24', 'surface': '#202c37', 'ink': '#eef3f7',
        'muted': '#b4c3ce', 'accent': '#61b7ab', 'selected': '#335c60',
        'stripe': '#26343f', 'inputbg': '#253440', 'border': '#435664',
    },
}


def palette_for(preference, system_dark=False):
    if preference not in ('light', 'dark', 'system'):
        raise ValueError('Geçersiz tema')
    mode = ('dark' if system_dark else 'light') if preference == 'system' else preference
    return PALETTES[mode].copy()


def panel_index(widget, panels):
    """Locate the nearest workspace panel ancestor, not just the focused root widget."""
    current = widget
    while current is not None:
        for index, panel in enumerate(panels):
            if current is panel:
                return index
        current = getattr(current, 'master', None)
    return -1
