"""ZapSnap Qt visual system: native widgets, scalable typography, no web engine.

Only visual state lives here; device data and user files remain in the core.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QSizePolicy, QVBoxLayout, QWidget


PALETTES = {
    'dark': dict(bg='#0C121D', surface='#141D2B', raised='#1B293A', input='#111A28',
                 border='#304054', text='#EAF1FB', muted='#A2B1C5', accent='#F2C94C',
                 accent_text='#1C2027', selection='#304E69', hover='#243447', danger='#FF8C91',
                 scroll_track='#111B2A', scroll_thumb='#536780', scroll_hover='#8296AD',
                 scroll_press='#F2C94C'),
    'light': dict(bg='#F3F6FA', surface='#FFFFFF', raised='#EAF0F6', input='#FFFFFF',
                  border='#D3DEE9', text='#172536', muted='#5F7185', accent='#D6A416',
                  accent_text='#101A25', selection='#DAE9F6', hover='#E5EDF5', danger='#B93247',
                  scroll_track='#EDF2F7', scroll_thumb='#A6B5C6', scroll_hover='#748EA9',
                  scroll_press='#D6A416'),
}


def style_for(theme: str) -> str:
    p = PALETTES['light' if theme == 'light' else 'dark']
    return f"""
    QWidget {{ background: {p['bg']}; color: {p['text']}; font-family: 'Segoe UI'; font-size: 10pt; }}
    QMainWindow, QStackedWidget {{ background: {p['bg']}; }}
    QWidget#navigationPanel, QFrame#navigationPanel {{ background: {p['surface']};
        border-right: 1px solid {p['border']}; }}
    QLabel#brandName {{ font-size: 19pt; font-weight: 750; }}
    QLabel#brandSub, QLabel#muted, QLabel#sectionHint {{ color: {p['muted']}; }}
    QLabel#pageTitle {{ font-size: 22pt; font-weight: 700; }}
    QLabel#sectionTitle {{ font-size: 13pt; font-weight: 700; }}
    QLabel#statValue {{ font-size: 24pt; font-weight: 750; }}
    QLabel#statCaption {{ color: {p['muted']}; font-size: 9pt; }}
    QFrame#statCard, QFrame#surfaceCard {{ background: {p['surface']};
        border: 1px solid {p['border']}; border-radius: 14px; }}
    QFrame#heroPanel {{ background: {p['raised']};
        border: 1px solid {p['border']}; border-radius: 16px; }}
    QListWidget#mainNavigation {{ background: transparent; border: 0; outline: 0; }}
    QListWidget#mainNavigation::item {{ padding: 12px 15px; margin: 3px 8px;
        border-radius: 9px; color: {p['muted']}; }}
    QListWidget#mainNavigation::item:hover {{ background: {p['hover']}; color: {p['text']}; }}
    QListWidget#mainNavigation::item:selected {{ background: {p['selection']};
        color: {p['text']}; border-left: 3px solid {p['accent']}; font-weight: 650; }}
    QListWidget:not(#mainNavigation), QTableView, QTextEdit, QPlainTextEdit,
    QLineEdit, QComboBox, QSpinBox {{ background: {p['input']};
        border: 1px solid {p['border']}; border-radius: 9px; padding: 7px;
        selection-background-color: {p['selection']}; selection-color: {p['text']}; }}
    QTableView {{ gridline-color: {p['border']}; alternate-background-color: {p['surface']};
        padding: 0; border-radius: 10px; }}
    QTableView::item {{ padding: 5px 8px; border: 0; }}
    QTableView::item:selected {{ background: {p['selection']}; color: {p['text']}; }}
    QHeaderView {{ background: {p['surface']}; }}
    QHeaderView::section {{ background: {p['raised']}; color: {p['muted']};
        font-weight: 650; border: 0; border-bottom: 1px solid {p['border']};
        padding: 11px 8px; }}
    QPushButton {{ background: {p['raised']}; border: 1px solid {p['border']};
        border-radius: 9px; padding: 10px 13px; font-weight: 600; min-height: 17px; }}
    QPushButton:hover {{ background: {p['hover']}; border-color: {p['muted']}; }}
    QPushButton:pressed {{ background: {p['selection']}; }}
    QPushButton:disabled {{ color: {p['muted']}; opacity: 0.55; }}
    QPushButton[role="primary"] {{ background: {p['accent']};
        color: {p['accent_text']}; border-color: {p['accent']}; font-weight: 700; }}
    QPushButton[role="primary"]:hover {{ background: {p['accent']}; border-color: {p['text']}; }}
    QPushButton[role="danger"] {{ color: {p['danger']}; }}
    QLabel#validationMessage {{ color: {p['danger']}; font-weight: 600; }}
    QPushButton:focus, QLineEdit:focus, QComboBox:focus, QTableView:focus {{ border: 1px solid {p['accent']}; }}
    /* One consistent rail for menus, tables, forms and long pages. */
    QScrollBar:vertical {{ background: {p['scroll_track']}; border: none;
        width: 10px; margin: 0px; border-radius: 5px; }}
    QScrollBar::handle:vertical {{ background: {p['scroll_thumb']};
        border: 2px solid {p['scroll_track']}; border-radius: 5px; min-height: 36px; }}
    QScrollBar::handle:vertical:hover {{ background: {p['scroll_hover']}; }}
    QScrollBar::handle:vertical:pressed {{ background: {p['scroll_press']}; }}
    QScrollBar:horizontal {{ background: {p['scroll_track']}; border: none;
        height: 10px; margin: 0px; border-radius: 5px; }}
    QScrollBar::handle:horizontal {{ background: {p['scroll_thumb']};
        border: 2px solid {p['scroll_track']}; border-radius: 5px; min-width: 36px; }}
    QScrollBar::handle:horizontal:hover {{ background: {p['scroll_hover']}; }}
    QScrollBar::handle:horizontal:pressed {{ background: {p['scroll_press']}; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        background: transparent; border: none; width: 0px; height: 0px; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical,
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: none; }}
    /* Narrower rail for navigation; keep the thumb accessible on hover. */
    QListWidget#mainNavigation QScrollBar:vertical {{ width: 8px; background: transparent; }}
    QListWidget#mainNavigation QScrollBar::handle:vertical {{
        background: {p['scroll_thumb']}; border: 1px solid {p['surface']};
        border-radius: 4px; min-height: 40px; }}
    QListWidget#mainNavigation QScrollBar::handle:vertical:hover {{ background: {p['scroll_hover']}; }}
    QListWidget#mainNavigation QScrollBar::handle:vertical:pressed {{ background: {p['scroll_press']}; }}
    QScrollArea#pageScrollArea {{ background: {p['bg']}; border: none; }}
    QScrollArea#pageScrollArea > QWidget > QWidget {{ background: {p['bg']}; }}
    QAbstractScrollArea::corner {{ background: {p['scroll_track']}; }}
    QGroupBox {{ background: {p['surface']}; border: 1px solid {p['border']};
        border-radius: 12px; margin-top: 15px; padding: 14px; font-weight: 650; }}
    QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 6px; }}
    QStatusBar {{ background: {p['surface']}; color: {p['muted']};
        border-top: 1px solid {p['border']}; }}
    QSplitter::handle {{ background: {p['border']}; width: 1px; }}
    QToolTip {{ background: {p['raised']}; color: {p['text']}; border: 1px solid {p['border']}; padding: 6px; }}
    """


def apply_theme(theme: str) -> None:
    app = QApplication.instance()
    if app is None:
        return
    p = PALETTES['light' if theme == 'light' else 'dark']
    app.setStyle('Fusion')
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(p['bg']))
    palette.setColor(QPalette.ColorRole.Base, QColor(p['input']))
    palette.setColor(QPalette.ColorRole.Text, QColor(p['text']))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(p['text']))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(p['text']))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(p['selection']))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(p['text']))
    app.setPalette(palette)
    app.setStyleSheet(style_for(theme))


def stat_card(title: str, value: str = '0', hint: str = '') -> tuple[QFrame, QLabel]:
    card = QFrame()
    card.setObjectName('statCard')
    card.setMinimumHeight(126)
    card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    layout = QVBoxLayout(card)
    layout.setContentsMargins(20, 16, 20, 16)
    layout.setSpacing(5)
    label = QLabel(title)
    label.setObjectName('statCaption')
    val = QLabel(value)
    val.setObjectName('statValue')
    note = QLabel(hint)
    note.setObjectName('statCaption')
    layout.addWidget(label)
    layout.addWidget(val)
    layout.addWidget(note)
    return card, val
