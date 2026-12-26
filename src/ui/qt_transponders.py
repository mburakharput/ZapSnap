"""Read-only worldwide RF catalog, separate from named TV/radio services."""
import time
from pathlib import Path
from PySide6.QtCore import (Qt, QAbstractTableModel, QModelIndex, QSortFilterProxyModel,
                            QObject, Signal, QRunnable, QThreadPool, QTimer, QSettings)
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QTableView, QFileDialog, QHeaderView,
                               QComboBox, QCheckBox, QMessageBox, QAbstractItemView)
from src.satellites.transponders import (load_transponders, read_file, install_transponders,
                                        download_transponders, satellite_options, matching_rows,
                                        export_transponders_csv, check_due, SOURCE_LABELS)


class TransponderModel(QAbstractTableModel):
    headers = ('Uydu / bant', 'Konum kodu', 'Frekans (MHz)', 'Polarizasyon',
               'Sembol hızı (kSym/s)', 'Sistem', 'FEC kodu', 'Modülasyon kodu')

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = ()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.headers)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self.headers[section]

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or role not in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.UserRole):
            return None
        r = self.rows[index.row()]
        return (r.satellite, r.position, r.frequency_khz/1000, r.polarization,
                r.symbol_rate/1000, r.system, r.fec_code, r.modulation_code)[index.column()]

    def replace(self, rows):
        self.beginResetModel()
        self.rows = tuple(rows)
        self.endResetModel()


class Result(QObject):
    completed = Signal(object, str)


class Update(QRunnable):
    def __init__(self):
        super().__init__()
        self.result = Result()

    def run(self):
        try:
            value = download_transponders()
            self.result.completed.emit(value, '')
        except Exception as exc:
            self.result.completed.emit(None, str(exc))


class TransponderDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Dünya uydu transponder kataloğu')
        self.resize(1080, 680)
        self.busy = False
        self.catalog = None
        self.settings = QSettings('ZapSnap', 'ZapSnap-Qt')
        layout = QVBoxLayout(self)
        self.status = QLabel('Henüz transponder kataloğu yüklenmedi.')
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        hint = QLabel('Dünya RF verisi • TV/radyo kanal adı veya şifreleme listesi değildir. Çevrimiçi kaynak: OpenPLi/tuxbox-xml.')
        hint.setWordWrap(True)
        layout.addWidget(hint)
        bar = QHBoxLayout()
        self.import_button = QPushButton('XML içe aktar')
        self.import_button.clicked.connect(self.import_xml)
        self.download = QPushButton('OpenPLi’den güncelle')
        self.download.clicked.connect(self.start_update)
        self.export = QPushButton('Görünenleri CSV’ye aktar')
        self.export.clicked.connect(self.export_csv)
        self.export.setEnabled(False)
        self.auto = QCheckBox('Bu pencere açıkken 24 saatte bir kontrol et')
        self.auto.setChecked(self.settings.value('world_catalog_auto', False, type=bool))
        self.auto.toggled.connect(self.change_auto)
        for control in (self.import_button,self.download,self.export,self.auto):
            bar.addWidget(control)
        bar.addStretch()
        layout.addLayout(bar)
        filters = QHBoxLayout()
        self.satellite = QComboBox()
        self.satellite.setAccessibleName('Uydu ve bant filtresi')
        self.satellite.setMinimumWidth(225)
        self.satellite.addItem('Bütün uydu/bantlar', None)
        self.system = QComboBox()
        self.system.setAccessibleName('Yayın sistemi filtresi')
        for label, key in (('Bütün sistemler',''),('DVB-S','DVB-S'),('DVB-S2','DVB-S2'),('DVB-S2X','DVB-S2X')):
            self.system.addItem(label,key)
        self.polarization = QComboBox()
        self.polarization.setAccessibleName('Polarizasyon filtresi')
        self.polarization.addItem('Tüm polarizasyonlar','')
        for pol in ('H','V','L','R'):
            self.polarization.addItem(pol,pol)
        self.search = QLineEdit()
        self.search.setAccessibleName('Transponder ara')
        self.search.setPlaceholderText('Uydu, frekans, sembol hızı…')
        self.search.setClearButtonEnabled(True)
        reset = QPushButton('Temizle')
        reset.clicked.connect(self.reset_filters)
        for control in (self.satellite,self.system,self.polarization):
            filters.addWidget(control)
            control.currentIndexChanged.connect(self.refresh_filters)
        filters.addWidget(self.search,1)
        filters.addWidget(reset)
        layout.addLayout(filters)
        self.filter_timer = QTimer(self)
        self.filter_timer.setSingleShot(True)
        self.filter_timer.setInterval(150)
        self.filter_timer.timeout.connect(self.refresh_filters)
        self.search.textChanged.connect(lambda _: self.filter_timer.start())
        self.count = QLabel('0 transponder')
        layout.addWidget(self.count)
        self.model = TransponderModel(self)
        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSourceModel(self.model)
        self.proxy.setSortRole(Qt.ItemDataRole.UserRole)
        table = QTableView()
        table.setAccessibleName('Dünya uydu transponderleri')
        table.setModel(self.proxy)
        table.setSortingEnabled(True)
        table.setAlternatingRowColors(True)
        table.setShowGrid(False)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.verticalHeader().hide()
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        table.setColumnWidth(0, 245)
        layout.addWidget(table,1)
        note = QLabel('Konum kodu kaynak değeridir; bitişik kodlar bant ayrımını gösterebilir. CSV: kHz ve symbol/s.')
        note.setWordWrap(True)
        layout.addWidget(note)
        close = QPushButton('Kapat')
        close.clicked.connect(self.reject)
        layout.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)
        try:
            self.show_result(load_transponders(), '')
        except FileNotFoundError:
            pass
        except Exception as exc:
            self.show_result(None, str(exc))
        self.update_timer = QTimer(self)
        self.update_timer.setInterval(60*60*1000)
        self.update_timer.timeout.connect(self.maybe_update)
        self.update_timer.start()
        QTimer.singleShot(0,self.maybe_update)

    def refresh_filters(self):
        if not self.catalog:
            return
        satellite = self.satellite.currentData()
        if satellite is not None:
            satellite = tuple(satellite)
        self.model.replace(matching_rows(self.catalog.rows,satellite=satellite,
                           system=self.system.currentData(),polarization=self.polarization.currentData(),
                           search=self.search.text()))
        self.count.setText(f'{len(self.model.rows):,} / {len(self.catalog.rows):,} transponder'.replace(',','.'))
        self.export.setEnabled(bool(self.model.rows) and not self.busy)

    def reset_filters(self):
        for widget in (self.satellite,self.system,self.polarization):
            widget.blockSignals(True)
            widget.setCurrentIndex(0)
            widget.blockSignals(False)
        self.search.clear()
        self.filter_timer.stop()
        self.refresh_filters()

    def show_result(self, data, error):
        self.busy = False
        self.download.setEnabled(True)
        self.import_button.setEnabled(True)
        if error:
            self.status.setText('Katalog yüklenemedi; önceki kayıtlar korundu. ' + error)
            self.export.setEnabled(bool(self.model.rows))
            return
        self.catalog = data
        current = self.satellite.currentData()
        self.satellite.blockSignals(True)
        self.satellite.clear()
        self.satellite.addItem('Bütün uydu/bantlar',None)
        for label,position in satellite_options(data.rows):
            self.satellite.addItem(f'{label} ({position})',(label,position))
        index = self.satellite.findData(current)
        self.satellite.setCurrentIndex(max(0,index))
        self.satellite.blockSignals(False)
        count = len(satellite_options(data.rows))
        source_date = data.declared_date.replace('T',' ') if data.declared_date else 'Belirtilmemiş'
        checked = data.checked_at.replace('T',' ') if data.checked_at else 'Bilinmiyor'
        self.status.setText(f'{count} uydu/bant • {len(data.rows)} transponder • {SOURCE_LABELS[data.source]}\n'
                            f'XML üretim tarihi (kaynak beyanı, saat dilimi belirtilmemiş): {source_date} • '
                            f'Yerel son kayıt/kontrol: {checked} • SHA-256: {data.checksum[:16]}…')
        self.refresh_filters()

    def import_xml(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Enigma2 uydu kataloğu', '', 'XML (*.xml)')
        if path:
            try:
                self.show_result(install_transponders(read_file(path)), '')
            except Exception as exc:
                self.show_result(None, str(exc))

    def export_csv(self):
        self.filter_timer.stop()
        self.refresh_filters()
        if not self.model.rows:
            return
        name,_ = QFileDialog.getSaveFileName(self,'Görünen transponderleri dışa aktar','transponderler.csv','CSV (*.csv)')
        if not name:
            return
        path = Path(name)
        if path.suffix.lower() != '.csv':
            path = path.with_suffix('.csv')
        rows = (self.model.rows[self.proxy.mapToSource(self.proxy.index(i,0)).row()]
                for i in range(self.proxy.rowCount()))
        try:
            payload = export_transponders_csv(rows)
            # Never overwrite an existing device backup or source file.
            with path.open('x', encoding='utf-8-sig', newline='') as out:
                out.write(payload)
            QMessageBox.information(self,'CSV dışa aktarma','Görünen transponderler kaydedildi.')
        except FileExistsError:
            QMessageBox.warning(self,'CSV dışa aktarma','Dosya zaten var. Farklı bir dosya adı seçin.')
        except OSError as exc:
            QMessageBox.warning(self,'CSV dışa aktarma',str(exc))

    def change_auto(self, enabled):
        self.settings.setValue('world_catalog_auto', enabled)
        if enabled:
            self.maybe_update()

    def maybe_update(self):
        if self.auto.isChecked() and not self.busy and check_due(
                self.settings.value('world_catalog_last_attempt',None), int(time.time())):
            self.start_update()

    def start_update(self):
        if self.busy:
            return
        self.settings.setValue('world_catalog_last_attempt',int(time.time()))
        self.busy = True
        self.download.setEnabled(False)
        self.import_button.setEnabled(False)
        self.export.setEnabled(False)
        self.status.setText('Katalog indiriliyor ve doğrulanıyor…')
        self.worker = Update()
        self.worker.result.completed.connect(self.show_result)
        QThreadPool.globalInstance().start(self.worker)

    def reject(self):
        if not self.busy:
            super().reject()

    def closeEvent(self, event):
        if self.busy:
            event.ignore()
        else:
            super().closeEvent(event)
