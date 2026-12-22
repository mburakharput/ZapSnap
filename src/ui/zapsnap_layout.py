"""Small-screen and high-DPI sizing decisions, independent of tkinter."""


def initial_geometry(screen_width, screen_height, preferred=(1330, 790)):
    if any(type(n) is not int or n < 1 for n in (screen_width, screen_height)):
        raise ValueError('Geçersiz ekran boyutu.')
    width = min(preferred[0], max(320, screen_width - 70))
    height = min(preferred[1], max(240, screen_height - 100))
    left = max(0, (screen_width - width) // 2)
    top = max(0, (screen_height - height) // 2)
    return width, height, left, top


def table_row_height(scaling):
    if not isinstance(scaling, (float, int)) or not (0.6 <= scaling <= 4):
        return 33
    # Tk default scaling is ~1.33 on normal DPI Windows displays.
    return max(30, min(54, round(33 * scaling / 1.33)))
