"""v4.5.0: query-tab dirty/running markers and save/discard/cancel guards."""
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('LIGHTDB_ALLOW_EMPTY_PASSWORD', '1')

import pytest


def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(tmp_path, monkeypatch):
    app = qapp()
    from lightdb_studio.utils.i18n import i18n
    i18n.set_lang('zh_CN')
    monkeypatch.setenv('HOME', str(tmp_path / 'home'))
    monkeypatch.setenv('USERPROFILE', str(tmp_path / 'home'))
    monkeypatch.setenv('LIGHTDB_STUDIO_LAYOUT_DIR', str(tmp_path / 'layout'))
    import lightdb_studio.config as cfg_mod
    from lightdb_studio.ui.main_window import MainWindow
    monkeypatch.setattr(cfg_mod, 'CONFIG_DIR', tmp_path / 'cfg')
    monkeypatch.setattr(cfg_mod, 'CONFIG_FILE',
                        tmp_path / 'cfg' / 'connections.json')
    monkeypatch.setattr(cfg_mod, 'SETTINGS_FILE',
                        tmp_path / 'cfg' / 'settings.json')
    cfg = cfg_mod.AppConfig()
    cfg.settings.auto_connect = False
    win = MainWindow(cfg)
    win.do_startup_restore = lambda: None
    win._ensure_toolbar()
    try:
        yield win
    finally:
        win._skip_close_event_guard = True
        win._skip_tab_close_guard = True
        win.close()
        app.processEvents()


def _editor(win):
    return win._current_widgets()[0]


def test_typing_marks_dirty_and_set_sql_stays_clean(window):
    from lightdb_studio.utils.i18n import i18n
    app = qapp()
    editor = _editor(window)
    assert window.tabs.tabText(0) == i18n.t('tab.query')
    editor.insertPlainText('SELECT 1')
    app.processEvents()
    assert window.tabs.tabText(0) == '● ' + i18n.t('tab.query')
    editor.set_sql('SELECT 2')
    app.processEvents()
    assert not editor.document().isModified()
    assert window.tabs.tabText(0) == i18n.t('tab.query')


def test_dirty_tab_cancel_keeps_discard_closes(window, monkeypatch):
    app = qapp()
    window._add_new_query_tab(auto_switch=True)
    editor = _editor(window)
    editor.insertPlainText('SELECT 1')
    app.processEvents()
    assert window.tabs.count() == 2
    monkeypatch.setattr(window, '_ask_query_close_choice',
                        lambda _e, _t: 'cancel')
    window._close_tab(1)
    assert window.tabs.count() == 2
    monkeypatch.setattr(window, '_ask_query_close_choice',
                        lambda _e, _t: 'discard')
    window._close_tab(1)
    assert window.tabs.count() == 1


def test_save_before_close_clears_dirty(window, monkeypatch, tmp_path):
    app = qapp()
    window._add_new_query_tab(auto_switch=True)
    editor = _editor(window)
    editor.insertPlainText('SELECT 42')
    app.processEvents()
    target = tmp_path / 'saved.sql'
    monkeypatch.setattr(
        'lightdb_studio.ui.main_window.QFileDialog.getSaveFileName',
        lambda *a, **k: (str(target), 'SQL 文件 (*.sql)'))
    monkeypatch.setattr(window, '_ask_query_close_choice',
                        lambda _e, _t: 'save')
    window._close_tab(1)
    assert target.read_text(encoding='utf-8') == 'SELECT 42'
    assert window.tabs.count() == 1
    assert not editor.document().isModified()


def test_close_all_other_preflight_cancel_keeps_all_tabs(window, monkeypatch):
    app = qapp()
    window._add_new_query_tab(auto_switch=True)
    _editor(window).insertPlainText('SELECT 1')
    window._add_new_query_tab(auto_switch=True)
    _editor(window).insertPlainText('SELECT 2')
    app.processEvents()
    assert window.tabs.count() == 3
    choices = iter(['discard', 'cancel'])
    monkeypatch.setattr(window, '_ask_query_close_choice',
                        lambda _e, _t: next(choices))
    window._close_all_tabs()
    assert window.tabs.count() == 3
    monkeypatch.setattr(window, '_ask_query_close_choice',
                        lambda _e, _t: 'cancel')
    window._close_other_tabs(0)
    assert window.tabs.count() == 3


def test_running_tab_marker_and_close_refusal(window, monkeypatch):
    app = qapp()
    editor = _editor(window)
    window._active_ctx = {'editor': editor, 'result': None}
    window._set_busy_ui(True)
    app.processEvents()
    assert '▶ ' in window.tabs.tabText(0)
    shown = []
    monkeypatch.setattr(
        'lightdb_studio.ui.main_window_query_tabs.QMessageBox.information',
        lambda *a, **k: shown.append(a))
    assert window._confirm_close_query_tabs([0]) is False
    assert shown
    window._active_ctx = None
    window._set_busy_ui(False)
    app.processEvents()
    assert '▶ ' not in window.tabs.tabText(0)


def test_retranslate_preserves_dirty_marker(window):
    app = qapp()
    from lightdb_studio.utils.i18n import i18n
    _editor(window).insertPlainText('SELECT 1')
    app.processEvents()
    i18n.set_lang('en_US')
    window._retranslate_ui()
    app.processEvents()
    assert window.tabs.tabText(0) == '● ' + i18n.t('tab.query')
    i18n.set_lang('zh_CN')
    window._retranslate_ui()
    app.processEvents()
    assert window.tabs.tabText(0).startswith('● ')


def test_close_event_guard_cancel_then_discard(window, monkeypatch):
    app = qapp()
    _editor(window).insertPlainText('SELECT 1')
    app.processEvents()
    monkeypatch.setattr(window, '_ask_query_close_choice',
                        lambda _e, _t: 'cancel')
    assert window.close() is False
    assert window.tabs.count() == 1
    assert window.tabs.tabText(0).startswith('● ')
    monkeypatch.setattr(window, '_ask_query_close_choice',
                        lambda _e, _t: 'discard')
    assert window.close() is True
