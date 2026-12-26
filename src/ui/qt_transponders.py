"""Read-only worldwide RF catalog, separate from the named TV/radio catalog."""
from PySide6.QtCore import Qt, QAbstractTableModel, QModelIndex, QSortFilterProxyModel, QObject, Signal, QRunnable, QThreadPool
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QTableView, QFileDialog, QHeaderView)
from src.satellites.transponders import (load_transponders, read_file, install_transponders,
                                        download_transponders)


class TransponderModel(QAbstractTableModel):
    headers = ('Uydu', 'Konum (0,1°)', 'Frekans (MHz)', 'Polarizasyon',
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
        if not index.isValid() or role != Qt.ItemDataRole.DisplayRole:
            return None
        r = self.rows[index.row()]
        return (r.satellite, r.position, r.frequency_khz/1000, r.polarization,
                r.symbol_rate/1000, r.system, r.fec_code, r.modulation_code)[index.column()]

    def replace(self, rows):
        self.beginResetModel()
        self.rows = rows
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
        self.resize(1000, 650)
        self.busy = False
        layout = QVBoxLayout(self)
        self.status = QLabel('Henüz transponder kataloğu yüklenmedi.')
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        hint = QLabel('Frekans ve yayın parametreleri • Kanal adı, şifreleme veya hizmet listesi değildir. Çevrimiçi kaynak: OpenPLi/tuxbox-xml.')
        hint.setWordWrap(True)
        layout.addWidget(hint)
        bar = QHBoxLayout()
        self.import_button = QPushButton('satellites.xml içe aktar')
        self.import_button.clicked.connect(self.import_xml)
        self.download = QPushButton('OpenPLi’den güncelle')
        self.download.clicked.connect(self.start_update)
        bar.addWidget(self.import_button)
        bar.addWidget(self.download)
        search = QLineEdit()
        search.setPlaceholderText('Uydu, konum, frekans veya sistem ara…')
        search.setClearButtonEnabled(True)
        bar.addWidget(search, 1)
        layout.addLayout(bar)
        self.model = TransponderModel(self)
        proxy = QSortFilterProxyModel(self)
        proxy.setSourceModel(self.model)
        proxy.setFilterKeyColumn(-1)
        proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        search.textChanged.connect(proxy.setFilterFixedString)
        table = QTableView()
        table.setModel(proxy)
        table.setSortingEnabled(True)
        table.setAlternatingRowColors(True)
        table.setShowGrid(False)
        table.verticalHeader().hide()
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        table.setColumnWidth(0, 240)
        layout.addWidget(table)
        close = QPushButton('Kapat')
        close.clicked.connect(self.reject)
        layout.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)
        try:
            self.show_result(load_transponders(), '')
        except FileNotFoundError:
            pass
        except Exception as exc:
            self.show_result(None, str(exc))

    def show_result(self, data, error):
        self.busy = False
        self.download.setEnabled(True)
        self.import_button.setEnabled(True)
        if error:
            self.status.setText('Katalog yüklenemedi; önceki kayıtlar korundu. ' + error)
            return
        self.model.replace(data.rows)
        count = len({(r.satellite, r.position) for r in data.rows})
        self.status.setText(f'{count} uydu/bant kaydı • {len(data.rows)} transponder • SHA-256: {data.checksum[:16]}…')

    def import_xml(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Enigma2 uydu kataloğu', '', 'XML (*.xml)')
        if path:
            try:
                self.show_result(install_transponders(read_file(path)), '')
            except Exception as exc:
                self.show_result(None, str(exc))

    def start_update(self):
        self.busy = True
        self.download.setEnabled(False)
        self.import_button.setEnabled(False)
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
