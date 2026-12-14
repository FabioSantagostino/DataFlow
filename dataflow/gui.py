import sys
from numbers import Number
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtWidgets import QListWidgetItem, QStyle
from .core import column_kind
from datetime import datetime
import pandas as pd
from PySide6.QtGui import QColor, QIcon, QPixmap, QPainter, QPen
from PySide6.QtCore import QRectF
from PySide6.QtWidgets import QHeaderView, QScrollArea, QFormLayout, QDialog, QDialogButtonBox, QLineEdit
from pathlib import Path
from PySide6.QtCore import Qt, QAbstractTableModel, QModelIndex, QThread, Signal
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QTableView,QFileDialog,QInputDialog,QMessageBox,QTextEdit,QComboBox,QCheckBox,QListWidget,QAbstractItemView,QSplitter,QFrame)
from .io import load, sheets, export
from .core import merge, transform, statistics
from .history import History

class Model(QAbstractTableModel):
    def __init__(self,df): super().__init__(); self.df=df; self.kinds=[column_kind(df[c]) for c in df.columns]
    def rowCount(self,parent=QModelIndex()): return 0 if parent.isValid() else min(len(self.df),1000)
    def columnCount(self,parent=QModelIndex()): return 0 if parent.isValid() else len(self.df.columns)
    def data(self,index,role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid(): return None
        x=self.df.iat[index.row(),index.column()]
        blank=pd.isna(x) or (isinstance(x,str) and not x.strip())
        if role==Qt.ItemDataRole.DisplayRole: return '—' if blank else str(x)
        if role==Qt.ItemDataRole.TextAlignmentRole and isinstance(x,Number) and not isinstance(x,bool): return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if blank and role==Qt.ItemDataRole.ForegroundRole: return QColor('#e9b86b')
        if blank and role==Qt.ItemDataRole.BackgroundRole: return QColor('#392f23')
        if blank and role==Qt.ItemDataRole.ToolTipRole: return 'Missing value'
    def headerData(self,section,orientation,role=Qt.ItemDataRole.DisplayRole):
        if role==Qt.ItemDataRole.DisplayRole: return f'{self.df.columns[section]} · {self.kinds[section]}' if orientation==Qt.Orientation.Horizontal else str(section+1)
        if role==Qt.ItemDataRole.ToolTipRole and orientation==Qt.Orientation.Horizontal: return f'{self.df.columns[section]} — {self.kinds[section]}'

class Worker(QThread):
    result=Signal(object); error=Signal(str)
    def __init__(self,fn): super().__init__(); self.fn=fn
    def run(self):
        try: self.result.emit(self.fn())
        except Exception as e: self.error.emit(str(e))

class Window(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle('DataFlow | Workspace'); self.resize(1250,800); self.setMinimumSize(780,520); self.df=None; self.original=None; self.paths=set(); self.worker=None; self.history=History(); self.setAcceptDrops(True)
        self.setWindowIcon(app_icon())
        root=QWidget(); self.setCentralWidget(root); layout=QHBoxLayout(root); layout.setContentsMargins(0,0,0,0); layout.setSpacing(0)
        side=QFrame(); side.setObjectName('panel'); side.setFixedWidth(238); sl=QVBoxLayout(side); sl.setContentsMargins(18,20,18,16); sl.setSpacing(7)
        brand_row=QHBoxLayout(); logo=QLabel(); logo.setPixmap(app_icon().pixmap(32,32)); brand_row.addWidget(logo); brand=QLabel('DataFlow'); brand.setObjectName('brand'); brand_row.addWidget(brand); brand_row.addStretch(); sl.addLayout(brand_row)
        caption=QLabel('OFFLINE DATA WORKSPACE'); caption.setObjectName('muted'); sl.addWidget(caption); sl.addSpacing(15)
        self.button(sl,'＋  Import files',self.import_files,True)
        self.mode=QComboBox(); self.mode.addItems(['Strict columns','Union of columns']); sl.addWidget(self.mode); self.source=QCheckBox('Track source file'); sl.addWidget(self.source)
        scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.Shape.NoFrame); scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); sl.addWidget(scroll,1)
        tools=QWidget(); tools.setObjectName('tools'); tl=QVBoxLayout(tools); tl.setContentsMargins(0,8,2,4); tl.setSpacing(5); scroll.setWidget(tools)
        self.actions=[]
        for group,ops in [('CLEAN DATA',[('Trim whitespace','trim'),('Remove empty rows','empty'),('Remove duplicates','duplicates'),('Missing values','missing')]),('TRANSFORM',[('Convert column type','convert'),('Rename column','rename'),('Drop columns','drop'),('Keep columns','keep'),('Sort rows','sort'),('Filter rows','filter')])]:
            label=QLabel(group); label.setObjectName('muted'); tl.addWidget(label)
            for title,op in ops: self.actions.append(self.button(tl,title,lambda checked=False,o=op:self.operation(o), icon=op))
            tl.addSpacing(10)
        tl.addStretch(); self.actions.append(self.button(sl,'Reset dataset',self.reset)); self.actions.append(self.button(sl,'Export dataset  →',self.save,True)); layout.addWidget(side)
        body=QWidget(); layout.addWidget(body,1); main=QVBoxLayout(body); main.setContentsMargins(26,22,26,18); main.setSpacing(14)
        top=QHBoxLayout(); heading=QVBoxLayout(); title=QLabel('Data overview'); title.setObjectName('title'); heading.addWidget(title); self.subtitle=QLabel('Import, clean and export your data.'); self.subtitle.setObjectName('muted'); heading.addWidget(self.subtitle); top.addLayout(heading,1)
        self.undo_button=self.button(top,'↶  Undo',self.undo); self.redo_button=self.button(top,'↷  Redo',self.redo); main.addLayout(top)
        cards=QHBoxLayout(); cards.setSpacing(9); self.cards=[]
        for name in ['ROWS','COLUMNS','MISSING CELLS','DUPLICATES','SOURCE FILES']:
            card=QFrame(); card.setObjectName('card'); cl=QVBoxLayout(card); cl.setContentsMargins(12,10,12,10); label=QLabel(name); label.setObjectName('muted'); value=QLabel('—'); value.setObjectName('metric'); cl.addWidget(label); cl.addWidget(value); cards.addWidget(card,1); self.cards.append(value)
        main.addLayout(cards)
        self.empty=QFrame(); self.empty.setObjectName('empty'); el=QVBoxLayout(self.empty); el.addStretch(); icon=QLabel('⇩'); icon.setObjectName('emptyIcon'); icon.setAlignment(Qt.AlignmentFlag.AlignCenter); el.addWidget(icon); welcome=QLabel('Bring your data together'); welcome.setObjectName('welcome'); welcome.setAlignment(Qt.AlignmentFlag.AlignCenter); el.addWidget(welcome); hint=QLabel('Drop CSV or Excel files here, or browse to get started.'); hint.setWordWrap(True); hint.setAlignment(Qt.AlignmentFlag.AlignCenter); el.addWidget(hint); browse=QPushButton('Browse files'); browse.setObjectName('primary'); browse.clicked.connect(self.import_files); el.addWidget(browse,0,Qt.AlignmentFlag.AlignHCenter); el.addStretch(); self.preview=QWidget(); preview_layout=QVBoxLayout(self.preview); preview_layout.setContentsMargins(0,0,0,0); preview_layout.addWidget(self.empty,1)
        self.table=QTableView(); self.table.setAlternatingRowColors(True); self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers); self.table.verticalHeader().setDefaultSectionSize(32); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive); self.table.horizontalHeader().setMinimumSectionSize(80); self.table.hide(); preview_layout.addWidget(self.table,1)
        report_title=QLabel('Activity history'); report_title.setObjectName('sectionTitle'); report_panel=QWidget(); report_layout=QVBoxLayout(report_panel); report_layout.setContentsMargins(0,0,0,0); report_layout.addWidget(report_title); self.report=QListWidget(); self.report.setWordWrap(True); report_layout.addWidget(self.report); splitter=QSplitter(Qt.Orientation.Vertical); splitter.addWidget(self.preview); splitter.addWidget(report_panel); splitter.setChildrenCollapsible(False); splitter.setStretchFactor(0,3); splitter.setStretchFactor(1,1); splitter.setSizes([450,150]); main.addWidget(splitter,1); self.report.addItem('Operations will appear here after you import a dataset.'); self.statusBar().showMessage('Ready  •  Offline workspace'); self.update_actions()
        self.shortcuts=[]
        for key,fn in [('Ctrl+O',self.import_files),('Ctrl+Z',self.undo),('Ctrl+Y',self.redo),('Ctrl+Shift+Z',self.redo)]:
            shortcut=QShortcut(QKeySequence(key),self); shortcut.activated.connect(lambda f=fn: f() if self.worker is None else None); self.shortcuts.append(shortcut)
    def log(self,message,error=False):
        item=QListWidgetItem(f'{datetime.now():%H:%M:%S}   {"!" if error else "✓"}   {message}'); item.setForeground(QColor('#f2ad92' if error else '#d9e7e5')); self.report.addItem(item); self.report.scrollToBottom()
    def update_actions(self):
        for b in self.actions: b.setEnabled(self.df is not None)
        self.undo_button.setEnabled(bool(self.history.past)); self.redo_button.setEnabled(bool(self.history.future))
    def undo(self):
        if self.df is not None and self.history.past:
            self.df=self.history.undo(self.df); self.log('Undid last transformation.'); self.refresh()
    def redo(self):
        if self.df is not None and self.history.future:
            self.df=self.history.redo(self.df); self.log('Restored next transformation.'); self.refresh()
    def dragEnterEvent(self,event):
        if self.worker is None and event.mimeData().hasUrls() and all(u.isLocalFile() and Path(u.toLocalFile()).suffix.lower() in ('.csv','.xlsx') for u in event.mimeData().urls()): event.acceptProposedAction()
    def dropEvent(self,event):
        if self.worker is not None: return
        self.import_paths([u.toLocalFile() for u in event.mimeData().urls()]); event.acceptProposedAction()
    def button(self,layout,title,fn,primary=False,icon=None):
        b=QPushButton(title); b.clicked.connect(fn); layout.addWidget(b); b.setObjectName('primary' if primary else 'action');
        if icon: b.setIcon(operation_icon(icon))
        return b
    def task(self,fn,done):
        if self.worker is not None: return
        self.centralWidget().setEnabled(False); self.statusBar().showMessage('Working…'); self.worker=Worker(fn); self.worker.result.connect(done); self.worker.error.connect(self.show_error); self.worker.finished.connect(self.finished); self.worker.start()
    def show_error(self,e): self.log(e,True); QMessageBox.critical(self,'Operation failed',e)
    def finished(self): self.worker.deleteLater(); self.worker=None; self.centralWidget().setEnabled(True); self.statusBar().showMessage('Ready'); self.update_actions()
    def refresh(self):
        self.empty.hide(); self.table.show(); self.model=Model(self.df); self.table.setModel(self.model); self.table.resizeColumnsToContents();
        for col in range(self.model.columnCount()): self.table.setColumnWidth(col,min(360,max(120,self.table.columnWidth(col))))
        self.table.horizontalHeader().setStretchLastSection(True); self.subtitle.setText(f'Previewing {min(len(self.df),1000):,} of {len(self.df):,} rows  •  Original files protected');
        for i,(card,value) in enumerate(zip(self.cards,(*statistics(self.df),len(self.paths)))):
            card.setText(f'{value:,}'); card.setStyleSheet('color: #f0b76b' if i in (2,3) and value else 'color: #89dfbc')
        self.update_actions()
    def import_files(self):
        files,_=QFileDialog.getOpenFileNames(self,'Import datasets','','Data files (*.csv *.xlsx)'); self.import_paths(files)
    def import_paths(self,files):
        selections=[]
        if not files:return
        if self.df is not None and QMessageBox.question(self,'Replace workspace?','Importing replaces the current workspace. Continue?')!=QMessageBox.StandardButton.Yes:return
        try:
            for f in files:
                sheet=0
                if Path(f).suffix.lower()=='.xlsx':
                    names=sheets(f)
                    if len(names)==1: sheet=names[0]
                    else:
                        sheet,ok=QInputDialog.getItem(self,'Worksheet',Path(f).name,names,0,False)
                        if not ok:return
                selections.append((f,sheet))
        except Exception as e: QMessageBox.critical(self,'Import failed',str(e)); return
        mode='strict' if self.mode.currentIndex()==0 else 'union'; source=self.source.isChecked()
        def done(df):
            self.df=df; self.original=df.copy(); self.paths={Path(f).resolve() for f in files}; self.history=History(); self.report.clear(); self.log('Imported '+', '.join(Path(f).name for f in files)); self.log(f'Initial dataset: {len(df):,} rows · {len(df.columns)} columns'); self.refresh()
        self.task(lambda:merge([(Path(f).name,load(f,s)) for f,s in selections],mode,source),done)
    def pick(self,title,items): return QInputDialog.getItem(self,title,title,[str(x) for x in items],0,False)
    def operation(self,op):
        if self.df is None:return
        kw={}; cols=list(self.df.columns)
        if op in ('rename','sort','filter','missing','convert'):
            d=QDialog(self); d.setWindowTitle({'rename':'Rename column','sort':'Sort rows','filter':'Filter rows','missing':'Missing values','convert':'Convert column type'}[op]); d.setMinimumWidth(390); form=QFormLayout(d); column=QComboBox(); column.addItems([str(c) for c in cols]); form.addRow('Column',column)
            mode=QComboBox(); value=QLineEdit()
            if op=='rename': form.addRow('New name',value)
            elif op=='filter': mode.addItems(['Contains','Exact']); form.addRow('Match type',mode); form.addRow('Text to match',value)
            elif op=='sort': mode.addItems(['Text ascending','Text descending','Numeric ascending','Numeric descending']); form.addRow('Sort mode',mode)
            elif op=='missing':
                mode.addItems(['Fill with text','Drop affected rows']); form.addRow('Action',mode); form.addRow('Replacement',value); mode.currentIndexChanged.connect(lambda i:value.setEnabled(i==0))
            elif op=='convert':
                mode.addItems(['Integer','Decimal','Text']); form.addRow('Target type',mode); note=QLabel('Numeric conversion removes leading zeros. Invalid or unsafe values cancel the entire operation.'); note.setWordWrap(True); form.addRow(note)
            buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); buttons.accepted.connect(d.accept); buttons.rejected.connect(d.reject); form.addRow(buttons); ok=bool(d.exec())
            if not ok:return
            kw['column']=cols[column.currentIndex()]; choice=mode.currentText()
            if op=='rename': kw['name']=value.text()
            elif op=='filter': kw.update(value=value.text(),contains=choice=='Contains')
            elif op=='sort': kw.update(numeric=choice.startswith('Numeric'),ascending=choice.endswith('ascending'))
            elif op=='missing': kw.update(columns=[kw.pop('column')],mode='drop' if choice.startswith('Drop') else 'fill',value=value.text())
            elif op=='convert': kw['target']=choice
        elif op in ('drop','keep'):
            d=QDialog(self); d.setWindowTitle('Select columns'); l=QVBoxLayout(d); w=QListWidget(); w.addItems([str(c) for c in cols]); w.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection); l.addWidget(w); b=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); b.accepted.connect(d.accept); b.rejected.connect(d.reject); l.addWidget(b); ok=bool(d.exec()); kw['columns']=[cols[i.row()] for i in w.selectedIndexes()]
            if not kw['columns']:return
        else: ok=True
        if not ok:return
        if QMessageBox.question(self,'Apply operation?','Apply this operation to the working dataset? You can undo it. Original files remain unchanged.')!=QMessageBox.StandardButton.Yes:return
        def done(result): self.history.record(self.df); self.df,msg=result; self.log(msg); self.refresh()
        self.task(lambda:transform(self.df,op,**kw),done)
    def reset(self):
        if self.original is not None and QMessageBox.question(self,'Reset?','Discard all transformations?')==QMessageBox.StandardButton.Yes: self.history.record(self.df); self.df=self.original.copy(); self.log('Reset to imported dataset.'); self.refresh()
    def save(self):
        if self.df is None:return
        path,fmt=QFileDialog.getSaveFileName(self,'Export dataset','cleaned.xlsx','Excel (*.xlsx);;CSV (*.csv)')
        if not path:return
        p=Path(path); p=p if p.suffix else p.with_suffix('.csv' if fmt.startswith('CSV') else '.xlsx')
        if p.resolve() in self.paths or (p.exists() and any(s.exists() and p.samefile(s) for s in self.paths)): QMessageBox.warning(self,'Protected file','Cannot overwrite imported files.');return
        overwrite=p.exists()
        if overwrite and QMessageBox.question(self,'Overwrite?','Replace the existing output file?')!=QMessageBox.StandardButton.Yes:return
        if p.suffix.lower()=='.csv' and QMessageBox.question(self,'CSV export','CSV stores plain text. Spreadsheet applications may interpret formula-like values or remove leading zeros. Continue?')!=QMessageBox.StandardButton.Yes:return
        def done(_): self.log(f'Exported {len(self.df):,} rows to {p.name}'); QMessageBox.information(self,'Export complete',str(p))
        self.task(lambda:export(self.df,p,overwrite),done)
    def closeEvent(self,event):
        if self.worker is not None: event.ignore()
        else: event.accept()

