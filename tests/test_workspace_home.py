"""v4.1.0 G4: start workspace (recent connections/queries, quick actions)."""
import pytest

from lightdb_studio.config import ConnectionInfo
from lightdb_studio.utils.i18n import i18n


@pytest.fixture
def home_window(tmp_path, monkeypatch, qapp):
    import lightdb_studio.config as cfg_mod
    from lightdb_studio.ui.main_window import MainWindow

    monkeypatch.setattr(cfg_mod, 'CONFIG_DIR', tmp_path / 'cfg')
    monkeypatch.setattr(cfg_mod, 'CONFIG_FILE', tmp_path / 'cfg' / 'connections.json')
    monkeypatch.setattr(cfg_mod, 'SETTINGS_FILE', tmp_path / 'cfg' / 'settings.json')
    monkeypatch.setenv('LIGHTDB_STUDIO_LAYOUT_DIR', str(tmp_path / 'layout'))
    cfg = cfg_mod.AppConfig()
    cfg.settings.auto_connect = False
    cfg.settings.restore_tabs = False
    win = MainWindow(cfg)
    win.do_startup_restore = lambda: None
    win.history.path = tmp_path / 'history.json'
    win.history.entries.clear()
    win.history.favorites.clear()
    try:
        yield win
    finally:
        win.close()
        qapp.processEvents()


def test_unconnected_start_shows_home_not_empty_tabs(home_window):
    win = home_window
    assert win.workspace.currentWidget() is win.home_page
    assert win.tabs.count() >= 1, '原有 query tab API 仍保留在背后'
    assert win.home_page.title.text() == i18n.t('home.title')
    assert win.home_page.new_connection_btn.text()
    assert win.home_page.new_query_btn.text()


def test_new_query_action_switches_to_tabs(home_window, qapp):
    win = home_window
    before = win.tabs.count()
    win.home_page.new_query_btn.click()
    qapp.processEvents()
    assert win.workspace.currentWidget() is win.tabs
    assert win.tabs.count() == before + 1
    assert win._current_widgets()[0] is not None


def test_recent_connections_and_queries_are_rendered(home_window):
    win = home_window
    win.config.connections = [
        ConnectionInfo(name='Local Demo', host='127.0.0.1', port=8898,
                       user='root'),
    ]
    win.settings.recent_connections = ['Local Demo']
    win.history.add('SELECT 42 AS answer', 'Local Demo')
    win._refresh_home()
    assert win.home_page.conn_body.count() == 1
    assert win.home_page.query_body.count() == 1
    conn_button = win.home_page.conn_body.itemAt(0).widget()
    query_button = win.home_page.query_body.itemAt(0).widget()
    assert 'Local Demo' in conn_button.text()
    assert 'SELECT 42' in query_button.text()


def test_connection_or_any_tab_switches_back_to_work_area(home_window, qapp):
    win = home_window
    assert win.workspace.currentWidget() is win.home_page
    win._show_workspace_tabs()
    assert win.workspace.currentWidget() is win.tabs
    win._show_workspace_home()
    assert win.workspace.currentWidget() is win.home_page
    win._add_new_query_tab(auto_switch=False)
    assert win.workspace.currentWidget() is win.tabs


def test_home_retranslates_with_language(home_window):
    win = home_window
    old = i18n.lang
    try:
        i18n.set_lang('en_US')
        win.home_page.retranslate()
        assert win.home_page.conn_title.text() == 'Recent connections'
        assert win.home_page.query_title.text() == 'Recent queries'
        assert win.home_page.browse_tables_btn.text() == 'Browse Tables'
    finally:
        i18n.set_lang(old)
        win.home_page.retranslate()


