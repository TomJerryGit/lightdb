"""真实 Qt 鼠标点击 / 拖拽 / 关闭重开生命周期测试。"""
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest  # noqa: E402
from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QPlainTextEdit, QPushButton, QSplitter)


def _app():
    return QApplication.instance() or QApplication([])


def test_toolbox_real_mouse_click_format():
    from lightdb_studio.ui.toolbox import ToolboxDialog

    app = _app()
    dialog = ToolboxDialog(tab='json')
    try:
        dialog.show()
        app.processEvents()
        page = dialog.tabs.currentWidget()
        edits = page.findChildren(QPlainTextEdit)
        assert len(edits) >= 2
        source, output = edits[0], edits[1]
        source.setPlainText('{"b":2,"a":1}')
        app.processEvents()
        buttons = [b for b in page.findChildren(QPushButton)
                   if b.isVisible() and b.text()]
        fmt = next(b for b in buttons if '格式' in b.text() or
                   'Format' in b.text())
        QTest.mouseClick(fmt, Qt.LeftButton)
        app.processEvents()
        assert '"a": 1' in output.toPlainText(), output.toPlainText()
    finally:
        dialog.close()
        app.processEvents()


def test_result_table_real_mouse_click_selects_row():
    from lightdb_studio.ui.result_table import ResultTable

    app = _app()
    table = ResultTable()
    try:
        table.show_result(['id', 'name'], [[1, 'a'], [2, 'b']])
        table.resize(420, 220)
        table.show()
        app.processEvents()
        assert table.table.rowCount() == 2
        rect = table.table.visualRect(table.table.model().index(1, 0))
        QTest.mouseClick(table.table.viewport(), Qt.LeftButton,
                         pos=rect.center())
        app.processEvents()
        assert table.table.currentRow() == 1
        assert table.table.selectionModel().selectedRows()
    finally:
        table.close()
        app.processEvents()


def test_splitter_real_mouse_drag_changes_sizes():
    app = _app()
    splitter = QSplitter(Qt.Vertical)
    a, b = QPlainTextEdit(), QPlainTextEdit()
    splitter.addWidget(a)
    splitter.addWidget(b)
    splitter.resize(300, 260)
    splitter.show()
    app.processEvents()
    before = splitter.sizes()
    handle = splitter.handle(1)
    start = QPoint(handle.width() // 2, 4)
    QTest.mousePress(handle, Qt.LeftButton, pos=start)
    QTest.mouseMove(handle, start + QPoint(0, 30), 30)
    QTest.mouseRelease(handle, Qt.LeftButton, pos=start + QPoint(0, 30))
    app.processEvents()
    after = splitter.sizes()
    assert after != before, (before, after)
    splitter.close()


def test_dialog_close_and_reopen_lifecycle():
    from lightdb_studio.ui.connection_dialog import ConnectionDialog

    app = _app()
    first = ConnectionDialog()
    first.show()
    app.processEvents()
    assert first.isVisible()
    first.close()
    app.processEvents()
    assert not first.isVisible()
    first.deleteLater()
    app.processEvents()

    second = ConnectionDialog()
    second.show()
    app.processEvents()
    assert second.isVisible()
    second.close()
    app.processEvents()
    assert not second.isVisible()
    second.deleteLater()
    app.processEvents()


@pytest.mark.parametrize('factory_name', ['ToolboxDialog'])
def test_toolbox_close_reopen(factory_name):
    from lightdb_studio.ui.toolbox import ToolboxDialog

    app = _app()
    d1 = ToolboxDialog()
    d1.show()
    app.processEvents()
    d1.close()
    app.processEvents()
    d1.deleteLater()
    app.processEvents()
    d2 = ToolboxDialog()
    d2.show()
    app.processEvents()
    assert d2.isVisible()
    d2.close()
    app.processEvents()


def test_main_window_close_and_reopen(tmp_path, monkeypatch):
    """主窗口关闭/重开生命周期：不得残留、不得第二次构造失败。"""
    from lightdb_studio.ui.main_window import MainWindow
    import lightdb_studio.config as cfg_mod

    app = _app()
    monkeypatch.setattr(cfg_mod, 'CONFIG_DIR', tmp_path)
    monkeypatch.setattr(cfg_mod, 'CONFIG_FILE', tmp_path / 'connections.json')
    monkeypatch.setattr(cfg_mod, 'SETTINGS_FILE', tmp_path / 'settings.json')
    cfg = cfg_mod.AppConfig()
    cfg.settings.auto_connect = False

    first = MainWindow(cfg)
    first.do_startup_restore = lambda: None
    first.show()
    app.processEvents()
    assert first.isVisible()
    first.close()
    app.processEvents()
    first.deleteLater()
    app.processEvents()

    second = MainWindow(cfg)
    second.do_startup_restore = lambda: None
    second.show()
    app.processEvents()
    assert second.isVisible()
    second.close()
    app.processEvents()
    second.deleteLater()
    app.processEvents()