def app_icon():
    pix=QPixmap(64,64); pix.fill(Qt.GlobalColor.transparent); painter=QPainter(pix); painter.setRenderHint(QPainter.RenderHint.Antialiasing); painter.setPen(Qt.PenStyle.NoPen); painter.setBrush(QColor('#3179d8')); painter.drawRoundedRect(QRectF(2,2,60,60),14,14); painter.setPen(QPen(QColor('#ffffff'),5,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap)); painter.drawLine(18,20,44,20); painter.drawLine(18,32,36,32); painter.drawLine(18,44,28,44); painter.setPen(QPen(QColor('#7ce2b5'),5,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap)); painter.drawLine(39,44,46,37); painter.end(); return QIcon(pix)

def operation_icon(name):
    pix=QPixmap(24,24); pix.fill(Qt.GlobalColor.transparent); p=QPainter(pix); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.setPen(QPen(QColor('#a9c8ef'),2,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap));
    if name in ('drop','empty'): p.drawRect(7,8,10,12); p.drawLine(5,5,19,5); p.drawLine(10,3,14,3)
    elif name=='duplicates': p.drawRect(4,4,10,10); p.drawRect(10,10,10,10)
    elif name=='filter': p.drawLine(3,5,21,5); p.drawLine(3,5,10,13); p.drawLine(21,5,14,13); p.drawLine(10,13,10,20); p.drawLine(10,20,14,18); p.drawLine(14,18,14,13)
    elif name=='sort': p.drawLine(6,4,6,20); p.drawLine(3,17,6,20); p.drawLine(9,17,6,20); p.drawLine(12,5,21,5); p.drawLine(12,11,18,11)
    elif name=='keep': p.drawLine(5,12,10,17); p.drawLine(10,17,20,6)
    elif name=='missing': p.drawEllipse(4,4,16,16); p.drawLine(12,8,12,13); p.drawPoint(12,16)
    else: p.drawLine(4,7,20,7); p.drawLine(7,12,17,12); p.drawLine(4,17,20,17)
    p.end(); return QIcon(pix)

