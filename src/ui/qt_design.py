"""ZapSnap Qt visual system: native widgets, scalable typography, no web engine.

Only visual state lives here; device data and user files remain in the core.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QSizePolicy, QVBoxLayout, QWidget


PALETTES = {
    'dark': dict(bg='#0C121D', surface='#141D2B', raised='#1B293A', input='#111A28',
                 border='#304054', border_strong='#425873', text='#EAF1FB', muted='#A2B1C5',
                 accent='#F2C94C', accent_hover='#F7D774', accent_text='#1C2027',
                 selection='#304E69', hover='#243447', danger='#FF8C91', danger_bg='#3A1F26',
                 scroll_track='#111B2A', scroll_thumb='#536780', scroll_hover='#8296AD',
                 scroll_press='#F2C94C'),
    'light': dict(bg='#F3F6FA', surface='#FFFFFF', raised='#EAF0F6', input='#FFFFFF',
                  border='#D3DEE9', border_strong='#B1C2D4', text='#172536', muted='#5F7185',
                  accent='#D6A416', accent_hover='#E2B42E', accent_text='#101A25',
                  selection='#DAE9F6', hover='#E5EDF5', danger='#B93247', danger_bg='#F9E6EA',
                  scroll_track='#EDF2F7', scroll_thumb='#A6B5C6', scroll_hover='#748EA9',
                  scroll_press='#D6A416'),
}


def style_for(theme: str) -> str:
    p = PALETTES['light' if theme == 'light' else 'dark']
    return f"""
    QWidget {{ background: {p['bg']}; color: {p['text']}; font-family: 'Segoe UI'; font-size: 10pt; }}
    QMainWindow, QStackedWidget, QDialog, QMessageBox {{ background: {p['bg']}; }}
    QWidget#navigationPanel, QFrame#navigationPanel {{ background: {p['surface']};
        border-right: 1px solid {p['border']}; }}
    QLabel {{ background: transparent; }}
    QLabel#brandName {{ font-size: 19pt; font-weight: 750; }}
    QLabel#brandSub, QLabel#muted, QLabel#sectionHint {{ color: {p['muted']}; }}
    QLabel#pageTitle {{ font-size: 22pt; font-weight: 700; }}
    QLabel#sectionTitle {{ font-size: 13pt; font-weight: 700; }}
    QLabel#statValue {{ font-size: 24pt; font-weight: 750; }}
    QLabel#statCaption {{ color: {p['muted']}; font-size: 9pt; }}
    QLabel#validationMessage {{ color: {p['danger']}; font-weight: 600; }}
    QFrame#statCard, QFrame#surfaceCard {{ background: {p['surface']};
        border: 1px solid {p['border']}; border-radius: 14px; }}
    QFrame#heroPanel {{ background: {p['raised']};
        border: 1px solid {p['border']}; border-radius: 16px; }}
    QFrame[frameShape="4"], QFrame[frameShape="5"] {{ background: {p['border']}; border: none; }}

    /* Navigation rail */
    QListWidget#mainNavigation {{ background: transparent; border: 0; outline: 0; }}
    QListWidget#mainNavigation::item {{ padding: 11px 14px; margin: 2px 8px;
        border-radius: 9px; color: {p['muted']}; }}
    QListWidget#mainNavigation::item:hover {{ background: {p['hover']}; color: {p['text']}; }}
    QListWidget#mainNavigation::item:selected {{ background: {p['selection']};
        color: {p['text']}; border-left: 3px solid {p['accent']}; font-weight: 650; }}

    /* Menu bar & dropdown popup menus */
    QMenuBar {{ background: {p['surface']}; color: {p['text']};
        border-bottom: 1px solid {p['border']}; padding: 4px 8px; spacing: 4px; }}
    QMenuBar::item {{ background: transparent; padding: 6px 11px; border-radius: 7px; }}
    QMenuBar::item:selected {{ background: {p['hover']}; color: {p['text']}; }}
    QMenuBar::item:pressed {{ background: {p['selection']}; }}
    QMenu {{ background: {p['surface']}; color: {p['text']};
        border: 1px solid {p['border_strong']}; border-radius: 10px; padding: 6px; }}
    QMenu::item {{ padding: 8px 26px 8px 14px; border-radius: 7px; margin: 1px 0; }}
    QMenu::item:selected {{ background: {p['selection']}; color: {p['text']}; }}
    QMenu::item:disabled {{ color: {p['muted']}; }}
    QMenu::separator {{ height: 1px; background: {p['border']}; margin: 6px 8px; }}
    QMenu::indicator {{ width: 15px; height: 15px; left: 6px; }}

    /* Inputs, dropdowns & spinboxes */
    QListWidget, QTableView, QTextEdit, QPlainTextEdit,
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ background: {p['input']};
        border: 1px solid {p['border']}; border-radius: 9px; padding: 7px 10px;
        selection-background-color: {p['selection']}; selection-color: {p['text']}; }}
    QListWidget#mainNavigation {{ background: transparent; border: 0; outline: 0; padding: 0; }}
    QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover,
    QTextEdit:hover, QPlainTextEdit:hover {{ border-color: {p['border_strong']}; }}
    QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{
        background: {p['surface']}; color: {p['muted']}; border-color: {p['border']}; }}
    QComboBox {{ padding-right: 30px; min-height: 20px; }}
    QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: top right;
        width: 26px; border: 0; border-left: 1px solid transparent;
        border-top-right-radius: 9px; border-bottom-right-radius: 9px; }}
    QComboBox::drop-down:hover {{ background: {p['hover']}; }}
    QComboBox::down-arrow {{ width: 0px; height: 0px;
        border-left: 4px solid transparent; border-right: 4px solid transparent;
        border-top: 5px solid {p['muted']}; }}
    QComboBox::down-arrow:on {{ border-top: 0; border-bottom: 5px solid {p['accent']}; }}
    QComboBox QAbstractItemView {{ background: {p['surface']}; color: {p['text']};
        border: 1px solid {p['border_strong']}; border-radius: 9px; padding: 4px;
        outline: 0; selection-background-color: {p['selection']};
        selection-color: {p['text']}; }}
    QComboBox QAbstractItemView::item {{ padding: 7px 10px; border-radius: 6px; min-height: 22px; }}
    QComboBox QAbstractItemView::item:hover {{ background: {p['hover']}; }}
    QComboBox QAbstractItemView::item:selected {{ background: {p['selection']}; color: {p['text']}; }}
    QSpinBox, QDoubleSpinBox {{ padding-right: 22px; }}
    QSpinBox::up-button, QDoubleSpinBox::up-button,
    QSpinBox::down-button, QDoubleSpinBox::down-button {{
        background: transparent; border: 0; width: 18px; }}
    QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
    QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
        background: {p['hover']}; border-radius: 4px; }}

    /* Tables & headers */
    QTableView {{ gridline-color: {p['border']}; alternate-background-color: {p['surface']};
        background-color: {p['input']}; color: {p['text']};
        padding: 0; border-radius: 10px; outline: 0; }}
    QTableView::item {{ padding: 6px 9px; border: 0; }}
    QTableView::item:alternate {{ background: {p['surface']}; color: {p['text']}; }}
    QTableView::item:hover {{ background: {p['hover']}; }}
    QTableView::item:selected {{ background: {p['selection']}; color: {p['text']}; }}
    QHeaderView {{ background: {p['surface']}; }}
    QHeaderView::section {{ background: {p['raised']}; color: {p['muted']};
        font-weight: 650; border: 0; border-bottom: 1px solid {p['border']};
        padding: 10px 9px; }}
    QHeaderView::section:hover {{ background: {p['hover']}; color: {p['text']}; }}

    /* Tabs */
    QTabWidget::pane {{ background: {p['surface']}; border: 1px solid {p['border']};
        border-radius: 12px; top: -1px; padding: 10px; }}
    QTabBar::tab {{ background: transparent; color: {p['muted']};
        padding: 9px 16px; margin-right: 4px; border-top-left-radius: 9px;
        border-top-right-radius: 9px; border: 1px solid transparent;
        border-bottom: 2px solid transparent; font-weight: 600; }}
    QTabBar::tab:hover {{ background: {p['hover']}; color: {p['text']}; }}
    QTabBar::tab:selected {{ background: {p['surface']}; color: {p['text']};
        border-color: {p['border']}; border-bottom: 2px solid {p['accent']}; }}

    /* Buttons & tool buttons */
    QPushButton, QToolButton {{ background: {p['raised']}; border: 1px solid {p['border']};
        border-radius: 9px; padding: 9px 14px; font-weight: 600; min-height: 18px; }}
    QPushButton:hover, QToolButton:hover {{ background: {p['hover']}; border-color: {p['border_strong']}; }}
    QPushButton:pressed, QToolButton:pressed {{ background: {p['selection']}; }}
    QPushButton:disabled, QToolButton:disabled {{
        background: {p['surface']}; border-color: {p['border']}; color: {p['muted']}; }}
    QPushButton[role="primary"] {{ background: {p['accent']};
        color: {p['accent_text']}; border-color: {p['accent']}; font-weight: 700; }}
    QPushButton[role="primary"]:hover {{ background: {p['accent_hover']}; border-color: {p['accent_hover']}; }}
    QPushButton[role="primary"]:pressed {{ background: {p['accent']}; border-color: {p['text']}; }}
    QPushButton[role="primary"]:disabled {{ background: {p['raised']}; color: {p['muted']}; border-color: {p['border']}; }}
    QPushButton[role="danger"] {{ color: {p['danger']}; }}
    QPushButton[role="danger"]:hover {{ background: {p['danger_bg']}; border-color: {p['danger']}; }}
    QToolButton::menu-indicator {{ subcontrol-position: right center; right: 6px; }}

    /* Checkboxes & radio buttons */
    QCheckBox, QRadioButton {{ spacing: 8px; background: transparent; padding: 3px 0; }}
    QCheckBox:disabled, QRadioButton:disabled {{ color: {p['muted']}; }}
    QCheckBox::indicator {{ width: 17px; height: 17px; border-radius: 5px;
        border: 1px solid {p['border_strong']}; background: {p['input']}; }}
    QCheckBox::indicator:hover {{ border-color: {p['accent']}; }}
    QCheckBox::indicator:checked {{ background: {p['accent']}; border-color: {p['accent']}; }}
    QRadioButton::indicator {{ width: 17px; height: 17px; border-radius: 9px;
        border: 1px solid {p['border_strong']}; background: {p['input']}; }}
    QRadioButton::indicator:hover {{ border-color: {p['accent']}; }}
    QRadioButton::indicator:checked {{ background: {p['accent']}; border: 4px solid {p['surface']}; }}

    /* Progress bar */
    QProgressBar {{ background: {p['input']}; border: 1px solid {p['border']};
        border-radius: 7px; text-align: center; min-height: 12px; color: {p['text']}; }}
    QProgressBar::chunk {{ background: {p['accent']}; border-radius: 6px; }}

    /* Focus rings */
    QPushButton:focus, QToolButton:focus, QLineEdit:focus, QComboBox:focus,
    QSpinBox:focus, QDoubleSpinBox:focus, QTableView:focus,
    QCheckBox:focus, QRadioButton:focus {{ border-color: {p['accent']}; }}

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
        border-top: 1px solid {p['border']}; padding: 2px 8px; }}
    QSplitter::handle {{ background: {p['border']}; width: 1px; }}
    QToolTip {{ background: {p['raised']}; color: {p['text']};
        border: 1px solid {p['border_strong']}; border-radius: 7px; padding: 6px 9px; }}
    """


def apply_theme(theme: str) -> None:
    app = QApplication.instance()
    if app is None:
        return
    p = PALETTES['light' if theme == 'light' else 'dark']
    app.setStyle('Fusion')
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(p['bg']))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(p['text']))
    palette.setColor(QPalette.ColorRole.Base, QColor(p['input']))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(p['surface']))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(p['raised']))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(p['text']))
    palette.setColor(QPalette.ColorRole.Text, QColor(p['text']))
    palette.setColor(QPalette.ColorRole.Button, QColor(p['raised']))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(p['text']))
    palette.setColor(QPalette.ColorRole.BrightText, QColor(p['accent_text']))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(p['selection']))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(p['text']))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(p['muted']))
    palette.setColor(QPalette.ColorRole.Mid, QColor(p['border']))
    palette.setColor(QPalette.ColorRole.Dark, QColor(p['border_strong']))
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
