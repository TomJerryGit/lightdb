"""A+B 回归：窗口几何/可见性、动作注册表、工具菜单分组、快捷键唯一。"""
import os

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('LIGHTDB_ALLOW_EMPTY_PASSWORD', '1')
os.environ.setdefault('LIGHTDB_DIALOG_AUTODETECT', '0')

from PySide6.QtWidgets import QApplication  # noqa: E402


def _app():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture()
def window(tmp_path, monkeypatch):
    _app()
    from lightdb_studio.utils.i18n import i18n
    i18n.set_lang('zh_CN')
    import lightdb_studio.config as cfg_mod
    from lightdb_studio.ui.main_window import MainWindow

    monkeypatch.setenv('LIGHTDB_STUDIO_LAYOUT_DIR', str(tmp_path / 'layout'))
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
        win.close()


def test_action_registry_has_no_shortcut_or_mnemonic_conflicts(window):
    audit = window._action_audit
    assert audit.ok, (audit.duplicate_shortcuts, audit.duplicate_mnemonics)
    assert audit.duplicate_shortcuts == {}
    assert audit.duplicate_mnemonics == {}


def test_shortcut_actions_are_unique(window):
    from PySide6.QtGui import QAction
    actions = window.findChildren(QAction)
    for shortcut in ('Ctrl+Shift+N', 'Ctrl+W', 'Ctrl+Shift+H'):
        assert len([a for a in actions
                    if a.shortcut().toString() == shortcut]) == 1, shortcut


def test_tools_menu_is_grouped(window):
    from lightdb_studio.utils.i18n import i18n
    top = window._tools_menu
    assert 1 <= len(top.actions()) <= 8
    labels = [a.text() for a in top.actions()]
    assert i18n.t('tools.group.ai') in labels
    assert i18n.t('tools.group.system') in labels
    for action in top.actions():
        assert action.menu() is not None


def test_second_window_keeps_tool_groups(window):
    from lightdb_studio.ui.main_window import MainWindow
    second = MainWindow(window.config)
    second.do_startup_restore = lambda: None
    try:
        labels = [a.text() for a in second._tools_menu.actions()]
        assert '实用工具' in labels, labels
        assert len(labels) >= 4, labels
    finally:
        second.close()


def test_window_geometry_is_clamped_on_screen(window):
    from PySide6.QtWidgets import QApplication
    screen = QApplication.primaryScreen()
    assert screen is not None
    window.move(-30000, -30000)
    window.ensure_on_screen()
    assert screen.availableGeometry().intersects(window.frameGeometry())


def test_window_state_roundtrip(tmp_path, monkeypatch):
    _app()
    from PySide6.QtWidgets import QMainWindow
    from lightdb_studio.ui.layout_store import (
        layout_path, load_window_state, save_window_state)

    monkeypatch.setenv('LIGHTDB_STUDIO_LAYOUT_DIR', str(tmp_path / 'layout'))
    first = QMainWindow()
    first.resize(900, 600)
    first.move(40, 40)
    try:
        assert save_window_state(first)
        assert layout_path().exists()
    finally:
        first.close()
    second = QMainWindow()
    try:
        state = load_window_state(second)
        assert state.get('geometry')
        assert second.width() >= 500
    finally:
        second.close()


def test_always_on_top_action_exists(window):
    action = getattr(window, '_always_on_top_action', None)
    assert action is not None
    assert action.isCheckable()


def test_query_and_table_menu_entries(window):
    query_menu = window.menuBar().actions()[3].menu()
    query_texts = [a.text() for a in query_menu.actions()]
    for expected in ('执行选中', '执行当前语句', '取消当前查询',
                     '查询历史', 'SQL 片段'):
        assert expected in query_texts, query_texts
    table_menu = window.menuBar().actions()[4].menu()
    table_texts = [a.text() for a in table_menu.actions()]
    for expected in ('设计当前表...', '导入当前表...',
                     '导出当前表...', '删除当前表...'):
        assert expected in table_texts, table_texts
    assert window._cancel_action.shortcut().toString() == 'Shift+F5'


def test_category_page_has_manage_button(window):
    window._select_navicat_category('报表')
    page = window.tabs.currentWidget()
    assert page is not None
    assert page.manage_btn.text() == '打开管理…'
    assert page.manage_btn.toolTip()
    assert page.manage_btn.accessibleName()


