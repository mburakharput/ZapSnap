"""Local, read-only RF audit UI; results never affect an open channel list."""
from collections import Counter
from pathlib import Path
from PySide6.QtCore import Qt,QAbstractTableModel,QModelIndex
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QComboBox,
                               QTableView,QPushButton,QFileDialog,QMessageBox,QHeaderView,
                               QAbstractItemView)
from src.satellites.rf_audit import STATUS,audit_channels,orbit_label,stream_label,export_audit_csv


class AuditModel(QAbstractTableModel):
    headers=('No','Kanal','Yörünge','Frekans (MHz)','Sembol hızı (kSym/s)','Pol.','Durum','RF adayları')

    def __init__(self,parent=None):
        super().__init__(parent);self.rows=()

    def rowCount(self,parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self,parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.headers)

    def headerData(self,section,orientation,role=Qt.ItemDataRole.DisplayRole):
        if orientation==Qt.Orientation.Horizontal and role==Qt.ItemDataRole.DisplayRole:
            return self.headers[section]

    def data(self,index,role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or role != Qt.ItemDataRole.DisplayRole:
            return None
        r=self.rows[index.row()]
        # Limit visible details; CSV preserves every candidate.
        candidates=' | '.join(f'{t.frequency_khz/1000:g} {t.polarization} {t.symbol_rate/1000:g} {t.system} {stream_label(t)}'.strip()
                              for t in r.candidates[:5])
        if len(r.candidates)>5:candidates+=f' (+{len(r.candidates)-5})'
        return (r.index,r.name,orbit_label(r.orbit),'' if r.frequency_khz is None else r.frequency_khz/1000,
                '' if r.symbol_rate is None else r.symbol_rate/1000,r.polarization,STATUS[r.status],candidates)[index.column()]

    def replace(self,rows):
        self.beginResetModel();self.rows=tuple(rows);self.endResetModel()


class RfAuditDialog(QDialog):
    def __init__(self,channels,catalog,parent=None):
        super().__init__(parent)
        self.setWindowTitle('Açık kanal listesi — dünya RF denetimi')
        self.resize(1130,680)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(20,18,20,18)
        layout.setSpacing(10)
        self.rows=audit_channels(channels,catalog.rows)
        totals=Counter(r.status for r in self.rows)
        info=QLabel(' · '.join(f'{STATUS[key]}: {totals[key]}' for key in STATUS))
        info.setWordWrap(True);info.setTextFormat(Qt.TextFormat.PlainText);layout.addWidget(info)
        note=QLabel('Aday aralığı: ±2 MHz ve ±250 kSym/s. Eşleşme kanalın halen yayın yaptığını veya aynı hizmet olduğunu kanıtlamaz. Kanal listesi değiştirilmez.')
        note.setObjectName('muted')
        note.setWordWrap(True);layout.addWidget(note)
        bar=QHBoxLayout();bar.setSpacing(8)
        self.filter=QComboBox();self.filter.addItem('Tüm sonuçlar','')
        for key,label in STATUS.items():self.filter.addItem(label,key)
        self.filter.currentIndexChanged.connect(self.refresh)
        self.export=QPushButton('Görünen sonuçları CSV’ye aktar');self.export.setProperty('role','primary');self.export.clicked.connect(self.export_csv)
        self.count=QLabel();self.count.setObjectName('muted')
        bar.addWidget(self.filter);bar.addWidget(self.count);bar.addStretch();bar.addWidget(self.export);layout.addLayout(bar)
        self.model=AuditModel(self)
        table=QTableView(self);table.setModel(self.model);table.setAlternatingRowColors(True);table.setShowGrid(False)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.verticalHeader().hide();table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        table.setColumnWidth(1,180);table.setColumnWidth(6,190);table.setColumnWidth(7,250)
        layout.addWidget(table,1)
        close=QPushButton('Kapat');close.clicked.connect(self.reject);layout.addWidget(close,alignment=Qt.AlignmentFlag.AlignRight)
        self.refresh()

    def refresh(self):
        status=self.filter.currentData()
        self.model.replace(r for r in self.rows if not status or r.status==status)
        self.count.setText(f'{len(self.model.rows)} / {len(self.rows)}')
        self.export.setEnabled(bool(self.model.rows))

    def export_csv(self):
        name,_=QFileDialog.getSaveFileName(self,'RF raporu','zapsnap-rf-denetimi.csv','CSV (*.csv)')
        if not name:return
        path=Path(name)
        if path.suffix.lower()!='.csv':path=path.with_suffix('.csv')
        try:
            with path.open('x',encoding='utf-8-sig',newline='') as f:f.write(export_audit_csv(self.model.rows))
        except OSError as exc:
            QMessageBox.warning(self,'CSV kaydedilemedi',str(exc))
