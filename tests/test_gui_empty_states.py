"""空态组件接入验证（snippet 面板）。"""
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication  # noqa: E402

from lightdb_studio.utils.i18n import i18n  # noqa: E402


class _Mgr:
    user_snippets = []
    shared_snippets = []

    def search(self, _keyword=''):
        return []


def test_snippet_panel_shows_accessible_empty_state():
    app = QApplication.instance() or QApplication([])
    old = i18n.lang
    i18n.set_lang('en_US')
    try:
        from lightdb_studio.ui.snippet_panel import SnippetPanel
        panel = SnippetPanel(_Mgr())
        try:
            panel.show()
            app.processEvents()
            assert panel.empty_hint.isVisible()
            assert panel.empty_hint.accessibleName()
            assert panel.empty_hint.objectName() == 'empty_state'
        finally:
            panel.close()
    finally:
        i18n.set_lang(old)


def test_audit_viewer_shows_accessible_empty_state():
    app = QApplication.instance() or QApplication([])
    old = i18n.lang
    i18n.set_lang('en_US')
    try:
        from lightdb_studio.ui.audit_viewer import AuditViewer
        viewer = AuditViewer(lambda: None)
        try:
            viewer._refresh_table()
            viewer.show()
            app.processEvents()
            assert viewer.empty_hint.isVisible()
            assert viewer.empty_hint.accessibleName()
            assert viewer.empty_hint.objectName() == 'empty_state'
        finally:
            viewer.close()
    finally:
        i18n.set_lang(old)


def test_audit_viewer_shows_inline_error_without_dialog(monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from lightdb_studio.ui.audit_viewer import AuditViewer

    app = QApplication.instance() or QApplication([])
    old = i18n.lang
    i18n.set_lang('en_US')
    try:
        viewer = AuditViewer(lambda: None)
        viewer.show()
        app.processEvents()
        monkeypatch.setattr(
            QMessageBox, 'warning',
            lambda *a, **k: (_ for _ in ()).throw(
                AssertionError('audit error must be inline')))
        try:
            viewer._load()
            app.processEvents()
            assert viewer.error_hint.isVisible()
            assert viewer.error_hint.text()
            assert viewer.error_hint.accessibleName()
            assert not viewer.empty_hint.isVisible()
        finally:
            viewer.close()
    finally:
        i18n.set_lang(old)



def test_backup_center_inline_error_hint(monkeypatch):
    app = QApplication.instance() or QApplication([])
    old = i18n.lang
    i18n.set_lang('en_US')
    try:
        from lightdb_studio.ui import backup_center as bc
        monkeypatch.setattr(
            bc, 'list_chains',
            lambda _root: {'ok': False, 'error': 'permission denied'})
        dlg = bc.BackupCenterDialog()
        try:
            dlg.root_edit.setText('/not/readable')
            dlg.refresh_chains()
            dlg.show()
            app.processEvents()
            assert dlg.error_hint.isVisible()
            assert 'permission denied' in dlg.error_hint.text()
            assert dlg.error_hint.accessibleName()
        finally:
            dlg.close()
    finally:
        i18n.set_lang(old)


def test_chart_error_label_is_accessible():
    app = QApplication.instance() or QApplication([])
    old = i18n.lang
    i18n.set_lang('en_US')
    try:
        from lightdb_studio.ui.chart_view import ChartDialog
        dlg = ChartDialog(['cat', 'note'], [('a', 'x'), ('b', 'y')])
        try:
            assert dlg.last_error()
            assert dlg.info_label.accessibleName()
        finally:
            dlg.close()
    finally:
        i18n.set_lang(old)