STYLE='''QWidget{background:#121820;color:#e5eaf2;font-family:Segoe UI;font-size:13px}
QFrame#panel{background:#19212d;border-right:1px solid #293648} QWidget#tools,QScrollArea{background:#19212d} QLabel{background:transparent} QLabel#brand{font-size:27px;font-weight:700;color:#83baff} QLabel#title{font-size:29px;font-weight:600} QLabel#muted{color:#a1aec1;font-size:11px;font-weight:600} QLabel#metric{font-size:25px;font-weight:600;color:#89dfbc} QFrame#card{background:#1b2634;border:1px solid #2e3b4c;border-radius:10px} QFrame#empty{border:1px dashed #42536b;border-radius:14px} QLabel#welcome{font-size:23px;font-weight:600} QLabel#emptyIcon{font-size:48px;color:#75aefa} QLabel#sectionTitle{font-size:16px;font-weight:600} QPushButton{background:#222e3d;border:1px solid #344357;border-radius:7px;padding:7px 10px;text-align:left} QPushButton:hover{background:#344a63} QPushButton:disabled{color:#637185;background:#1a222e;border-color:#263241} QPushButton#primary{background:#286cc5;font-weight:600;color:white} QPushButton#primary:hover{background:#397cda} QPushButton#primary:disabled{background:#243447;color:#78889e} QComboBox,QTableView,QListWidget,QLineEdit{background:#1b2330;border:1px solid #344256;border-radius:7px;padding:5px} QTableView{alternate-background-color:#202a38;gridline-color:#2b3848;selection-background-color:#32659c} QHeaderView::section{background:#263548;color:#e5eaf2;padding:8px;border:0;border-right:1px solid #354459} QListWidget::item{padding:7px;border-bottom:1px solid #2b3848} QCheckBox{background:transparent;spacing:7px} QCheckBox::indicator{width:16px;height:16px;border:1px solid #71849e;border-radius:4px;background:#121820} QCheckBox::indicator:checked{background:#397cda;border:2px solid #a9d0ff;image:url("CHECK_ICON")} QSplitter::handle{background:#344256;height:5px;border-radius:2px} QStatusBar{color:#9eafc3} QScrollBar:vertical{background:#19212d;width:10px} QScrollBar::handle:vertical{background:#43536a;border-radius:4px;min-height:25px} QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0px}'''
def main():
    app=QApplication(sys.argv); app.setStyle('Fusion'); app.setStyleSheet(STYLE.replace('CHECK_ICON', (Path(__file__).parent / 'check.svg').as_posix())); w=Window(); w.show(); sys.exit(app.exec())