def test_menu_actions_are_emoji_free(window):
    from PySide6.QtGui import QAction
    from lightdb_studio.utils.text import strip_emoji
    actions = window.findChildren(QAction)
    assert actions
    assert all(strip_emoji(a.text()) == a.text()
               for a in actions if not a.isSeparator())


def test_c_menu_translates_to_english(window):
    from lightdb_studio.utils.i18n import i18n
    try:
        i18n.set_lang('en_US')
        window._retranslate_ui()
        query_texts = [a.text() for a in window.menuBar().actions()[3]
                       .menu().actions()]
        assert 'Execute Selection' in query_texts
        assert 'Execute Current Statement' in query_texts
        table_texts = [a.text() for a in window.menuBar().actions()[4]
                       .menu().actions()]
        assert 'Design Current Table...' in table_texts
    finally:
        i18n.set_lang('zh_CN')
        window._retranslate_ui()


def test_shortcut_help_accessible_table():
    _app()
    from PySide6.QtWidgets import QTableWidget
    from lightdb_studio.ui.shortcut_help import ShortcutHelpDialog
    dialog = ShortcutHelpDialog()
    try:
        table = dialog.findChild(QTableWidget)
        assert table.accessibleName()
        assert table.accessibleDescription()
    finally:
        dialog.close()


def test_edit_menu_has_standard_actions(window):
    edit_menu = window.menuBar().actions()[1].menu()
    texts = [a.text() for a in edit_menu.actions()]
    for expected in ('撤销', '重做', '剪切', '复制', '粘贴', '全选',
                     '查找', '替换', '跳转到行', '注释/取消注释',
                     '复制当前行', '上移一行', '下移一行'):
        assert expected in texts, texts


def test_category_pages_keep_one_tab(window):
    from lightdb_studio.ui.category_pages import CategoryListPage
    window._select_navicat_category('用户')
    window._select_navicat_category('报表')
    window._select_navicat_category('备份')
    window._select_navicat_category('计划')
    category_tabs = [window.tabs.tabText(i)
                     for i in range(window.tabs.count())
                     if isinstance(window.tabs.widget(i), CategoryListPage)]
    assert category_tabs == ['计划'], category_tabs
    assert window.tabs.currentWidget() is not None


def test_recent_connections_and_sql_menus(window):
    from lightdb_studio.config import ConnectionInfo
    window.config.connections = [ConnectionInfo(
        name='最近连接A', host='127.0.0.1', port=1)]
    window.settings.recent_connections = ['最近连接A']
    window._fill_recent_connections_menu(window._recent_conn_menu)
    conn_texts = [a.text() for a in window._recent_conn_menu.actions()]
    assert conn_texts == ['最近连接A']

    window.history.add('SELECT 42', '最近连接A', True, 1.0)
    window._fill_recent_sql_menu(window._recent_sql_menu)
    sql_texts = [a.text() for a in window._recent_sql_menu.actions()]
    assert any('SELECT 42' in text for text in sql_texts), sql_texts


def test_remember_recent_connection_unique_and_ordered(window):
    window._remember_recent_connection('A')
    window._remember_recent_connection('B')
    window._remember_recent_connection('A')
    assert window.settings.recent_connections[:2] == ['A', 'B']
    assert window.settings.recent_connections.count('A') == 1


def test_backup_page_quick_actions(window):
    window._select_navicat_category('备份')
    page = window.tabs.currentWidget()
    assert page is not None
    assert '初始化基线…' in page._action_buttons
    assert '恢复…' in page._action_buttons
    assert page._action_buttons['初始化基线…'].isEnabled()


def test_window_list_menu(window):
    window._fill_window_list_menu(window._window_list_menu)
    texts = [a.text() for a in window._window_list_menu.actions()]
    assert any(text.startswith('标签:') for text in texts), texts


def test_layout_preset_roundtrip(window):
    assert window._save_layout_to_preset('测试布局') is True
    window._fill_layout_menu(window._layout_restore_menu)
    names = [a.text() for a in window._layout_restore_menu.actions()]
    assert '测试布局' in names, names
    assert window._restore_layout_preset('测试布局') is True


