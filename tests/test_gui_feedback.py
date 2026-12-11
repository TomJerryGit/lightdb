"""反馈分层：成功用 Toast，不弹 QMessageBox。"""
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication, QLabel, QMessageBox  # noqa: E402


def _app():
    return QApplication.instance() or QApplication([])


def test_show_toast_is_non_modal():
    from lightdb_studio.ui.toast import show_toast

    app = _app()
    from PySide6.QtWidgets import QWidget
    parent = QWidget()
    try:
        parent.show()
        app.processEvents()
        toast = show_toast(parent, 'saved', timeout=50)
        assert toast is not None
        assert toast.isVisible()
        assert toast.text() == 'saved'
        assert toast.objectName() == 'lightdbToast'
    finally:
        parent.close()


def test_chart_export_success_uses_toast_not_message_box(tmp_path, monkeypatch):
    from lightdb_studio.ui.chart_view import ChartDialog

    app = _app()
    monkeypatch.setattr(
        QMessageBox, 'information',
        lambda *a, **k: (_ for _ in ()).throw(
            AssertionError('success must not use QMessageBox')))
    dlg = ChartDialog(['id', 'v'], [[1, 2], [2, 3]])
    try:
        dlg.show()
        app.processEvents()
        out = tmp_path / 'chart.png'
        dlg.export_png(str(out))
        toast = dlg.window().findChild(QLabel, 'lightdbToast')
        assert toast is not None
        assert 'PNG' in toast.text() or 'chart.png' in toast.text()
        assert out.exists()
    finally:
        dlg.close()
