"""插件/快照/导入导出的操作失败必须内嵌显示，不再弹错误框。"""
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from lightdb_studio.utils.i18n import i18n  # noqa: E402


def _app():
    return QApplication.instance() or QApplication([])


def _forbid_box(monkeypatch, name):
    monkeypatch.setattr(
        QMessageBox, name,
        lambda *a, **k: (_ for _ in ()).throw(
            AssertionError(f'{name} must not be used')))


def test_snapshot_clean_failure_is_inline(monkeypatch):
    from lightdb_studio.ui.snapshot_dialog import SnapshotDialog

    app = _app()
    _forbid_box(monkeypatch, 'warning')
    monkeypatch.setattr(QMessageBox, 'question',
                        lambda *a, **k: QMessageBox.Yes)
    dlg = SnapshotDialog(None)
    try:
        monkeypatch.setattr(dlg, 'prune_apply', lambda: {
            'ok': False, 'message': 'cleanup failed'})
        dlg.show()
        app.processEvents()
        dlg._on_prune_apply()
        assert not dlg.error_hint.isHidden()
        assert 'cleanup failed' in dlg.error_hint.text()
        assert dlg.error_hint.accessibleName()
    finally:
        dlg.close()


def test_import_read_failure_is_inline(monkeypatch):
    from lightdb_studio.ui.import_export import ImportCSVDialog

    app = _app()
    _forbid_box(monkeypatch, 'critical')
    dlg = ImportCSVDialog(None, 't', ['a'])
    try:
        dlg.show()
        app.processEvents()
        assert dlg.load_file('/no/such/file.csv') is False
        assert not dlg.error_hint.isHidden()
        assert dlg.error_hint.accessibleName()
    finally:
        dlg.close()


def test_export_failure_is_inline(monkeypatch):
    from lightdb_studio.ui.import_export import ExportCSVDialog

    app = _app()
    _forbid_box(monkeypatch, 'critical')
    dlg = ExportCSVDialog(['id'], [[1]])
    try:
        dlg.show()
        app.processEvents()
        dlg._on_export_failed('disk full')
        assert not dlg.error_hint.isHidden()
        assert 'disk full' in dlg.error_hint.text()
        assert dlg.error_hint.accessibleName()
    finally:
        dlg.close()


def test_backup_validation_is_inline(monkeypatch):
    from lightdb_studio.ui.backup_center import BackupCenterDialog

    app = _app()
    _forbid_box(monkeypatch, 'warning')
    dlg = BackupCenterDialog()
    try:
        dlg.chain_combo.clear()
        dlg.show()
        app.processEvents()
        dlg.preview_restore()
        assert not dlg.error_hint.isHidden()
        assert dlg.error_hint.accessibleName()
    finally:
        dlg.close()


def test_snapshot_validation_is_inline(monkeypatch):
    from lightdb_studio.ui.snapshot_dialog import SnapshotDialog

    app = _app()
    _forbid_box(monkeypatch, 'warning')
    dlg = SnapshotDialog(None)
    try:
        dlg.show()
        app.processEvents()
        dlg.preview_selected_restore()
        assert not dlg.error_hint.isHidden()
        assert dlg.error_hint.accessibleName()
    finally:
        dlg.close()
