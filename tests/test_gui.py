"""Exercise the actual Qt window and worker signals without native dialogs."""
import os
from pathlib import Path
from threading import Event
from time import monotonic

os.environ['QT_QPA_PLATFORM'] = 'offscreen'

import pandas as pd
import pytest
from PySide6.QtCore import QThread
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QFileDialog, QLineEdit, QMessageBox

from dataflow.gui import Window
from dataflow.io import export, load

DEMO = Path(__file__).resolve().parents[1] / 'demo'
YES = QMessageBox.StandardButton.Yes
NO = QMessageBox.StandardButton.No


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, monkeypatch):
    win = Window()
    win.messages = []
    monkeypatch.setattr(QMessageBox, 'question', lambda *args: YES)
    for name in ('information', 'warning', 'critical'):
        monkeypatch.setattr(QMessageBox, name, lambda parent, title, text: win.messages.append((title, text)))
    win.show()
    app.processEvents()
    yield win
    wait_for_worker(win)
    win.close()
    win.deleteLater()
    app.processEvents()


def wait_for_worker(win):
    deadline = monotonic() + 10
    while win.worker is not None and monotonic() < deadline:
        QTest.qWait(10)
    assert win.worker is None
    assert win.centralWidget().isEnabled()


def metrics(win):
    return [int(card.text()) for card in win.cards]


def test_demo_history_and_failed_import(window, monkeypatch, tmp_path):
    win = window
    win.import_paths([str(DEMO / name) for name in ('orders_january.csv', 'orders_february.xlsx')])
    wait_for_worker(win)
    assert metrics(win) == [46, 6, 7, 1, 2]
    assert win.model.kinds[3:5] == ['Mixed', 'Mixed']
    for op in ('trim', 'empty', 'duplicates'):
        win.operation(op)
        wait_for_worker(win)
    assert metrics(win) == [44, 6, 1, 0, 2]

    def respond(dialog):
        dialog.findChild(QComboBox).setCurrentText(column)
        if column == 'Status':
            dialog.findChild(QLineEdit).setText('Unknown')
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(QDialog, 'exec', respond)
    for column in ('Status', 'Quantity', 'Revenue'):
        win.operation('missing' if column == 'Status' else 'convert')
        wait_for_worker(win)
    assert win.model.kinds[3:5] == ['Int', 'Int']
    assert metrics(win) == [44, 6, 0, 0, 2]
    assert (win.df.Quantity.sum(), win.df.Revenue.sum()) == (170, 8550)
    cleaned = win.df
    win.undo()
    assert win.model.kinds[4] == 'Mixed'
    win.redo()
    assert win.df is cleaned
    win.reset()
    assert metrics(win) == [46, 6, 7, 1, 2]
    win.undo()
    assert win.df is cleaned
    history = win.history
    bad = tmp_path / 'bad.csv'
    bad.write_text('a;b\n1;2;3\n')
    win.import_paths([str(bad)])
    wait_for_worker(win)
    assert win.messages[-1][0] == 'Operation failed'
    assert 'row width' in win.messages[-1][1]
    assert win.df is cleaned and win.history is history and win.redo_button.isEnabled()
    win.source.setChecked(True)
    win.import_paths([str(DEMO / 'inventory.xlsx')])
    wait_for_worker(win)
    assert win.df['_source'].tolist() == ['inventory.xlsx'] * 3
    assert not win.history.past and not win.history.future


def test_invalid_xml_export_keeps_valid_workbook(window, tmp_path, monkeypatch):
    source = tmp_path / 'input.csv'
    original = 'id,comment\r\n001,one\r\n002,part\uffffnumber\r\n'.encode()
    source.write_bytes(original)
    target = tmp_path / 'output.xlsx'
    export(pd.DataFrame({'id': ['safe']}), target)
    saved = target.read_bytes()
    window.import_paths([str(source)])
    wait_for_worker(window)
    assert window.df.comment.tolist() == ['one', 'part\uffffnumber']
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', lambda *args: (str(target), 'Excel'))
    window.save()
    wait_for_worker(window)
    assert window.messages[-1][0] == 'Operation failed'
    assert 'B3' in window.messages[-1][1] and 'U+FFFF' in window.messages[-1][1]
    assert target.read_bytes() == saved and source.read_bytes() == original
    assert load(target).id.tolist() == ['safe']
    assert set(tmp_path.iterdir()) == {source, target}


def test_worker_guard_and_callback_thread(window, app):
    release = Event()
    callbacks = []

    def done(value):
        callbacks.append((value, QThread.currentThread() == app.thread()))

    window.task(lambda: release.wait(5), done)
    first = window.worker
    try:
        window.task(lambda: 'overlap', done)
        assert window.worker is first
        assert not window.close()
        assert not window.centralWidget().isEnabled()
    finally:
        release.set()
        wait_for_worker(window)
    assert callbacks == [(True, True)]


def test_union_missing_dashboard_and_rejected_formula(window, tmp_path):
    from openpyxl import Workbook

    left = tmp_path / 'explicit.csv'
    right = tmp_path / 'no-column.csv'
    left.write_bytes(b'id,n\nA,\n')
    right.write_bytes(b'id\nA\n')
    window.mode.setCurrentIndex(1)
    window.import_paths([str(left), str(right)])
    wait_for_worker(window)
    assert metrics(window) == [2, 2, 2, 1, 2]
    window.operation('duplicates')
    wait_for_worker(window)
    assert metrics(window) == [1, 2, 1, 0, 2]
    assert window.df.values.tolist() == [['A', '']]
    current = window.df
    formula = tmp_path / 'formula.xlsx'
    book = Workbook()
    book.active.append(['x'])
    book.active.append(['=1+1'])
    book.save(formula)
    book.close()
    window.import_paths([str(formula)])
    wait_for_worker(window)
    assert 'A2' in window.messages[-1][1] and 'Recalculate' in window.messages[-1][1]
    assert window.df is current and window.undo_button.isEnabled()


def test_typed_dashboard_and_export_protection(window, tmp_path, monkeypatch):
    source = tmp_path / 'source.xlsx'
    export(pd.DataFrame({'a': [True, 1, False, 0, True, '#N/A']}, dtype=object), source)
    original = source.read_bytes()
    window.import_paths([str(source)])
    wait_for_worker(window)
    assert metrics(window) == [6, 1, 0, 1, 1]
    window.operation('duplicates')
    wait_for_worker(window)
    assert metrics(window) == [5, 1, 0, 0, 1]
    assert list(map(type, window.df.a)) == [bool, int, bool, int, str]

    target = source
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', lambda *args: (str(target), 'Excel'))
    window.save()
    assert window.messages[-1][0] == 'Protected file'
    assert source.read_bytes() == original
    target = tmp_path / 'out.XLSX'
    target.write_bytes(b'untouched')
    monkeypatch.setattr(QMessageBox, 'question', lambda *args: NO)
    window.save()
    assert window.worker is None and target.read_bytes() == b'untouched'
    monkeypatch.setattr(QMessageBox, 'question', lambda *args: YES)
    good = window.df
    window.df = pd.DataFrame({'too long': ['x' * 32768]})
    window.save()
    wait_for_worker(window)
    assert '32,767' in window.messages[-1][1]
    assert target.read_bytes() == b'untouched'
    window.df = good
    window.save()
    wait_for_worker(window)
    assert window.messages[-1][0] == 'Export complete'
    pd.testing.assert_frame_equal(load(target), good)
    assert source.read_bytes() == original
