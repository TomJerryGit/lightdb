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