def test_right_dock_default_collapsed_and_toggle_persists(home_window,
                                                          qapp, tmp_path):
    import json

    win = home_window
    assert win.right_dock.isHidden()
    win.show()
    qapp.processEvents()
    win._toggle_right_dock()
    qapp.processEvents()
    assert not win.right_dock.isHidden()
    state = json.loads(
        (tmp_path / 'layout' / 'ui_layout.json').read_text(encoding='utf-8'))
    assert state['main_window']['right_dock_visible'] is True
    win._toggle_right_dock()
    qapp.processEvents()
    assert win.right_dock.isHidden()


def test_ribbon_defaults_to_three_primary_categories(home_window, qapp):
    win = home_window
    win.resize(1400, 900)
    win.show()
    qapp.processEvents()
    bar = win._ensure_toolbar()
    assert bar is not None
    qapp.processEvents()
    win._category_bar._update_overflow()
    assert win._category_bar._pinned == {'连接', '表', '查询'}
    for hidden in ('用户', '视图', '报表', '备份', '计划', '模型', '工具'):
        assert hidden in win._category_bar._hidden_categories
    assert win._category_bar._overflow_btn.isVisible()

    win._ribbon_show_all_action.setChecked(True)
    qapp.processEvents()
    win._category_bar._update_overflow()
    assert win._category_bar._pinned is None


def test_home_actions_have_accessible_names(home_window, qapp):
    win = home_window
    win.show()
    qapp.processEvents()
    home = win.home_page
    assert home.accessibleName()
    for button in (home.new_connection_btn, home.new_query_btn,
                   home.browse_tables_btn):
        assert button.accessibleName() == button.text()
        assert button.focusPolicy() != 0
    qapp.processEvents()
    assert home.new_connection_btn.isVisible()
    assert home.nextInFocusChain() is not None


def test_reset_layout_restores_compact_defaults(home_window, qapp):
    win = home_window
    win.show()
    qapp.processEvents()
    win._ensure_toolbar()
    win.right_dock.setVisible(True)
    win.settings.ribbon_compact = False
    win._category_bar.set_pinned_categories(None)
    win._ribbon_show_all_action.blockSignals(True)
    win._ribbon_show_all_action.setChecked(True)
    win._ribbon_show_all_action.blockSignals(False)
    win._reset_layout()
    qapp.processEvents()
    assert win.right_dock.isHidden()
    assert win.settings.ribbon_compact is True
    assert win._category_bar._pinned == {'连接', '表', '查询'}
    assert win._ribbon_show_all_action.isChecked() is False


def test_tab_order_includes_dynamic_recent_connection_rows(home_window,
                                                             qapp):
    win = home_window
    win.config.connections = [
        ConnectionInfo(name='Local Demo', host='127.0.0.1', port=8898,
                       user='root'),
    ]
    win.settings.recent_connections = ['Local Demo']
    win._refresh_home()
    win.show()
    qapp.processEvents()
    home = win.home_page
    chain = []
    current = home.new_connection_btn
    for _ in range(4):
        current = current.nextInFocusChain()
        chain.append(current)
    assert chain[0] is home.new_query_btn
    assert chain[1] is home.browse_tables_btn
    assert chain[2] is home.conn_body.itemAt(0).widget()


def test_new_query_action_focuses_editor(home_window, qapp):
    from PySide6.QtGui import QAction

    win = home_window
    win.show()
    qapp.processEvents()
    action = next(a for a in win.findChildren(QAction)
                  if a.shortcut().toString() == 'Ctrl+N')
    action.trigger()
    qapp.processEvents()
    editor, _ = win._current_widgets()
    assert editor is not None
    assert win.focusWidget() is editor


def test_focus_tree_filter_action_shortcut(home_window, qapp):
    from PySide6.QtGui import QAction

    win = home_window
    win.show()
    win._add_new_query_tab(auto_switch=True)
    qapp.processEvents()
    action = next(a for a in win.findChildren(QAction)
                  if a.shortcut().toString() == 'Ctrl+Alt+F')
    action.trigger()
    qapp.processEvents()
    assert win.focusWidget() is win.object_tree.filter_edit