def test_object_tree_batch_selection_and_menu(window):
    from lightdb_studio.ui.object_tree_model import ObjectTreeItem
    from PySide6.QtCore import Qt
    tree = window.object_tree
    parent = ObjectTreeItem(tree.tree)
    first = tree._add_table_node(parent, 'c', 'd', 't1')
    second = tree._add_table_node(parent, 'c', 'd', 't2')
    tree.tree.setCurrentItem(first)
    first.setSelected(True)
    second.setSelected(True)
    assert tree._batch_table_names(first) == ['t1', 't2']
    menu, _handlers = tree.build_context_menu(first)
    texts = [a.text() for a in menu.actions()]
    assert any('批量删除 2 张表' in text for text in texts), texts
    assert any('批量生成 SELECT' in text for text in texts), texts
    assert tree.tree.selectionMode().name == 'ExtendedSelection'


def test_generated_table_sql_is_database_qualified(window):
    from lightdb_studio.ui.object_tree_model import ObjectTreeItem
    tree = window.object_tree
    parent = ObjectTreeItem(tree.tree)
    item = tree._add_table_node(parent, 'c', 'shop', 'orders')
    tree.tree.setCurrentItem(item)
    got = []
    tree.new_query_requested.connect(got.append)
    menu, handlers = tree.build_context_menu(item)
    action = next(a for a in menu.actions() if a.text().startswith(
        '生成 SELECT'))
    handlers[action]()
    assert got == ['SELECT * FROM `shop`.`orders` LIMIT 200']


def test_object_tree_group_nodes_and_filter(window):
    from PySide6.QtCore import Qt
    from lightdb_studio.config import ConnectionInfo
    from lightdb_studio.ui.object_tree import NODE_CONN, NODE_CONN_GROUP

    class FakeConn:
        def __init__(self, info):
            self.config = info

        def query(self, _sql):
            return [], []

        def close(self):
            pass

    info = ConnectionInfo(name='生产库', group='生产')
    window.object_tree.add_connection(info, FakeConn(info))
    try:
        tree = window.object_tree
        groups = [tree.tree.topLevelItem(i) for i in range(
            tree.tree.topLevelItemCount())
            if tree.tree.topLevelItem(i).data(0, Qt.UserRole)
            and tree.tree.topLevelItem(i).data(0, Qt.UserRole)[0]
            == NODE_CONN_GROUP]
        assert groups, '应存在生产分组节点'
        group_item = groups[0]
        assert group_item.childCount() == 1
        assert group_item.child(0).data(0, Qt.UserRole)[0] == NODE_CONN
        assert tree.group_filter.findData('生产') >= 0
        tree._set_group_filter('生产')
        assert not group_item.isHidden()
        assert not group_item.child(0).isHidden()
        tree._set_group_filter('__none__')
        assert group_item.isHidden()
    finally:
        window.object_tree.remove_connection('生产库')


def test_scheduled_backup_incr_prunes_keep(window, tmp_path, monkeypatch):
    from types import SimpleNamespace
    from lightdb_studio.ui import backup_center as bc
    data_dir = tmp_path / 'data'
    data_dir.mkdir()
    chain = tmp_path / 'chains' / 'chain_1'
    chain.mkdir(parents=True)
    monkeypatch.setattr(bc, 'load_backup_root', lambda: str(tmp_path / 'chains'))
    monkeypatch.setattr(bc, 'list_chains', lambda root: {
        'ok': True, 'chains': [{'name': 'chain_1', 'path': str(chain)}]})
    calls = []

    def fake_run(action, **kwargs):
        calls.append(action)
        return {'ok': True, 'stdout': action}

    monkeypatch.setattr(bc, 'run_chain_cli', fake_run)
    job = SimpleNamespace(
        backup_data_dir=str(data_dir), backup_root='',
        backup_action='incr', backup_keep=3)
    result = window._run_scheduled_backup(job)
    assert result['ok'] is True
    assert calls == ['incr', 'prune']


def test_shortcut_help_lists_shortcuts():
    _app()
    from lightdb_studio.ui.shortcut_help import ShortcutHelpDialog
    dialog = ShortcutHelpDialog({'run': 'F5'})
    try:
        from PySide6.QtWidgets import QTableWidget
        table = dialog.findChild(QTableWidget)
        assert table is not None
        assert table.rowCount() >= 10
        values = [table.item(row, 1).text()
                  for row in range(table.rowCount())]
        assert 'F5' in values
    finally:
        dialog.close()


def test_main_window_close_cancels_object_tree_workers(window, monkeypatch):
    calls = []
    monkeypatch.setattr(
        window.object_tree, 'shutdown_workers',
        lambda: calls.append(True))
    window.close()
    assert calls, '主窗口关闭未清理对象树后台 worker'
