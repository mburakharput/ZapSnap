"""First, opt-in PySide6 workspace for ZapSnap (Qt Widgets).

The existing Tk application remains the default until feature parity is verified.
Device loaders and exporters are intentionally reused, not rewritten.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, QSortFilterProxyModel, Signal, QSettings, QObject, QRunnable, QThreadPool, Slot, QTimer, QSize, QEvent
from PySide6.QtGui import QAction, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QAbstractItemView, QComboBox, QFileDialog, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QListWidget, QMainWindow, QMessageBox,
    QPushButton, QSplitter, QStackedWidget, QTableView, QVBoxLayout, QWidget,
    QInputDialog, QTextEdit, QCheckBox, QFormLayout, QGroupBox, QSpinBox, QProgressBar,
    QFrame, QGridLayout, QSizePolicy, QStyle, QListWidgetItem, QScrollArea,
    QDockWidget, QTreeWidget, QTreeWidgetItem, QMenu, QDialog, QDialogButtonBox,
)

from src.ui.qt_design import apply_theme, stat_card
from src.ui.qt_icons import icon as vector_icon
from src.ui.qt_channel_state import ChannelState
from src.channels.zapsnap_channel_tools import parse_search, matches_query, bulk_preview, sort_preview
from src.ui.zapsnap_workspace import visible_in_view
from src.favorites.zapsnap_favorites import available_groups, edit_membership, rename_group, groups_for
from src.devices.zapsnap_device_matrix import CAPABILITIES
from src.devices.capability_report import filtered_capability_rows, device_report_csv
from src.devices.zapsnap_device_report import inspect_channel_source, format_report
from src.recovery.zapsnap_recovery import load_session as load_legacy_session
from src.recovery.qt_session import QtRecoveryStore
from src.ui.qt_compare import compare_channels
from src.channels.channel_view_export import channels_csv_report, channels_tsv, ensure_distinct_export_target
from src.ui.qt_insights import analyze_channels, render_analysis
from src.ui.qt_details import describe_channel
from src.ui.qt_recent_files import normalize_recent, recent_label
from src.ui.qt_drop import select_drop_file
from src.updates.update_config import CONFIG
from src.updates import release_updater
from src.ui.qt_classification import build_classification_report, classification_csv, classification_proposal
from src.satellites.catalog import (CatalogError, cache_path, load_cached,
    install_snapshot, fetch_snapshot, compare_catalog, catalog_statistics)

# Import shared format logic without loading the Tkinter application.
from src.channels.zapsnap_legacy_core import Channel, load_file, save_file




class ChannelModel(QAbstractTableModel):
    changed = Signal()
    columns = [('name', 'Kanal'), ('group', 'Grup'), ('url', 'Yayın adresi'),
               ('tvg_id', 'TVG kimliği'), ('favorite', 'Favori')]

    def __init__(self, state, parent=None):
        super().__init__(parent)
        self.state = state

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.state.channels)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.columns)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole:
            if orientation == Qt.Orientation.Horizontal:
                return self.columns[section][1]
            return section + 1
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        field = self.columns[index.column()][0]
        value = getattr(self.state.channels[index.row()], field)
        if field == 'favorite':
            if role == Qt.ItemDataRole.CheckStateRole:
                return Qt.CheckState.Checked if value else Qt.CheckState.Unchecked
            return None
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            return value
        return None

    def flags(self, index):
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        base = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        if self.columns[index.column()][0] == 'favorite':
            return base | Qt.ItemFlag.ItemIsUserCheckable
        return base | Qt.ItemFlag.ItemIsEditable

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole):
        if not index.isValid():
            return False
        field = self.columns[index.column()][0]
        if field == 'favorite' and role == Qt.ItemDataRole.CheckStateRole:
            value = value == Qt.CheckState.Checked or value == Qt.CheckState.Checked.value
        elif role != Qt.ItemDataRole.EditRole:
            return False
        try:
            updated = self.state.edit(index.row(), field, value)
        except (TypeError, ValueError):
            return False
        if updated:
            self.dataChanged.emit(index, index)
            self.changed.emit()
        return updated

    def refresh(self):
        self.beginResetModel()
        self.endResetModel()
        self.changed.emit()


class SatelliteCatalogModel(ChannelModel):
    """Read-only satellite metadata view; never modifies an imported file."""
    columns = [('name', 'Kanal'), ('satellite', 'Uydu'),
               ('frequency_mhz', 'Frekans MHz'), ('polarization', 'Polarizasyon'),
               ('symbol_rate', 'Sembol oranı'), ('fec', 'FEC'),
               ('broadcast_format', 'Yayın'), ('encryption', 'Şifreleme')]

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or role not in (Qt.ItemDataRole.DisplayRole,
                                                Qt.ItemDataRole.EditRole):
            return None
        channel = self.state.channels[index.row()]
        field = self.columns[index.column()][0]
        return channel.name if field == 'name' else channel.attrs.get(field, '')

    def flags(self, index):
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable


def _refresh_filter(proxy):
    """Trigger row re-filtering without deprecated invalidateFilter() on Qt 6.9+."""
    if hasattr(proxy, 'beginFilterChange') and hasattr(proxy, 'endFilterChange'):
        proxy.beginFilterChange()
        proxy.endFilterChange(QSortFilterProxyModel.Direction.Rows)
    else:
        proxy.invalidateFilter()


class ChannelFilter(QSortFilterProxyModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.term = ''
        self.conditions = ()
        self.view = ('all', '')
        self.error = ''
        self.setDynamicSortFilter(True)

    def set_term(self, term):
        try:
            conditions = parse_search(term)
        except ValueError as exc:
            self.error = str(exc)
            return False  # Retain the previous, valid filter.
        self.term = term
        self.conditions = conditions
        self.error = ''
        _refresh_filter(self)
        return True

    def set_view(self, kind, value=''):
        self.view = (kind, value)
        _refresh_filter(self)

    def filterAcceptsRow(self, source_row, parent):
        model = self.sourceModel()
        c = model.state.channels[source_row]
        if not visible_in_view(c, self.view):
            return False
        fields = {k: getattr(c, k, '') for k in
                  ('name', 'group', 'url', 'tvg_id', 'logo', 'favorite')}
        fields.update(c.attrs or {})
        fields['frequency'] = fields.get('frequency_mhz', '')
        return matches_query(self.conditions, fields)

    def lessThan(self, left, right):
        a = self.sourceModel().data(left, Qt.ItemDataRole.DisplayRole) or ''
        b = self.sourceModel().data(right, Qt.ItemDataRole.DisplayRole) or ''
        return str(a).casefold() < str(b).casefold()


class CatalogFilter(ChannelFilter):
    """Search, satellite selection and numeric sorting of frequency records."""

    NUMERIC_FIELDS = frozenset(('frequency_mhz', 'symbol_rate'))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.satellite = ''

    def set_satellite(self, satellite):
        self.satellite = satellite or ''
        _refresh_filter(self)

    def filterAcceptsRow(self, source_row, parent):
        channel = self.sourceModel().state.channels[source_row]
        attrs = channel.attrs or {}
        if self.satellite and str(attrs.get('satellite', '')).casefold() != self.satellite.casefold():
            return False
        return super().filterAcceptsRow(source_row, parent)

    def lessThan(self, left, right):
        field = self.sourceModel().columns[left.column()][0]
        if field in self.NUMERIC_FIELDS:
            def number(index):
                raw = self.sourceModel().data(index, Qt.ItemDataRole.DisplayRole)
                try:
                    return float(str(raw).replace(',', '.'))
                except (ValueError, TypeError):
                    return float('-inf')
            return number(left) < number(right)
        return super().lessThan(left, right)


class DeviceCapabilityModel(QAbstractTableModel):
    headers = ('Üretici', 'Doğrulanmış şema', 'Okuma', 'Cihaza yazma', 'Sınırlar')

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(CAPABILITIES)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.headers)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole:
            return self.headers[section] if orientation == Qt.Orientation.Horizontal else section + 1
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or role != Qt.ItemDataRole.DisplayRole:
            return None
        entry = CAPABILITIES[index.row()]
        return (entry.family, entry.schema, 'Evet' if entry.read_supported else 'Hayır',
                'Evet' if entry.write_supported else 'Hayır', entry.note)[index.column()]

class DeviceCapabilityFilter(QSortFilterProxyModel):
    """Filter the verified *schema* matrix, never imply brand-wide support."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.term = ''
        self.readable_only = False
        self.setDynamicSortFilter(True)
        self.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)

    def set_term(self, term):
        self.term = str(term or '').strip().casefold()
        _refresh_filter(self)

    def set_readable_only(self, enabled):
        self.readable_only = bool(enabled)
        _refresh_filter(self)

    def filterAcceptsRow(self, source_row, parent):
        entry = CAPABILITIES[source_row]
        if self.readable_only and not entry.read_supported:
            return False
        haystack = ' '.join((entry.family, entry.schema, entry.note,
                              'okunabilir' if entry.read_supported else 'doğrulanmadı')).casefold()
        return all(word in haystack for word in self.term.split())


class UpdateSignals(QObject):
    finished = Signal(str, object)
    failed = Signal(str, str)


class UpdateWorker(QRunnable):
    """Network and signature verification never run on the GUI thread."""
    def __init__(self, kind, item=None):
        super().__init__()
        self.kind = kind
        self.item = item
        self.signals = UpdateSignals()

    def run(self):
        try:
            if self.kind == 'check':
                result = release_updater.check(CONFIG)
            elif self.kind == 'prepare':
                result = release_updater.download_for_install(CONFIG, self.item)
            else:
                raise ValueError('Bilinmeyen güncelleme işlemi')
            self.signals.finished.emit(self.kind, result)
        except Exception as exc:
            self.signals.failed.emit(self.kind, str(exc))


class CatalogSignals(QObject):
    finished = Signal(object)
    failed = Signal(str)


class CatalogWorker(QRunnable):
    """Download and validate the full snapshot outside the GUI thread."""
    def __init__(self, url):
        super().__init__()
        self.url = url
        self.signals = CatalogSignals()

    def run(self):
        try:
            self.signals.finished.emit(fetch_snapshot(self.url))
        except Exception as exc:
            self.signals.failed.emit(str(exc))


class DeviceInspectionWorker(QRunnable):
    """Inspect a selected file off the GUI thread, without opening it for editing."""
    def __init__(self, path, include_preview):
        super().__init__()
        self.path = path
        self.include_preview = include_preview
        self.signals = CatalogSignals()

    def run(self):
        try:
            report = inspect_channel_source(self.path, include_preview=self.include_preview)
            self.signals.finished.emit(report)
        except Exception as exc:
            # Do not display untrusted values or private paths from parser exceptions.
            self.signals.failed.emit(type(exc).__name__ + ': Dosya incelemesi tamamlanamadı.')


class ZapSnapWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"ZapSnap {CONFIG['version']} · Modern Kanal Yönetimi")
        self.resize(1380, 830)
        self.setMinimumSize(1024, 640)
        self.setAcceptDrops(True)
        ico = Path(__file__).resolve().parents[2] / 'assets' / 'zapsnap.ico'
        if ico.exists():
            self.setWindowIcon(QIcon(str(ico)))
        self.settings = QSettings("ZapSnap", "ZapSnap-Qt")
        self.state = ChannelState()
        self.recovery = QtRecoveryStore()
        self.recovery_suspended = False
        self.source_path = None
        self.update_pool = QThreadPool(self)
        self.update_busy = False
        self.update_item = None
        self.catalog_busy = False
        self.catalog_worker = None
        self.device_worker = None
        self.prepared_update = None
        self.model = ChannelModel(self.state, self)
        self.model.changed.connect(self.update_status)
        self.model.changed.connect(self.refresh_views)
        self.model.changed.connect(self.save_recovery_if_needed)
        self.model.changed.connect(self.refresh_history)
        self.model.changed.connect(self.refresh_dashboard)
        self.proxy = ChannelFilter(self)
        self.proxy.setSourceModel(self.model)
        self.build_ui()
        self.restore_editor_layout()
        geometry = self.settings.value('window_geometry')
        if geometry is not None:
            self.restoreGeometry(geometry)
        self.set_theme(self.settings.value('theme', 'dark'))
        self.update_status()
        self.offer_recovery()
        self.catalog_timer = QTimer(self)
        self.catalog_timer.setInterval(60 * 60 * 1000)
        self.catalog_timer.timeout.connect(self.maybe_refresh_catalog)
        self.catalog_timer.start()
        QTimer.singleShot(2500, self.maybe_refresh_catalog)

    def build_ui(self):
        outer = QWidget(self)
        self.setCentralWidget(outer)
        layout = QHBoxLayout(outer)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        split = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(split)
        # Fixed navigation rail: brand and controls stay visible while the list scrolls.
        sidebar = QFrame()
        sidebar.setObjectName('navigationPanel')
        sidebar.setMinimumWidth(224)
        sidebar.setMaximumWidth(260)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(0, 16, 0, 14)
        side_layout.setSpacing(8)
        brand = QWidget()
        brand_layout = QHBoxLayout(brand)
        brand_layout.setContentsMargins(18, 4, 14, 12)
        logo = QLabel()
        image_path = Path(__file__).resolve().parents[2] / 'assets' / 'zapsnap-48.png'
        if image_path.is_file():
            from PySide6.QtGui import QPixmap
            logo.setPixmap(QPixmap(str(image_path)).scaled(42, 42,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))
        logo.setFixedSize(44, 44)
        brand_layout.addWidget(logo)
        words = QVBoxLayout()
        words.setSpacing(0)
        name = QLabel('ZapSnap')
        name.setObjectName('brandName')
        words.addWidget(name)
        caption = QLabel('KANAL YÖNETİMİ')
        caption.setObjectName('brandSub')
        words.addWidget(caption)
        brand_layout.addLayout(words)
        side_layout.addWidget(brand)
        self.nav = QListWidget()
        self.nav.setObjectName('mainNavigation')
        self.nav.addItems(['Genel Bakış', 'Kanal Düzenleyici', 'Favori Yönetimi', 'Liste Karşılaştırma', 'Kanal Analizi', 'Sınıflandırma', 'Uydu Kataloğu', 'Cihaz Formatları', 'Kurtarma', 'Güncellemeler', 'İşlem Geçmişi', 'Ayarlar'])
        self.nav.setMaximumWidth(260)
        self.nav.setMinimumWidth(210)
        self.nav.setSpacing(2)
        self.nav.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav.setAutoScroll(True)
        self.nav.setAccessibleName("ZapSnap gezinme menüsü")
        sidebar_icons = (
            'dashboard', 'channels', 'favorites', 'compare', 'analysis',
            'classification', 'satellite', 'device', 'recover', 'update',
            'history', 'settings')
        for index, symbol in enumerate(sidebar_icons):
            self.nav.item(index).setIcon(vector_icon(symbol))
        self.nav.setIconSize(QSize(22, 22))
        side_layout.addWidget(self.nav, 1)
        self.recent_button = QPushButton('Son Açılan Dosyalar ▾')
        self.recent_button.setToolTip('Bu bilgisayarda daha önce açılan kanal listeleri')
        self.recent_button.setAccessibleName('Son açılan kanal listeleri')
        self.recent_menu = QMenu(self.recent_button)
        self.recent_menu.aboutToShow.connect(self.refresh_recent_menu)
        self.recent_button.setMenu(self.recent_menu)
        self.recent_button.setObjectName('recentFilesButton')
        side_layout.addWidget(self.recent_button)
        nav_hint = QLabel('Ctrl+1 Genel Bakış  ·  Ctrl+2 Kanallar')
        nav_hint.setObjectName('brandSub')
        nav_hint.setWordWrap(True)
        nav_hint.setContentsMargins(16, 0, 10, 0)
        side_layout.addWidget(nav_hint)
        split.addWidget(sidebar)
        self.pages = QStackedWidget()
        self.pages.setAccessibleName("ZapSnap çalışma alanı")
        split.addWidget(self.pages)
        split.setStretchFactor(1, 1)
        split.setChildrenCollapsible(False)
        split.setSizes([235, 1135])
        self.nav.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.build_dashboard_page()

        editor = QWidget()
        el = QVBoxLayout(editor)
        el.setContentsMargins(24, 24, 24, 24)
        el.setSpacing(12)
        top = QHBoxLayout()
        title = QLabel('Kanal Düzenleyici')
        title.setObjectName('pageTitle')
        top.addWidget(title)
        top.addStretch()
        for label, fn in [('Aç', self.open_dialog), ('Farklı Kaydet', self.save_as),
                          ('Referans Sırala', self.apply_reference_ordering_dialog),
                          ('Geri Al', self.undo), ('İleri Al', self.redo),
                          ('Seçilenleri Sil', self.remove_selected)]:
            button = QPushButton(label)
            if label == 'Aç':
                button.setProperty('role', 'primary')
            elif label == 'Seçilenleri Sil':
                button.setProperty('role', 'danger')
            button.clicked.connect(fn)
            top.addWidget(button)
        el.addLayout(top)
        self.editor_source_hint = QLabel('Bir kanal listesi açarak başlayın · Dosyalar cihazınıza geri yazılmaz')
        self.editor_source_hint.setObjectName('sectionHint')
        el.addWidget(self.editor_source_hint)
        self.search = QLineEdit()
        self.search.setPlaceholderText('Kanal ara · ad, grup, kimlik veya yayın adresi…  (Ctrl+F)')
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("Kanal ara")
        self.search.textChanged.connect(self.search_changed)
        el.addWidget(self.search)
        filters = QHBoxLayout()
        filters.addWidget(QLabel('Görünüm:'))
        self.view_picker = QComboBox()
        self.view_picker.setMinimumWidth(240)
        self.view_picker.currentIndexChanged.connect(self.choose_view)
        filters.addWidget(self.view_picker)
        filters.addStretch()
        for label, fn in [('Toplu Düzenle', self.bulk_edit_selected),
                          ('Adına Göre Sırala', self.sort_by_name),
                          ('Favorileri Üste Al', self.sort_favorites)]:
            btn = QPushButton(label)
            btn.clicked.connect(fn)
            filters.addWidget(btn)
        el.addLayout(filters)
        reporting = QHBoxLayout()
        copy_button = QPushButton('Seçilenleri Kopyala')
        copy_button.setToolTip('Seçili kanalları tablo olarak panoya kopyala (Ctrl+Shift+C)')
        copy_button.clicked.connect(self.copy_selected_channels)
        reporting.addWidget(copy_button)
        report_button = QPushButton('Görünenleri CSV Raporla')
        report_button.setToolTip('Arama ve filtreye uyan kanalları salt okunur CSV raporu olarak dışa aktar')
        report_button.clicked.connect(self.export_visible_channels)
        reporting.addWidget(report_button)
        reporting.addStretch()
        el.addLayout(reporting)
        self.search_error = QLabel('')
        self.search_error.setStyleSheet('color: #dc8b52;')
        self.search_error.hide()
        el.addWidget(self.search_error)
        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)
        self.table.setSortingEnabled(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 260)
        self.table.setColumnWidth(1, 175)
        self.table.setColumnWidth(2, 360)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        self.table.setWordWrap(False)
        self.table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.table.setAccessibleName("Düzenlenebilir kanal tablosu")
        # Views can consume drag events before the main window receives them.
        # Install the same safe file-drop handler on the table viewport.
        self.table.viewport().setAcceptDrops(True)
        self.table.viewport().installEventFilter(self)
        self.table.horizontalHeader().sectionResized.connect(self.remember_table_layout)
        self.table.horizontalHeader().sortIndicatorChanged.connect(self.remember_table_layout)
        el.addWidget(self.table)
        self.build_channel_details()
        self.table.selectionModel().currentChanged.connect(self.refresh_channel_details)
        self.proxy.modelReset.connect(self.refresh_channel_details)
        self.model.changed.connect(self.refresh_channel_details)
        self.pages.addWidget(editor)
        self.build_favorites_page()
        self.build_comparison_page()
        self.build_analysis_page()
        self.build_classification_page()

        catalog_page, cl = self._page('Uydu Kataloğu',
            'TV/radyo kanal kataloğu ve ayrı dünya transponder kataloğu. Listeler salt okunurdur.')
        self.catalog_summary = QLabel('Yerel katalog yükleniyor…')
        self.catalog_summary.setObjectName('sectionHint')
        self.catalog_summary.setWordWrap(True)
        self.catalog_summary.setTextFormat(Qt.TextFormat.PlainText)
        cl.addWidget(self.catalog_summary)
        actions = QHBoxLayout()
        self.catalog_import = QPushButton('JSON kataloğu içe aktar')
        self.catalog_import.clicked.connect(self.import_catalog)
        actions.addWidget(self.catalog_import)
        self.catalog_update = QPushButton('Çevrimiçi güncelle')
        self.catalog_update.clicked.connect(self.update_catalog)
        actions.addWidget(self.catalog_update)
        self.catalog_compare = QPushButton('Açık listeyle karşılaştır')
        self.catalog_compare.clicked.connect(self.compare_catalog_preview)
        actions.addWidget(self.catalog_compare)
        catalog_export = QPushButton('Kataloğu CSV dışa aktar')
        catalog_export.clicked.connect(self.export_catalog)
        actions.addWidget(catalog_export)
        actions.addStretch()
        cl.addLayout(actions)
        from src.ui.qt_transponders import TransponderDialog
        world_catalog = QPushButton('Dünya uydu transponderleri…')
        world_catalog.clicked.connect(lambda: TransponderDialog(self, channels=self.state.channels).exec())
        cl.addWidget(world_catalog)
        catalog_controls = QHBoxLayout()
        self.catalog_satellite = QComboBox()
        self.catalog_satellite.setAccessibleName('Uyduya göre filtrele')
        self.catalog_satellite.setMinimumWidth(200)
        catalog_controls.addWidget(self.catalog_satellite)
        self.catalog_search = QLineEdit()
        self.catalog_search.setPlaceholderText('Uydu, kanal, frekans veya polarizasyona göre ara…')
        self.catalog_search.setAccessibleName('Uydu kataloğunda ara')
        catalog_controls.addWidget(self.catalog_search, 1)
        cl.addLayout(catalog_controls)
        self.catalog_search_error = QLabel('')
        self.catalog_search_error.setObjectName('validationMessage')
        self.catalog_search_error.hide()
        cl.addWidget(self.catalog_search_error)
        self.catalog_model = SatelliteCatalogModel(ChannelState(self.read_catalog()), self)
        self.catalog_proxy = CatalogFilter(self)
        self.catalog_proxy.setSourceModel(self.catalog_model)
        self.catalog_search.setClearButtonEnabled(True)
        self.catalog_search.textChanged.connect(self.filter_catalog_search)
        self.catalog_satellite.currentIndexChanged.connect(self.filter_catalog_satellite)
        self.refresh_satellite_options()
        catalog_table = QTableView()
        catalog_table.setAccessibleName('Uydu frekansları ve kanalları')
        catalog_table.setAlternatingRowColors(True)
        catalog_table.setShowGrid(False)
        catalog_table.verticalHeader().setVisible(False)
        catalog_table.setModel(self.catalog_proxy)
        catalog_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        catalog_table.setSortingEnabled(True)
        catalog_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        catalog_table.horizontalHeader().setStretchLastSection(True)
        cl.addWidget(catalog_table)
        self.catalog_table = catalog_table
        self.pages.addWidget(catalog_page)
        self.refresh_catalog_summary()

        devices, dl = self._page('Cihaz Formatları',
            'Doğrulanmış cihaz şemaları ve destek durumları. Kanal dosyalarını Düzenleyici → Aç bölümünden içe aktarabilirsiniz.')
        safety = QLabel('Özgün cihaz formatına geri yazma kapalıdır. Okunabilirlik yalnız doğrulanmış şemalar için geçerlidir.')
        safety.setObjectName('sectionHint')
        safety.setWordWrap(True)
        dl.addWidget(safety)
        inspection_controls = QHBoxLayout()
        self.device_inspect = QPushButton('Dosya Uyumluluğunu İncele…')
        self.device_inspect.setProperty('role', 'primary')
        self.device_inspect.clicked.connect(self.inspect_device_file)
        inspection_controls.addWidget(self.device_inspect)
        self.device_preview = QCheckBox('İlk 12 kanal adını göster')
        self.device_preview.setToolTip('Yalnızca rapor penceresinde gösterilir; varsayılan kapalıdır.')
        inspection_controls.addWidget(self.device_preview)
        inspection_controls.addStretch()
        dl.addLayout(inspection_controls)
        capability_controls = QHBoxLayout()
        self.device_search = QLineEdit()
        self.device_search.setPlaceholderText('Üretici, şema veya dosya biçimi ara…')
        self.device_search.setClearButtonEnabled(True)
        self.device_search.setAccessibleName('Cihaz formatlarında ara')
        capability_controls.addWidget(self.device_search, 1)
        self.device_readable_only = QCheckBox('Yalnız okunabilir şemalar')
        capability_controls.addWidget(self.device_readable_only)
        self.device_export = QPushButton('Görünenleri CSV dışa aktar')
        self.device_export.clicked.connect(self.export_device_report)
        capability_controls.addWidget(self.device_export)
        self.device_lamedb_export = QPushButton('Deneysel lamedb v4 aktar')
        self.device_lamedb_export.setToolTip('Yalnız açık Enigma2/Dreamstar lamedb v4 listesini yeni bir dosyaya aktarır; özgün yedeğe dokunmaz.')
        self.device_lamedb_export.clicked.connect(self.export_lamedb_v4_experimental)
        capability_controls.addWidget(self.device_lamedb_export)
        dl.addLayout(capability_controls)
        self.device_summary = QLabel('')
        self.device_summary.setObjectName('sectionHint')
        self.device_summary.setAccessibleName('Cihaz formatı destek özeti')
        dl.addWidget(self.device_summary)
        self.device_model = DeviceCapabilityModel(self)
        self.device_proxy = DeviceCapabilityFilter(self)
        self.device_proxy.setSourceModel(self.device_model)
        self.device_search.textChanged.connect(self.filter_devices)
        self.device_readable_only.toggled.connect(self.filter_devices)
        self.device_table = QTableView()
        self.device_table.setModel(self.device_proxy)
        self.device_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.device_table.setAlternatingRowColors(True)
        self.device_table.setShowGrid(False)
        self.device_table.verticalHeader().setVisible(False)
        self.device_table.setAccessibleName("Desteklenen cihaz formatları")
        self.device_table.horizontalHeader().setStretchLastSection(True)
        dl.addWidget(self.device_table)
        self.pages.addWidget(devices)
        self.filter_devices()
        self.build_recovery_page()
        self.build_update_page()
        self.build_history_page()
        self.build_settings_page()
        self.nav.setCurrentRow(0)
        self.refresh_views()
        self.apply_display_preferences()
        self.status = self.statusBar()
        self.quick_theme = QComboBox()
        self.quick_theme.setToolTip("Arayüz temasını değiştir")
        self.quick_theme.addItems(['Koyu', 'Açık'])
        self.quick_theme.setCurrentIndex(0 if self.settings.value('theme', 'dark') == 'dark' else 1)
        self.quick_theme.currentIndexChanged.connect(lambda i: self.set_theme('dark' if i == 0 else 'light'))
        self.status.addPermanentWidget(self.quick_theme)
        self.status.setSizeGripEnabled(True)
        self.status.addPermanentWidget(self.details_toggle)
        for name, shortcut, fn in [('Aç', 'Ctrl+O', self.open_dialog),
                                   ('Kaydet', 'Ctrl+Shift+S', self.save_as),
                                   ('Geri Al', 'Ctrl+Z', self.undo),
                                   ('İleri Al', 'Ctrl+Y', self.redo),
                                   ('Kanal Analizi', 'Ctrl+I', self.open_analysis),
                                   ('Sınıflandırma', 'Ctrl+Shift+I', self.open_classification),
                                   ('Kanal Bul', 'Ctrl+F', self.focus_search),
                                   ('Seçileni Kopyala', 'Ctrl+Shift+C', self.copy_selected_channels),
                                   ('Genel Bakış', 'Ctrl+1', self.open_dashboard),
                                   ('Kanal Düzenleyici', 'Ctrl+2', self.open_editor),
                                   ('Kanal Ayrıntıları', 'Ctrl+D', self.toggle_channel_details)]:
            act = QAction(name, self)
            act.setShortcut(QKeySequence(shortcut))
            act.triggered.connect(fn)
            self.addAction(act)
            if name in ('Geri Al', 'İleri Al', 'Kaydet'):
                self.table.addAction(act)

    def build_channel_details(self):
        """A read-only inspector, never alters imported channels or original files."""
        self.details_dock = QDockWidget('Kanal Ayrıntıları', self)
        self.details_dock.setObjectName('channelDetailsDock')
        self.details_dock.setAllowedAreas(Qt.DockWidgetArea.RightDockWidgetArea | Qt.DockWidgetArea.LeftDockWidgetArea)
        self.details_dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetClosable |
            QDockWidget.DockWidgetFeature.DockWidgetMovable |
            QDockWidget.DockWidgetFeature.DockWidgetFloatable)
        container = QWidget()
        vl = QVBoxLayout(container)
        vl.setContentsMargins(14, 14, 14, 14)
        vl.setSpacing(9)
        self.details_title = QLabel('Kanal seçilmedi')
        self.details_title.setObjectName('sectionTitle')
        self.details_title.setWordWrap(True)
        vl.addWidget(self.details_title)
        self.details_hint = QLabel('Kanal tablosunda bir kayıt seçin. Bu panel yalnızca bilgi gösterir.')
        self.details_hint.setObjectName('sectionHint')
        self.details_hint.setWordWrap(True)
        vl.addWidget(self.details_hint)
        self.details_tree = QTreeWidget()
        self.details_tree.setHeaderLabels(['Özellik', 'Değer'])
        self.details_tree.setRootIsDecorated(False)
        self.details_tree.setAlternatingRowColors(True)
        self.details_tree.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.details_tree.setAccessibleName('Seçili kanalın ayrıntıları')
        self.details_tree.header().setStretchLastSection(True)
        self.details_tree.setColumnWidth(0, 120)
        vl.addWidget(self.details_tree, 1)
        self.details_dock.setWidget(container)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.details_dock)
        self.details_dock.setMinimumWidth(250)
        self.details_dock.resize(320, self.height())
        self.details_toggle = QPushButton('Ayrıntılar')
        self.details_toggle.setCheckable(True)
        self.details_toggle.setToolTip('Seçilen kanalın bilgilerini göster/gizle (Ctrl+D)')
        self.details_toggle.setChecked(self.settings.value('channel_details_visible', True, type=bool))
        self.details_toggle.toggled.connect(self.details_dock.setVisible)
        self.details_dock.visibilityChanged.connect(self.details_toggle.setChecked)
        self.details_dock.visibilityChanged.connect(self.remember_details_visibility)
        self.details_dock.setVisible(self.details_toggle.isChecked())

    def toggle_channel_details(self):
        self.details_dock.setVisible(not self.details_dock.isVisible())

    def remember_details_visibility(self, visible):
        self.settings.setValue('channel_details_visible', bool(visible))

    def refresh_channel_details(self, *_):
        if not hasattr(self, 'details_tree'):
            return
        selected = self.table.currentIndex()
        self.details_tree.clear()
        if not selected.isValid():
            self.details_title.setText('Kanal seçilmedi')
            self.details_hint.setText('Kanal tablosunda bir kayıt seçin.')
            return
        source = self.proxy.mapToSource(selected)
        row = source.row()
        if row < 0 or row >= len(self.state.channels):
            self.details_title.setText('Kanal seçilmedi')
            self.details_hint.setText('Kanal tablosunda bir kayıt seçin.')
            return
        channel = self.state.channels[row]
        self.details_title.setText(str(channel.name or 'İsimsiz kanal'))
        self.details_hint.setText('Salt okunur ayrıntılar · özgün cihaz verisi değiştirilmez')
        for key, value in describe_channel(channel):
            item = QTreeWidgetItem([key, value])
            item.setToolTip(1, value)
            self.details_tree.addTopLevelItem(item)

    def remember_table_layout(self, *_):
        if getattr(self, '_restoring_columns', False):
            return
        if not hasattr(self, 'table'):
            return
        header = self.table.horizontalHeader()
        if not header:
            return
        self.settings.setValue('editor_column_widths',
            [header.sectionSize(i) for i in range(self.model.columnCount())])
        self.settings.setValue('editor_sort_column', header.sortIndicatorSection())
        self.settings.setValue('editor_sort_order', int(header.sortIndicatorOrder().value))

    def restore_editor_layout(self):
        self._restoring_columns = True
        try:
            widths = self.settings.value('editor_column_widths', None)
            if isinstance(widths, list) and len(widths) == self.model.columnCount():
                for i, value in enumerate(widths):
                    try:
                        width = int(value)
                    except (ValueError, TypeError):
                        continue
                    if 60 <= width <= 1600:
                        self.table.setColumnWidth(i, width)
            col = self.settings.value('editor_sort_column', None)
            if col is not None:
                try:
                    col = int(col)
                    order = int(self.settings.value('editor_sort_order', 0))
                    if 0 <= col < self.model.columnCount() and order in (0, 1):
                        self.table.sortByColumn(col, Qt.SortOrder(order))
                except (TypeError, ValueError):
                    pass
        finally:
            self._restoring_columns = False

    def filter_devices(self, *_):
        self.device_proxy.set_term(self.device_search.text())
        self.device_proxy.set_readable_only(self.device_readable_only.isChecked())
        supported = sum(item.read_supported for item in CAPABILITIES)
        self.device_summary.setText(
            f'{self.device_proxy.rowCount()} görünür şema · '
            f'{supported} doğrulanmış okunabilir şema / {len(CAPABILITIES)} tanımlı şema · '
            'Cihaza geri yazma kapalıdır.')

    def inspect_device_file(self):
        if self.device_worker is not None:
            return
        path, _ = QFileDialog.getOpenFileName(self, 'İncelenecek kanal dosyası', '',
                                              'Tüm dosyalar (*)')
        if not path:
            return
        self.device_inspect.setEnabled(False)
        self.device_inspect.setText('Dosya inceleniyor…')
        self.device_preview.setEnabled(False)
        self.device_worker = DeviceInspectionWorker(Path(path), self.device_preview.isChecked())
        self.device_worker.signals.finished.connect(self.device_inspection_finished)
        self.device_worker.signals.failed.connect(self.device_inspection_failed)
        self.update_pool.start(self.device_worker)

    def _reset_device_inspection(self):
        self.device_worker = None
        self.device_inspect.setEnabled(True)
        self.device_inspect.setText('Dosya Uyumluluğunu İncele…')
        self.device_preview.setEnabled(True)

    @Slot(object)
    def device_inspection_finished(self, report):
        preview = self.device_worker.include_preview
        self._reset_device_inspection()
        dialog = QDialog(self)
        dialog.setWindowTitle('Dosya Uyumluluk Raporu')
        dialog.resize(780, 550)
        layout = QVBoxLayout(dialog)
        text = QTextEdit(dialog)
        text.setReadOnly(True)
        text.setPlainText(format_report(report, show_preview=preview))
        layout.addWidget(text)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=dialog)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        dialog.exec()

    @Slot(str)
    def device_inspection_failed(self, message):
        self._reset_device_inspection()
        QMessageBox.warning(self, 'Dosya Uyumluluğu', message)

    def export_device_report(self):
        rows = filtered_capability_rows(self.device_search.text(),
                                        self.device_readable_only.isChecked())
        if not rows:
            QMessageBox.information(self, 'Cihaz uyumluluğu', 'Dışa aktarılacak şema yok.')
            return
        target, _ = QFileDialog.getSaveFileName(self, 'Cihaz uyumluluk raporu',
                                                'ZapSnap-Cihaz-Uyumluluk.csv', 'CSV (*.csv)')
        if not target:
            return
        path = Path(target)
        if path.suffix.lower() != '.csv':
            QMessageBox.warning(self, 'Dosya uzantısı', 'CSV uzantısı kullanılmalıdır.')
            return
        try:
            ensure_distinct_export_target(path, self.source_path)
            # Excel-friendly BOM; content is still UTF-8.
            path.write_text(device_report_csv(rows), encoding='utf-8-sig', newline='')
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, 'Kaydedilemedi', str(exc))
            return
        self.statusBar().showMessage(f'{len(rows)} şema CSV raporuna aktarıldı.', 6000)

    def export_lamedb_v4_experimental(self):
        rows = [ch for ch in self.state.channels
                if (ch.attrs or {}).get('source_format') == 'dreamstar-lamedb-v4']
        if not rows:
            QMessageBox.information(
                self, 'Deneysel lamedb v4',
                'Açık listede dışa aktarılabilecek Enigma2/Dreamstar lamedb v4 kaydı bulunmuyor.')
            return
        reply = QMessageBox.warning(
            self, 'Deneysel dışa aktarma uyarısı',
            f'{len(rows)} lamedb v4 kaydı yalnızca YENİ bir dosyaya yazılacak.\n'
            'Özgün yedeğiniz değiştirilmez; bouquet dosyaları üretilmez ve gerçek cihazda '
            'kullanmadan önce mutlaka yedek almalısınız.\n\nDevam edilsin mi?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel)
        if reply != QMessageBox.StandardButton.Yes:
            return
        target, _ = QFileDialog.getSaveFileName(self, 'Yeni lamedb v4 dosyası', 'lamedb', 'Tüm Dosyalar (*)')
        if not target:
            return
        path = Path(target)
        try:
            ensure_distinct_export_target(path, self.source_path)
            from src.devices.dreamstar_import import write_lamedb_v4
            write_lamedb_v4(path, rows)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, 'Dışa aktarılamadı', str(exc))
            return
        self.statusBar().showMessage(f'{len(rows)} kayıt yeni lamedb v4 dosyasına aktarıldı.', 6000)

    def current_catalog(self):
        try:
            return load_cached()
        except (CatalogError, OSError):
            return None

    def read_catalog(self):
        cached = self.current_catalog()
        if cached is not None:
            return [Channel(name=r['name'], group='Uydu Kataloğu', url='',
                            attrs={key: value for key, value in r.items() if key != 'name'})
                    for r in cached.records]
        path = Path(__file__).resolve().parents[2] / 'data' / 'Turksat_42E_Tum_Kayitlar_v03.json'
        try:
            rows = json.loads(path.read_text(encoding='utf-8'))
            return [Channel(**{k: v for k, v in row.items() if k in Channel.__dataclass_fields__})
                    for row in rows if isinstance(row, dict)]
        except (OSError, ValueError, TypeError):
            return []

    def refresh_satellite_options(self):
        if not hasattr(self, 'catalog_satellite'):
            return
        previous = self.catalog_satellite.currentData() or ''
        rows = [c.attrs for c in self.catalog_model.state.channels]
        summary = catalog_statistics(rows)
        self.catalog_satellite.blockSignals(True)
        self.catalog_satellite.clear()
        self.catalog_satellite.addItem('Tüm uydular', '')
        choice = 0
        for idx, (satellite, count) in enumerate(summary['per_satellite'].items(), 1):
            self.catalog_satellite.addItem(f'{satellite} ({count})', satellite)
            if previous == satellite:
                choice = idx
        self.catalog_satellite.setCurrentIndex(choice)
        self.catalog_satellite.blockSignals(False)
        self.catalog_proxy.set_satellite(self.catalog_satellite.currentData())

    def filter_catalog_satellite(self, index):
        self.catalog_proxy.set_satellite(self.catalog_satellite.itemData(index))
        self.refresh_catalog_summary()

    def filter_catalog_search(self, term):
        valid = self.catalog_proxy.set_term(term)
        self.catalog_search_error.setText(self.catalog_proxy.error)
        self.catalog_search_error.setVisible(not valid)
        self.refresh_catalog_summary()

    def refresh_catalog_summary(self):
        if not hasattr(self, 'catalog_summary'):
            return
        cached = self.current_catalog()
        source = (f'Kaynak: {cached.source} · Oluşturulma: {cached.generated_at}'
                  if cached else 'Başlangıç verisi: paket içindeki Türksat listesi (güncelliği doğrulanmadı)')
        rows = [c.attrs for c in self.catalog_model.state.channels]
        metrics = catalog_statistics(rows)
        visible = self.catalog_proxy.rowCount() if hasattr(self, 'catalog_proxy') else len(rows)
        self.catalog_summary.setText(
            f"{metrics['channels']:,} kayıt · {metrics['satellites']} uydu · "
            f"{metrics['transponders']:,} transponder · {visible:,} görünür · {source} · "
            'Katalog kayıtları cihaz listesini otomatik değiştirmez.'.replace(',', '.'))

    def reload_catalog(self):
        self.catalog_model.state = ChannelState(self.read_catalog())
        self.catalog_model.refresh()
        self.refresh_satellite_options()
        self.refresh_catalog_summary()

    def import_catalog(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Katalog JSON dosyasını seç', '', 'JSON (*.json)')
        if not path:
            return
        try:
            with open(path, 'rb') as stream:
                raw = stream.read(32 * 1024 * 1024 + 1)
            from src.satellites.catalog import parse_snapshot
            candidate = parse_snapshot(raw)
            reply = QMessageBox.question(self, 'Katalogu güncelle',
                f'{len(candidate.records)} kayıt · {candidate.source}\n'
                'Mevcut katalog önbelleği değiştirilsin mi? Kanal dosyalarınız etkilenmez.',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                install_snapshot(raw)
                self.reload_catalog()
        except (CatalogError, OSError) as exc:
            QMessageBox.warning(self, 'Katalog alınamadı', str(exc))

    def update_catalog(self):
        if self.catalog_busy:
            return
        from src.satellites.catalog import validate_feed_url
        url = str(self.settings.value('catalog_feed_url', '') or '').strip()
        try:
            validate_feed_url(url)
        except CatalogError:
            QMessageBox.information(self, 'Katalog veri kaynağı',
                'Ayarlar bölümünden izin verilen, proje hesabındaki HTTPS JSON akışını belirleyin. '
                'Henüz herkesi kapsayan doğrulanmış bir frekans kaynağı tanımlı değil.')
            return
        self.catalog_busy = True
        self.catalog_update.setEnabled(False)
        self.catalog_summary.setText('Çevrimiçi katalog kontrol ediliyor…')
        worker = CatalogWorker(url)
        self.catalog_worker = worker
        worker.signals.finished.connect(self.catalog_downloaded)
        worker.signals.failed.connect(self.catalog_failed)
        self.update_pool.start(worker)

    def catalog_failed(self, reason):
        self.catalog_busy = False
        self.catalog_update.setEnabled(True)
        self.settings.setValue('catalog_last_check',
            __import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat())
        self.refresh_catalog_summary()
        self.status.showMessage('Uydu kataloğu yenilenemedi; eski veriler korunuyor.', 15000)
        if not self.settings.value('catalog_auto_update', False, type=bool):
            QMessageBox.warning(self, 'Katalog güncellenemedi', str(reason))

    def catalog_downloaded(self, raw):
        self.catalog_busy = False
        self.catalog_update.setEnabled(True)
        from src.satellites.catalog import parse_snapshot
        try:
            candidate = parse_snapshot(raw)
            current = self.current_catalog()
            self.settings.setValue('catalog_last_check',
                __import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat())
            if current and current.checksum == candidate.checksum:
                self.refresh_catalog_summary()
                return
            install_snapshot(raw)
            self.reload_catalog()
            self.status.showMessage(f'Uydu kataloğu yenilendi · {len(candidate.records)} kayıt', 15000)
        except (CatalogError, OSError) as exc:
            self.catalog_failed(str(exc))

    def maybe_refresh_catalog(self):
        if not self.settings.value('catalog_auto_update', False, type=bool) or self.catalog_busy:
            return
        from datetime import datetime, timezone, timedelta
        last = self.settings.value('catalog_last_check', '')
        try:
            recent = datetime.fromisoformat(str(last))
            if recent.tzinfo and datetime.now(timezone.utc) - recent < timedelta(hours=24):
                return
        except ValueError:
            pass
        from src.satellites.catalog import validate_feed_url
        try:
            validate_feed_url(str(self.settings.value('catalog_feed_url', '')))
        except CatalogError:
            return
        self.update_catalog()

    def export_catalog(self):
        cached = self.current_catalog()
        if cached is None:
            QMessageBox.information(self, 'CSV dışa aktar',
                'Önce doğrulanmış JSON katalog verisi içe aktarın.')
            return
        path, _ = QFileDialog.getSaveFileName(self, 'Uydu kataloğunu CSV olarak kaydet',
            'zapsnap-uydu-katalog.csv', 'CSV (*.csv)')
        if not path:
            return
        from src.satellites.catalog import export_csv
        try:
            ensure_distinct_export_target(path, self.source_path).write_text(export_csv(cached.records), encoding='utf-8-sig')
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, 'CSV kaydedilemedi', str(exc))

    def compare_catalog_preview(self):
        cached = self.current_catalog()
        if cached is None:
            QMessageBox.information(self, 'Frekans karşılaştırma',
                'Doğrulanmış yeni katalog bulunamadı. Önce bir veri kaynağı içe aktarın.')
            return
        differences = compare_catalog(self.state.channels, cached.records)
        if not differences:
            QMessageBox.information(self, 'Frekans karşılaştırma',
                'Kesin eşleşen uydu ve kanal adları için frekans farkı bulunmadı. '
                'Bu sonuç yayınların tümünün güncel olduğunu kanıtlamaz.')
            return
        report = '\n'.join(f"{d['name']} ({d['satellite']}): {d['old']} → {d['new']} MHz"
                           for d in differences[:200])
        QMessageBox.information(self, 'Frekans değişikliği önerileri',
            f'{len(differences)} olası değişiklik bulundu. Kanal dosyası değiştirilmedi.\n\n'
            + report + ('\n…' if len(differences) > 200 else ''))

    def set_theme(self, theme):
        theme = 'light' if theme == 'light' else 'dark'
        apply_theme(theme)
        self.settings.setValue('theme', theme)
        idx = 0 if theme == 'dark' else 1
        for combo in (getattr(self, 'quick_theme', None), getattr(self, 'settings_theme', None)):
            if combo is not None and combo.currentIndex() != idx:
                combo.blockSignals(True)
                combo.setCurrentIndex(idx)
                combo.blockSignals(False)

    def search_changed(self, text):
        valid = self.proxy.set_term(text)
        self.search_error.setText(self.proxy.error)
        self.search_error.setVisible(not valid)
        self.update_status()

    def refresh_views(self):
        if not hasattr(self, 'view_picker'):
            return
        previous = self.view_picker.currentData() or ('all', '')
        choices = [('all', '', 'Tüm kanallar'), ('default', '', '★ Favoriler')]
        choices += [('category', name, 'Kategori: ' + name) for name in
                    sorted({c.group for c in self.state.channels if c.group}, key=str.casefold)]
        choices += [('named', name, '☆ ' + name) for name in available_groups(self.state.channels)]
        self.view_picker.blockSignals(True)
        self.view_picker.clear()
        idx = 0
        for i, (kind, value, title) in enumerate(choices):
            data = (kind, value)
            self.view_picker.addItem(title, data)
            if data == previous:
                idx = i
        self.view_picker.setCurrentIndex(idx)
        self.view_picker.blockSignals(False)
        kind, value = self.view_picker.currentData()
        self.proxy.set_view(kind, value)

    def choose_view(self, index):
        value = self.view_picker.itemData(index)
        if value:
            self.proxy.set_view(*value)
            self.update_status()

    def selected_source_rows(self):
        return sorted({self.proxy.mapToSource(i).row() for i in self.table.selectedIndexes()})

    def visible_source_rows(self):
        """Respect the proxy's current search, filters and sort order."""
        return [self.proxy.mapToSource(self.proxy.index(row, 0)).row()
                for row in range(self.proxy.rowCount())]

    def copy_selected_channels(self):
        rows = self.selected_source_rows()
        if not rows:
            QMessageBox.information(self, 'Panoya kopyala', 'Önce kanal seçin.')
            return
        QApplication.clipboard().setText(
            channels_tsv(self.state.channels[index] for index in rows))
        self.status.showMessage(f'{len(rows)} kanal panoya kopyalandı.', 5000)

    def export_visible_channels(self):
        rows = self.visible_source_rows()
        if not rows:
            QMessageBox.information(self, 'CSV raporu', 'Görünür kanal bulunamadı.')
            return
        path, _ = QFileDialog.getSaveFileName(self, 'Görünür kanalların raporunu kaydet',
            'ZapSnap-kanal-raporu.csv', 'CSV raporu (*.csv)')
        if not path:
            return
        target = Path(path)
        if target.suffix.lower() != '.csv':
            QMessageBox.warning(self, 'CSV raporu', 'Rapor için .csv uzantısı kullanın.')
            return
        try:
            ensure_distinct_export_target(target, self.source_path)
            # Reports are separated from the device/playlist writer intentionally.
            text = channels_csv_report(self.state.channels[index] for index in rows)
            import os
            import tempfile
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8-sig',
                    newline='', dir=str(target.parent), prefix='.zapsnap-report-',
                    suffix='.tmp', delete=False) as stream:
                temp_name = stream.name
                stream.write(text)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.replace(temp_name, target)
            finally:
                if os.path.exists(temp_name):
                    os.unlink(temp_name)
        except (OSError, UnicodeError) as exc:
            QMessageBox.critical(self, 'CSV raporu', str(exc))
            return
        self.status.showMessage(f'{len(rows)} görünür kanal raporlandı: {target.name}', 7000)

    def bulk_edit_selected(self):
        rows = self.selected_source_rows()
        if not rows:
            QMessageBox.information(self, 'Toplu düzenleme', 'Önce kanal seçin.')
            return
        options = ['Favori yap', 'Favoriden çıkar', 'Kategori değiştir']
        action, accepted = QInputDialog.getItem(self, 'Toplu düzenle',
                                                 f'{len(rows)} kanal için işlem:', options, 0, False)
        if not accepted:
            return
        kwargs = {'favorite': 'yes' if action == options[0] else 'no'}
        if action == options[2]:
            category, ok = QInputDialog.getText(self, 'Kategori değiştir', 'Yeni kategori:')
            if not ok:
                return
            kwargs = {'group': category}
        try:
            proposed, changes = bulk_preview(self.state.snapshot(), rows, **kwargs)
        except (ValueError, TypeError) as exc:
            QMessageBox.warning(self, 'Toplu düzenleme', str(exc))
            return
        if not changes:
            return
        if QMessageBox.question(self, 'Değişiklikleri onayla',
                                f'{len(changes)} kanal değiştirilecek. Onaylıyor musunuz?',
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        self.state.apply_proposal(proposed, label=f'{len(changes)} kanal toplu düzenlendi')
        self.model.refresh()

    def apply_sort(self, preset):
        try:
            proposed, changed = sort_preview(self.state.snapshot(), preset)
        except ValueError as exc:
            QMessageBox.warning(self, 'Sıralama', str(exc))
            return
        if not changed:
            return
        if QMessageBox.question(self, 'Sıralamayı onayla',
                                f'{changed} kayıt konum değiştirecek. Devam edilsin mi?',
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.state.apply_proposal(proposed, label='Kanallar sıralandı: ' + preset)
            self.model.refresh()

    def sort_by_name(self):
        self.apply_sort('name_asc')

    def sort_favorites(self):
        self.apply_sort('favorites')

    def update_status(self):
        count = len(self.state.channels)
        suffix = ' • Kaydedilmemiş değişiklikler' if self.state.dirty else ''
        self.status.showMessage(f'{count} kanal · {self.proxy.rowCount()} görünür{suffix}')
        if hasattr(self, 'editor_source_hint'):
            source = Path(self.source_path).name if self.source_path else 'Henüz dosya açılmadı'
            self.editor_source_hint.setText(f'Kaynak: {source} · {self.proxy.rowCount()} görünür kanal')
        self.refresh_dashboard()
        self.setWindowModified(self.state.dirty)

    def approve_discard(self):
        if not self.state.dirty:
            return True
        return QMessageBox.question(self, 'Kaydedilmemiş değişiklikler',
            'Kaydedilmemiş düzenlemeler kaybolacak. Devam edilsin?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes

    def open_dialog(self):
        selected, _ = QFileDialog.getOpenFileName(self, 'Kanal listesi aç', '',
            'Kanal ve cihaz listeleri (*.m3u *.m3u8 *.csv *.json *.scm *.tll *.xml *.db *.bin *.zip *.sdx *.chl);;Tüm dosyalar (*)')
        if selected:
            self.open_path(Path(selected))

    def open_path(self, path):
        if not self.approve_discard():
            return
        try:
            rows = load_file(path)
        except (OSError, ValueError, TypeError, KeyError) as e:
            QMessageBox.critical(self, 'Dosya açılamadı', str(e))
            return
        self.source_path = str(path)
        self.state.replace_all(rows)
        self.clear_owned_recovery()
        self.remember_recent_file(path)
        self.search.clear()
        self.refresh_favorites()
        self.model.refresh()
        self.nav.setCurrentRow(1)

    def remember_recent_file(self, path):
        """Store file names locally only, after a successful import."""
        prior = self.settings.value('recent_files', []) or []
        if isinstance(prior, str):
            prior = [prior]
        self.settings.setValue('recent_files', normalize_recent(prior, path))

    def refresh_recent_menu(self):
        self.recent_menu.clear()
        paths = self.settings.value('recent_files', []) or []
        if isinstance(paths, str):
            paths = [paths]
        paths = normalize_recent(paths)
        if not paths:
            placeholder = self.recent_menu.addAction('Henüz dosya açılmadı')
            placeholder.setEnabled(False)
            return
        for path in paths:
            action = self.recent_menu.addAction(recent_label(path))
            action.setToolTip(path)
            action.triggered.connect(lambda checked=False, target=path: self.open_path(Path(target)))
        self.recent_menu.addSeparator()
        self.recent_menu.addAction('Geçmişi temizle', self.clear_recent_files)

    def clear_recent_files(self):
        """Only the local file history is cleared, never the source files."""
        self.settings.remove('recent_files')
        self.status.showMessage('Son açılan dosyalar geçmişi temizlendi', 4500)

    def save_as(self):
        path, _ = QFileDialog.getSaveFileName(self, 'Kanal listesini farklı kaydet', '',
                                              'M3U (*.m3u);;CSV (*.csv);;JSON (*.json)')
        if not path:
            return
        if Path(path).suffix.lower() not in ('.m3u', '.m3u8', '.csv', '.json'):
            QMessageBox.warning(self, 'Biçim seçin', 'M3U, CSV veya JSON uzantısı kullanın.')
            return
        try:
            target = ensure_distinct_export_target(path, self.source_path)
            save_file(target, self.state.snapshot())
        except (OSError, ValueError, TypeError) as e:
            QMessageBox.critical(self, 'Kaydedilemedi', str(e))
            return
        self.state.mark_saved()
        self.clear_owned_recovery()
        self.update_status()
        self.refresh_history()

    def undo(self):
        if self.state.undo():
            self.model.refresh()

    def redo(self):
        if self.state.redo():
            self.model.refresh()

    def remove_selected(self):
        rows = self.selected_source_rows()
        if rows and QMessageBox.question(self, 'Kanal sil',
            f'{len(rows)} kanal listeden çıkarılsın?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.state.remove(rows)
            self.model.refresh()

    def apply_reference_ordering_dialog(self):
        if not self.state.channels:
            QMessageBox.information(self, 'Referans sıralama', 'Önce bir kanal listesi açın.')
            return
        target, _ = QFileDialog.getOpenFileName(
            self, 'Referans kanal listesi', '',
            'Referans Listesi (*.txt *.json *.csv *.m3u *.m3u8);;Tüm Dosyalar (*)')
        if not target:
            return
        try:
            from src.channels.reference_ordering import apply_reference_order, load_reference_list
            reference = load_reference_list(target)
            result = apply_reference_order(self.state.channels, reference)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, 'Referans listesi okunamadı', str(exc))
            return
        if not result.matched_count:
            QMessageBox.information(
                self, 'Referans sıralama',
                f'Eşleşen kanal bulunamadı (belirsiz: {result.ambiguous_count}). Liste değiştirilmedi.')
            return
        reply = QMessageBox.question(
            self, 'Referans sıralama onayı',
            f'Referans: {result.reference_count} kayıt\n'
            f'Eşleşen: {result.matched_count}\n'
            f'Eşleşmeyen (sona bırakılacak): {result.unmatched_count}\n'
            f'Belirsiz (atlanan): {result.ambiguous_count}\n\n'
            'Geri alınabilir olarak uygulansın mı?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.state.apply_proposal(list(result.ordered), label='Referans sıralama')
            self.model.refresh()
            self.statusBar().showMessage(f'Referans sıralama uygulandı ({result.matched_count} eşleşen).', 6000)

    def _page(self, title, subtitle):
        # Scrolling belongs to the page viewport, not the entire application.
        # This keeps navigation fixed and prevents controls being clipped at 1024x640.
        scroll = QScrollArea()
        scroll.setObjectName('pageScrollArea')
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setAccessibleName(f'{title} içerik alanı')
        page = QWidget()
        layout = QVBoxLayout(page)
        heading = QLabel(title)
        heading.setObjectName('pageTitle')
        layout.addWidget(heading)
        summary = QLabel(subtitle)
        summary.setObjectName('sectionHint')
        summary.setWordWrap(True)
        layout.addWidget(summary)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)
        scroll.setWidget(page)
        return scroll, layout

    def open_dashboard(self):
        self.nav.setCurrentRow(0)

    def open_editor(self):
        self.nav.setCurrentRow(1)

    def build_dashboard_page(self):
        """Overview is view-only; it does not modify channels or device files."""
        page, layout = self._page('Genel Bakış', 'Kanal listeleriniz ve çalışma alanınız tek ekranda.')
        hero = QFrame()
        hero.setObjectName('heroPanel')
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(24, 20, 24, 20)
        welcome = QLabel('ZapSnap ile kanallarınız kontrolünüzde')
        welcome.setObjectName('sectionTitle')
        hero_layout.addWidget(welcome)
        hint = QLabel('Bir kanal listesi açın, sıralayın, favorilerinizi yönetin ve güvenli biçimde dışa aktarın.')
        hint.setObjectName('sectionHint')
        hint.setWordWrap(True)
        hero_layout.addWidget(hint)
        actions = QHBoxLayout()
        for title, fn, primary in (
                ('Kanal listesi aç', self.open_dialog, True),
                ('Kanal düzenleyici', self.open_editor, False),
                ('Uydu kataloğu', lambda: self.nav.setCurrentRow(6), False)):
            button = QPushButton(title)
            if primary:
                button.setProperty('role', 'primary')
            button.clicked.connect(fn)
            actions.addWidget(button)
        actions.addStretch()
        hero_layout.addLayout(actions)
        layout.addWidget(hero)
        stats = QGridLayout()
        stats.setSpacing(12)
        self.dashboard_values = {}
        for col, (name, hint) in enumerate((('Kanallar', 'Yüklenen toplam'),
                                              ('Favoriler', 'İşaretlenen'),
                                              ('Kategoriler', 'Benzersiz gruplar'),
                                              ('Görünür', 'Geçerli filtre'))):
            card, value = stat_card(name, '0', hint)
            stats.addWidget(card, col // 2, col % 2)
            self.dashboard_values[name] = value
        layout.addLayout(stats)
        source_card = QFrame()
        source_card.setObjectName('surfaceCard')
        source_layout = QVBoxLayout(source_card)
        source_layout.setContentsMargins(20, 18, 20, 18)
        title = QLabel('Aktif çalışma dosyası')
        title.setObjectName('sectionTitle')
        source_layout.addWidget(title)
        self.dashboard_source = QLabel('Henüz bir kanal listesi açılmadı.')
        self.dashboard_source.setObjectName('sectionHint')
        self.dashboard_source.setWordWrap(True)
        self.dashboard_source.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        source_layout.addWidget(self.dashboard_source)
        self.dashboard_change = QLabel('Değişiklik yok')
        self.dashboard_change.setObjectName('statCaption')
        source_layout.addWidget(self.dashboard_change)
        layout.addWidget(source_card)
        layout.addStretch(1)
        self.pages.addWidget(page)
        self.refresh_dashboard()

    def refresh_dashboard(self):
        if not hasattr(self, 'dashboard_values'):
            return
        channels = self.state.channels
        values = {
            'Kanallar': len(channels),
            'Favoriler': sum(bool(c.favorite) for c in channels),
            'Kategoriler': len({c.group for c in channels if c.group}),
            'Görünür': self.proxy.rowCount(),
        }
        for key, value in values.items():
            self.dashboard_values[key].setText(f'{value:,}'.replace(',', '.'))
        self.dashboard_source.setText(self.source_path or 'Henüz bir kanal listesi açılmadı.')
        self.dashboard_change.setText('Kaydedilmemiş değişiklikler var' if self.state.dirty
                                      else 'Tüm değişiklikler kaydedilmiş / henüz değişiklik yok')

    def build_favorites_page(self):
        page, layout = self._page('Favori Yönetimi', 'Özel favori listeleri kanal niteliklerinde tutulur; cihaz dosyalarına geri yazılmaz.')
        self.fav_list = QListWidget()
        self.fav_list.setAccessibleName('Özel favori listeleri')
        layout.addWidget(self.fav_list)
        actions = QHBoxLayout()
        for label, handler in [('Yeni listeye ekle', self.add_named_favorite),
                               ('Listeden çıkar', self.remove_named_favorite),
                               ('Listeyi yeniden adlandır', self.rename_named_favorite)]:
            btn = QPushButton(label)
            btn.clicked.connect(handler)
            actions.addWidget(btn)
        layout.addLayout(actions)
        layout.addWidget(QLabel('İşlemler, kanal düzenleyicisinde seçili satırlara uygulanır ve geri alınabilir.'))
        self.pages.addWidget(page)
        self.refresh_favorites()

    def refresh_favorites(self):
        if not hasattr(self, 'fav_list'):
            return
        current = self.fav_list.currentItem().text() if self.fav_list.currentItem() else ''
        self.fav_list.clear()
        for name in available_groups(self.state.channels):
            self.fav_list.addItem(name)
        matches = self.fav_list.findItems(current, Qt.MatchFlag.MatchExactly)
        if matches:
            self.fav_list.setCurrentItem(matches[0])

    def _named_favorite(self):
        item = self.fav_list.currentItem()
        return item.text() if item else ''

    def _apply_favorite_proposal(self, proposed, changed):
        if changed:
            self.state.apply_proposal(proposed, label=f'{changed} favori kaydı güncellendi')
            self.model.refresh()
            self.refresh_favorites()

    def add_named_favorite(self):
        rows = self.selected_source_rows()
        if not rows:
            QMessageBox.information(self, 'Favoriler', 'Önce kanal düzenleyicisinden kanal seçin.')
            return
        name, ok = QInputDialog.getText(self, 'Özel favori listesi', 'Liste adı:', text=self._named_favorite())
        if not ok:
            return
        try:
            proposal, changed = edit_membership(self.state.snapshot(), rows, name, add=True)
            self._apply_favorite_proposal(proposal, changed)
        except ValueError as exc:
            QMessageBox.warning(self, 'Favoriler', str(exc))

    def remove_named_favorite(self):
        rows, name = self.selected_source_rows(), self._named_favorite()
        if not rows or not name:
            QMessageBox.information(self, 'Favoriler', 'Bir liste ve kanal düzenleyicisinden kanal seçin.')
            return
        try:
            proposal, changed = edit_membership(self.state.snapshot(), rows, name, add=False)
            self._apply_favorite_proposal(proposal, changed)
        except ValueError as exc:
            QMessageBox.warning(self, 'Favoriler', str(exc))

    def rename_named_favorite(self):
        old = self._named_favorite()
        if not old:
            QMessageBox.information(self, 'Favoriler', 'Bir favori listesi seçin.')
            return
        name, ok = QInputDialog.getText(self, 'Favori adını değiştir', 'Yeni ad:', text=old)
        if not ok:
            return
        try:
            proposal, changed = rename_group(self.state.snapshot(), old, name)
            self._apply_favorite_proposal(proposal, changed)
        except ValueError as exc:
            QMessageBox.warning(self, 'Favoriler', str(exc))

    def build_comparison_page(self):
        page, layout = self._page('Liste Karşılaştırma', 'Mevcut listeyle başka bir kanal dosyasını salt okunur karşılaştırır.')
        button = QPushButton('Karşılaştırılacak dosyayı seç…')
        button.clicked.connect(self.compare_dialog)
        layout.addWidget(button)
        self.comparison = QTextEdit()
        self.comparison.setReadOnly(True)
        self.comparison.setPlaceholderText('Karşılaştırma sonucu burada gösterilecek. Hiçbir dosya değiştirilmeyecek.')
        layout.addWidget(self.comparison)
        self.pages.addWidget(page)

    def compare_dialog(self):
        target, _ = QFileDialog.getOpenFileName(self, 'Karşılaştırılacak listeyi seç', '', 'Tüm dosyalar (*)')
        if not target:
            return
        try:
            other = load_file(Path(target))
            result = compare_channels(self.state.snapshot(), other)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            QMessageBox.warning(self, 'Karşılaştırma başarısız', str(exc))
            return
        self.comparison.setPlainText(
            f'Mevcut: {result["current"]} · Karşılaştırılan: {result["other"]}\n'
            f'Ortak: {result["common"]} · Yalnız mevcut: {len(result["only_current"])} · '
            f'Yalnız diğer: {len(result["only_other"])}\n\n'
            'YALNIZ MEVCUT LİSTE\n' + '\n'.join(result['only_current'][:300]) +
            '\n\nYALNIZ KARŞILAŞTIRILAN LİSTE\n' + '\n'.join(result['only_other'][:300]) +
            ('\n\nİlk 300 kayıt gösteriliyor.' if max(map(len, (result['only_current'], result['only_other']))) > 300 else '')
        )

    def build_analysis_page(self):
        page, layout = self._page('Kanal Analizi',
            'Yalnızca çalışma kopyası incelenir. Olası eşleşmeler otomatik silinmez veya birleştirilmez.')
        controls = QHBoxLayout()
        button = QPushButton('Analizi yenile')
        button.clicked.connect(self.refresh_analysis)
        controls.addWidget(button)
        controls.addStretch()
        layout.addLayout(controls)
        self.analysis_summary = QLabel('Analiz henüz çalıştırılmadı.')
        layout.addWidget(self.analysis_summary)
        self.analysis_report = QTextEdit()
        self.analysis_report.setReadOnly(True)
        self.analysis_report.setPlaceholderText('Dosya açıp Analizi yenile düğmesine basın.')
        layout.addWidget(self.analysis_report)
        self.pages.addWidget(page)

    def refresh_analysis(self):
        result = analyze_channels(self.state.snapshot())
        self.analysis_summary.setText(
            f'{result["total"]} kanal · {result["unnamed"]} adsız · '
            f'{result["without_group"]} kategorisiz · '
            f'{result["duplicate_count"]} olası mükerrer çift')
        self.analysis_report.setPlainText(render_analysis(result))

    def open_analysis(self):
        self.nav.setCurrentRow(4)
        self.refresh_analysis()

    def focus_search(self):
        self.nav.setCurrentRow(1)
        self.search.setFocus()
        self.search.selectAll()

    def build_classification_page(self):
        page, layout = self._page('Sınıflandırma',
            'Mevcut kanal gruplarını ve tahmin edilen grupları karşılaştırır. Öneriler kullanıcı onayı olmadan uygulanmaz.')
        controls = QHBoxLayout()
        btn = QPushButton('Önerileri hesapla')
        btn.clicked.connect(self.refresh_classification)
        controls.addWidget(btn)
        self.classification_confidence = QComboBox()
        self.classification_confidence.addItems([
            'Yalnız güvenilir öneriler', 'Tüm öneriler (inceleme gerekli)'])
        self.classification_confidence.setToolTip(
            'Varsayılan: doğrulanmış, sözlük ve yayın biçimine dayalı öneriler. '
            'Diğer öneriler açık onay gerektirir.')
        controls.addWidget(self.classification_confidence)
        apply_button = QPushButton('Önerileri uygula…')
        apply_button.setToolTip('Önizleme ve onaydan sonra tek geri-alınabilir işlem')
        apply_button.clicked.connect(self.apply_classification)
        controls.addWidget(apply_button)
        self.classification_export = QPushButton('CSV raporu dışa aktar')
        self.classification_export.clicked.connect(self.export_classification)
        controls.addWidget(self.classification_export)
        controls.addStretch()
        layout.addLayout(controls)
        self.classification_summary = QLabel('Rapor henüz hazırlanmadı.')
        layout.addWidget(self.classification_summary)
        self.classification_report = QTextEdit()
        self.classification_report.setReadOnly(True)
        layout.addWidget(self.classification_report)
        self.classification_rows = []
        self.classification_basis = []
        self.pages.addWidget(page)

    def refresh_classification(self):
        # Pure classification logic; the original channel data is never changed.
        self.classification_basis = self.state.snapshot()
        self.classification_rows = build_classification_report(self.classification_basis)
        different = sum(r['Mevcut kategori'] != r['Önerilen kategori'] for r in self.classification_rows)
        self.classification_summary.setText(
            f'{len(self.classification_rows)} kanal incelendi · {different} farklı kategori önerisi')
        self.classification_report.setPlainText('\n'.join(
            f"{i}. {r['Kanal']} | {r['Mevcut kategori']} → {r['Önerilen kategori']} "
            f"({r['Eşleşme nedeni']}; {r['Güven düzeyi']})"
            for i, r in enumerate(self.classification_rows[:1000], 1)) +
            ('\n\nİlk 1000 kayıt gösteriliyor; CSV tüm kayıtları içerir.'
             if len(self.classification_rows) > 1000 else ''))

    def apply_classification(self):
        """Never silently overwrite manually chosen groups."""
        if not self.classification_rows:
            QMessageBox.information(self, 'Sınıflandırma',
                'Önce önerileri hesaplayın ve raporu inceleyin.')
            return
        if self.state.snapshot() != self.classification_basis:
            QMessageBox.warning(self, 'Rapor güncel değil',
                'Kanal bilgileri değişmiş; sınıflandırma raporunu yenileyin.')
            return
        include_uncertain = self.classification_confidence.currentIndex() == 1
        try:
            proposed, changed, skipped = classification_proposal(
                self.state.snapshot(), self.classification_rows,
                include_uncertain=include_uncertain)
        except ValueError as exc:
            QMessageBox.warning(self, 'Rapor güncel değil', str(exc))
            return
        if not changed:
            QMessageBox.information(self, 'Sınıflandırma',
                f'Uygulanabilecek değişiklik yok. İnceleme gerektiren: {skipped}.')
            return
        message = (f'{changed} kanalın kategorisi değişecek. '
                   f'{skipped} belirsiz öneri atlanacak.\n\n'
                   'Bu işlem geri alınabilir. Devam edilsin mi?')
        if include_uncertain:
            message = ('DİKKAT: Doğrulanmamış öneriler de uygulanacak.\n\n' + message)
        answer = QMessageBox.question(self, 'Sınıflandırma önerilerini uygula',
            message, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        if self.state.apply_proposal(proposed, label=f'{changed} kanal sınıflandırıldı'):
            self.model.refresh()
            self.refresh_classification()
            self.status.showMessage(f'{changed} kanal sınıflandırıldı · Ctrl+Z ile geri alınabilir', 9000)

    def open_classification(self):
        self.nav.setCurrentRow(5)
        self.refresh_classification()

    def export_classification(self):
        if not self.classification_rows:
            self.refresh_classification()
        if not self.classification_rows:
            QMessageBox.information(self, 'Sınıflandırma', 'Raporlanacak kanal bulunamadı.')
            return
        path, _ = QFileDialog.getSaveFileName(self, 'Sınıflandırma raporunu kaydet',
            'zapsnap-siniflandirma.csv', 'CSV (*.csv)')
        if not path:
            return
        try:
            ensure_distinct_export_target(path, self.source_path).write_text(classification_csv(self.classification_rows), encoding='utf-8-sig')
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, 'Rapor kaydedilemedi', str(exc))

    def build_update_page(self):
        page, layout = self._page('Güncellemeler',
            'Yalnızca güvenilir GitHub sürümleri kontrol edilir; indirmeler imza ve bütünlük doğrulamasından geçer.')
        layout.addWidget(QLabel(f'Mevcut sürüm: {CONFIG["version"]}'))
        self.update_summary = QLabel('Güncelleme kontrolü henüz yapılmadı.')
        layout.addWidget(self.update_summary)
        buttons = QHBoxLayout()
        self.check_update_button = QPushButton('Güncellemeleri kontrol et')
        self.check_update_button.clicked.connect(self.check_updates)
        buttons.addWidget(self.check_update_button)
        self.install_update_button = QPushButton('Doğrula ve güncellemeyi hazırla')
        self.install_update_button.clicked.connect(self.prepare_update)
        self.install_update_button.setEnabled(False)
        buttons.addWidget(self.install_update_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        self.update_progress = QProgressBar()
        self.update_progress.setRange(0, 0)
        self.update_progress.hide()
        layout.addWidget(self.update_progress)
        layout.addWidget(QLabel(
            'Güncelleme kurulumu yalnızca açık onaydan sonra hazırlanır.\n'
            'Cihaz kanal dosyaları, oturum yedekleri ve kişisel veriler güncelleme kontrolünde değiştirilmez.'))
        layout.addStretch()
        self.pages.addWidget(page)

    def _start_update_worker(self, kind, item=None):
        if self.update_busy:
            return
        self.update_busy = True
        self.check_update_button.setEnabled(False)
        self.install_update_button.setEnabled(False)
        self.update_progress.show()
        self.update_summary.setText('Güncelleme aranıyor…' if kind == 'check'
                                    else 'İndiriliyor ve imza doğrulanıyor…')
        worker = UpdateWorker(kind, item)
        worker.signals.finished.connect(self._update_finished)
        worker.signals.failed.connect(self._update_failed)
        self.update_pool.start(worker)

    def check_updates(self):
        self.update_item = None
        self._start_update_worker('check')

    def prepare_update(self):
        if not self.update_item:
            return
        if QMessageBox.question(self, 'Güncelleme hazırlığı',
            f'{self.update_item["version"]} sürümü indirilsin ve doğrulansın mı?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        self._start_update_worker('prepare', self.update_item)

    @Slot(str, object)
    def _update_finished(self, kind, result):
        self.update_busy = False
        self.update_progress.hide()
        self.check_update_button.setEnabled(True)
        if kind == 'check':
            self.update_item = result
            self.install_update_button.setEnabled(bool(result))
            self.update_summary.setText(
                f'Yeni sürüm: {result["version"]}' if result else 'Yeni sürüm bulunamadı.')
        else:
            self.prepared_update = result
            self.update_summary.setText('İmzalı kurulum doğrulandı ve hazırlandı.')
            if QMessageBox.question(self, 'Güncellemeyi başlat',
                'Doğrulanmış kurulum hazır. Çalışma kopyası kaydedildikten sonra uygulama kapatılıp kurulum başlatılsın mı?',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
                if self.close():
                    # This is a deliberate, post-close handoff; never spawn on failed close.
                    release_updater.launch_prepared(result)

    @Slot(str, str)
    def _update_failed(self, kind, message):
        self.update_busy = False
        self.update_progress.hide()
        self.check_update_button.setEnabled(True)
        self.install_update_button.setEnabled(bool(self.update_item))
        self.update_summary.setText('Güncelleme işlemi başarısız oldu.')
        QMessageBox.warning(self, 'Güncelleme', message)

    def build_recovery_page(self):
        page, layout = self._page('Kurtarma', 'Qt çalışma kopyası ve geri/ileri alma adımları yerel olarak saklanır; özgün dosyaya yazılmaz.')
        self.recovery_status = QLabel('Kaydedilmemiş düzenlemeler otomatik korunur.')
        self.recovery_status.setWordWrap(True)
        self.recovery_status.setObjectName('sectionHint')
        layout.addWidget(self.recovery_status)
        for label, fn in [('Qt kurtarma kaydını yükle', self.restore_session),
                          ('Eski uygulama kurtarma kaydını aç', self.restore_legacy_session),
                          ('Qt kurtarma kaydını sil', self.delete_session)]:
            btn = QPushButton(label)
            if 'sil' in label.lower():
                btn.setProperty('role', 'danger')
            btn.clicked.connect(fn)
            layout.addWidget(btn)
        layout.addStretch()
        self.pages.addWidget(page)

    def clear_owned_recovery(self):
        try:
            if self.recovery.clear_owned():
                self.recovery_status.setText('Bu çalışmanın kurtarma kaydı temizlendi.')
        except (OSError, ValueError) as exc:
            self.recovery_status.setText('Kurtarma kaydı temizlenemedi: ' + str(exc))

    def save_recovery_if_needed(self):
        if self.recovery_suspended:
            return
        if not self.state.dirty:
            self.clear_owned_recovery()
            return
        try:
            truncated = self.recovery.save(self.state, self.source_path)
            self.recovery_status.setText(
                'Kanallar korundu; boyut sınırı nedeniyle geçmişin bir bölümü saklandı.'
                if truncated else 'Kanallar ve geri/ileri alma adımları korundu.')
        except (OSError, ValueError, TypeError) as exc:
            self.recovery_status.setText('Kurtarma kaydı yazılamadı: ' + str(exc))
            self.status.showMessage('Dikkat: Oturum kurtarma kaydı yazılamadı.', 7000)

    def offer_recovery(self):
        try:
            record, token = self.recovery.load()
        except (OSError, ValueError, TypeError) as exc:
            self.recovery_status.setText('Kurtarma kaydı okunamadı: ' + str(exc))
            return
        if record is not None and QMessageBox.question(self, 'Oturum kurtarma',
                f'{len(record["channels"])} kanallı çalışma kopyası bulundu. Geri yüklensin mi?',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self._use_recovery_record(record, token)

    def _use_recovery_record(self, record, token=None):
        channels = [Channel(**row) for row in record['channels']]
        def steps(key):
            return [(step['label'], [Channel(**row) for row in step['channels']])
                    for step in record.get(key, [])]
        self.recovery_suspended = True
        try:
            self.state.restore(channels, undo=steps('undo'), redo=steps('redo'))
            self.source_path = record.get('source')
            if token is not None:
                self.recovery.adopt(token)
            self.model.refresh()
            self.refresh_favorites()
            self.nav.setCurrentRow(1)
        finally:
            self.recovery_suspended = False
        if token is None:
            self.save_recovery_if_needed()
        else:
            self.recovery_status.setText('Çalışma kopyası geri yüklendi.' +
                (' Kurtarma geçmişi boyut sınırına göre kısaltılmıştı.'
                 if record.get('history_truncated') else ''))

    def restore_session(self):
        if not self.approve_discard():
            return
        try:
            record, token = self.recovery.load()
            if record is not None:
                self._use_recovery_record(record, token)
            else:
                QMessageBox.information(self, 'Kurtarma', 'Qt kurtarma kaydı bulunamadı.')
        except (OSError, ValueError, TypeError) as exc:
            QMessageBox.warning(self, 'Kurtarma', str(exc))

    def restore_legacy_session(self):
        if not self.approve_discard():
            return
        try:
            record = load_legacy_session()
            if record is None:
                QMessageBox.information(self, 'Kurtarma', 'Eski kurtarma kaydı bulunamadı.')
                return
            if QMessageBox.question(self, 'Eski kurtarma',
                    'Yalnız kanal listesi aktarılır. Eski kayıt ve tercihler değiştirilmez.',
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
                self._use_recovery_record(record)
        except (OSError, ValueError, TypeError) as exc:
            QMessageBox.warning(self, 'Kurtarma', str(exc))

    def delete_session(self):
        try:
            token = self.recovery.deletion_token()
            if token is None:
                QMessageBox.information(self, 'Kurtarma', 'Qt kurtarma kaydı bulunamadı.')
                return
            if QMessageBox.question(self, 'Kurtarma kaydını sil', 'Yalnız yerel Qt kurtarma kaydı silinsin?',
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
                self.recovery.delete_confirmed(token)
                self.recovery_status.setText('Qt kurtarma kaydı silindi.')
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, 'Kurtarma', str(exc))

    def build_history_page(self):
        """Reversible editing timeline; unsaved history may be crash-recovered."""
        page, layout = self._page('İşlem Geçmişi',
            'Geri alınabilir düzenlemeler. Kaydedilmemiş çalışma kurtarılırken sığan işlem adımları da yüklenir.')
        self.history_summary = QLabel('')
        layout.addWidget(self.history_summary)
        actions = QHBoxLayout()
        self.history_undo_button = QPushButton('Geri Al (Ctrl+Z)')
        self.history_redo_button = QPushButton('İleri Al (Ctrl+Y)')
        for button, fn in ((self.history_undo_button, self.undo),
                           (self.history_redo_button, self.redo)):
            button.clicked.connect(fn)
            actions.addWidget(button)
        actions.addStretch()
        layout.addLayout(actions)
        self.history_details = QTextEdit()
        self.history_details.setReadOnly(True)
        layout.addWidget(self.history_details)
        self.pages.addWidget(page)
        self.refresh_history()

    def refresh_history(self):
        if not hasattr(self, 'history_summary'):
            return
        undo_count = len(self.state._past)
        redo_count = len(self.state._future)
        self.history_summary.setText(
            f'{undo_count} geri alınabilir adım · {redo_count} ileri alınabilir adım · '
            f'en fazla {self.state.history_limit} adım saklanır')
        self.history_undo_button.setEnabled(bool(undo_count))
        self.history_redo_button.setEnabled(bool(redo_count))
        self.history_details.setPlainText(
            'GERİ ALINABİLİR (en son işlem üstte)\n' +
            ('\n'.join(f'  {i}. {label}' for i, label in
                       enumerate(self.state.undo_labels, 1)) or '  İşlem yok') +
            '\n\nİLERİ ALINABİLİR\n' +
            ('\n'.join(f'  {i}. {label}' for i, label in
                       enumerate(self.state.redo_labels, 1)) or '  İşlem yok') +
            f'\n\nKanal sayısı: {len(self.state.channels)}'
            f'\nKaydedilmemiş değişiklik: {"Evet" if self.state.dirty else "Hayır"}'
            '\n\nKurtarma kaydı boyut sınırına tabidir; cihaz dosyaları değiştirilmez.')

    def apply_display_preferences(self):
        """Apply Qt-only display settings, without touching legacy settings."""
        if not hasattr(self, 'table'):
            return
        density = self.settings.value('table_density', 'normal')
        if density not in ('compact', 'normal', 'comfortable'):
            density = 'normal'
        height = {'compact': 25, 'normal': 32, 'comfortable': 40}[density]
        self.table.verticalHeader().setDefaultSectionSize(height)
        self.table.verticalHeader().setMinimumSectionSize(18)
        sizes = {'compact': 9, 'normal': 10, 'comfortable': 11}
        font = self.table.font()
        font.setPointSize(sizes[density])
        self.table.setFont(font)
        show_url = self.settings.value('show_url_column', True, type=bool)
        self.table.setColumnHidden(2, not show_url)
        if hasattr(self, 'density_picker'):
            self.density_picker.blockSignals(True)
            self.density_picker.setCurrentIndex(['compact', 'normal', 'comfortable'].index(density))
            self.density_picker.blockSignals(False)
        if hasattr(self, 'url_checkbox'):
            self.url_checkbox.blockSignals(True)
            self.url_checkbox.setChecked(show_url)
            self.url_checkbox.blockSignals(False)

    def change_density(self, index):
        if index < 0:
            return
        self.settings.setValue('table_density', ('compact', 'normal', 'comfortable')[index])
        self.apply_display_preferences()

    def change_url_visibility(self, enabled):
        self.settings.setValue('show_url_column', enabled)
        self.apply_display_preferences()

    def build_settings_page(self):
        page, layout = self._page('Ayarlar', 'Qt arayüzüne özgü tercihler; eski Tkinter ayar dosyalarını değiştirmez.')
        group = QGroupBox('Görünüm')
        form = QFormLayout(group)
        self.settings_theme = QComboBox()
        self.settings_theme.addItems(['Koyu', 'Açık'])
        self.settings_theme.setCurrentIndex(0 if self.settings.value('theme', 'dark') == 'dark' else 1)
        self.settings_theme.currentIndexChanged.connect(lambda i: self.set_theme('dark' if i == 0 else 'light'))
        form.addRow('Tema:', self.settings_theme)
        self.density_picker = QComboBox()
        self.density_picker.addItems(['Kompakt', 'Normal', 'Rahat'])
        form.addRow('Kanal tablosu yoğunluğu:', self.density_picker)
        self.density_picker.currentIndexChanged.connect(self.change_density)
        self.url_checkbox = QCheckBox('Yayın adresi sütununu göster')
        form.addRow('Sütunlar:', self.url_checkbox)
        self.url_checkbox.toggled.connect(self.change_url_visibility)
        self.apply_display_preferences()
        layout.addWidget(group)
        catalog_group = QGroupBox('Uydu kataloğu güncellemeleri')
        cf = QFormLayout(catalog_group)
        self.catalog_url_input = QLineEdit(str(self.settings.value('catalog_feed_url', '') or ''))
        self.catalog_url_input.setPlaceholderText('https://raw.githubusercontent.com/mburakharput/.../catalog.json')
        self.catalog_url_input.setClearButtonEnabled(True)
        cf.addRow('JSON veri adresi:', self.catalog_url_input)
        self.catalog_url_input.editingFinished.connect(self.save_catalog_settings)
        self.catalog_auto_checkbox = QCheckBox('Kaynak tanımlandıysa 24 saatte bir kontrol et')
        self.catalog_auto_checkbox.setChecked(self.settings.value('catalog_auto_update', False, type=bool))
        self.catalog_auto_checkbox.toggled.connect(self.save_catalog_settings)
        cf.addRow('Güncelleme:', self.catalog_auto_checkbox)
        catalog_info = QLabel('Yalnızca proje hesabından HTTPS JSON verisi; veri dosyası sürüm ve alan denetiminden geçer. '
            'Dünya uydu verilerinin tamamını kapsadığı varsayılmaz.')
        catalog_info.setWordWrap(True)
        cf.addRow(catalog_info)
        layout.addWidget(catalog_group)
        layout.addWidget(QLabel('Kaydetme: M3U / CSV / JSON · Özgün cihaz dosyalarına geri yazma devre dışı.'))
        layout.addStretch()
        self.pages.addWidget(page)

    def save_catalog_settings(self):
        from src.satellites.catalog import validate_feed_url
        url = self.catalog_url_input.text().strip()
        if url:
            try:
                validate_feed_url(url)
            except CatalogError as exc:
                self.catalog_auto_checkbox.blockSignals(True)
                self.catalog_auto_checkbox.setChecked(False)
                self.catalog_auto_checkbox.blockSignals(False)
                QMessageBox.warning(self, 'Veri adresi geçersiz', str(exc))
                return
        self.settings.setValue('catalog_feed_url', url)
        self.settings.setValue('catalog_auto_update',
                               self.catalog_auto_checkbox.isChecked() and bool(url))

    def _drop_candidates(self, mime):
        if not mime.hasUrls():
            return None
        urls = mime.urls()
        # Never treat remote URLs or mixed remote/local drags as local files.
        if not urls or any(not url.isLocalFile() for url in urls):
            return None
        return [url.toLocalFile() for url in urls]

    def dragEnterEvent(self, event):
        paths = self._drop_candidates(event.mimeData())
        if paths and len(paths) == 1 and Path(paths[0]).is_file():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        paths = self._drop_candidates(event.mimeData())
        if paths is None:
            event.ignore()
            return
        try:
            selected = select_drop_file(paths)
        except ValueError as exc:
            QMessageBox.information(self, 'Dosya sürükle-bırak', str(exc))
            event.ignore()
            return
        # open_path enforces the existing unsaved-changes confirmation and
        # validates device formats before updating the recent-file history.
        self.open_path(selected)
        event.acceptProposedAction()

    def eventFilter(self, source, event):
        if hasattr(self, 'table') and source is self.table.viewport():
            if event.type() == QEvent.Type.DragEnter:
                self.dragEnterEvent(event)
                return True
            if event.type() == QEvent.Type.DragMove:
                paths = self._drop_candidates(event.mimeData())
                if paths and len(paths) == 1 and Path(paths[0]).is_file():
                    event.acceptProposedAction()
                else:
                    event.ignore()
                return True
            if event.type() == QEvent.Type.Drop:
                self.dropEvent(event)
                return True
        return super().eventFilter(source, event)

    def closeEvent(self, event):
        if self.device_worker is not None:
            self.statusBar().showMessage('Dosya incelemesinin tamamlanmasını bekleyin.', 5000)
            event.ignore()
            return
        if self.approve_discard():
            self.clear_owned_recovery()
            self.remember_table_layout()
            self.settings.setValue('window_geometry', self.saveGeometry())
            event.accept()
        else:
            event.ignore()


def main(argv=None):
    args = list(sys.argv if argv is None else argv)
    app = QApplication.instance() or QApplication(args)
    app.setApplicationName('ZapSnap')
    if '--smoke-test' in args:
        idx = args.index('--smoke-test')
        if idx + 1 >= len(args):
            raise SystemExit('--smoke-test için çıktı dosyası yolu gerekli.')
        report = Path(args[idx + 1])
        old_offer = ZapSnapWindow.offer_recovery
        ZapSnapWindow.offer_recovery = lambda self: None
        try:
            window = ZapSnapWindow()
            payload = {
                'version': CONFIG['version'],
                'channels': len(window.state.channels),
                'updater': hasattr(window, 'install_update_button'),
            }
            report.parent.mkdir(parents=True, exist_ok=True)
            report.write_text(json.dumps(payload), encoding='utf-8')
            window.close()
        finally:
            ZapSnapWindow.offer_recovery = old_offer
        return 0
    window = ZapSnapWindow()
    window.show()
    return app.exec()
