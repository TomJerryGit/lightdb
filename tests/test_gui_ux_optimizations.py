"""GUI 体验优化回归（2026-12-03）。

* 连接对话框：新建时探测本机常见端口并自动填入（避免"端口填错连不上"）；
* AI 设置：一键检测本机 Ollama 模型，填入并提示；无模型时给 pull 指引。
"""
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

pytest.importorskip('PySide6')

from PySide6.QtWidgets import QApplication

from lightdb_studio.core.ai_integration import AIConfig
from lightdb_studio.ui import ai_chat as ac
from lightdb_studio.ui import connection_dialog as cd

_QT_APP = None


def _app():
    global _QT_APP
    _QT_APP = QApplication.instance() or _QT_APP or QApplication([])
    return _QT_APP


def test_connection_dialog_autodetects_local_port(monkeypatch):
    _app()
    monkeypatch.setenv('LIGHTDB_DIALOG_AUTODETECT', '1')
    monkeypatch.setattr(cd, '_probe_port',
                        lambda host, port, timeout=0.12: False)
    monkeypatch.setattr(cd, 'detect_local_lightdb_port',
                        lambda host='127.0.0.1', ports=(8899, 8898, 8888): 8999)
    monkeypatch.setattr(cd.ConnectionDialog, '_LAST_FORM', {})
    dialog = cd.ConnectionDialog()
    try:
        assert dialog.port_spin.value() == 8999
        assert '8999' in dialog.detect_hint.text()
    finally:
        dialog.close()


def test_connection_dialog_no_detection_keeps_port(monkeypatch):
    _app()
    monkeypatch.setenv('LIGHTDB_DIALOG_AUTODETECT', '1')
    monkeypatch.setattr(cd, '_probe_port',
                        lambda host, port, timeout=0.12: False)
    monkeypatch.setattr(cd, 'detect_local_lightdb_port',
                        lambda host='127.0.0.1', ports=(8899, 8898, 8888): None)
    monkeypatch.setattr(cd.ConnectionDialog, '_LAST_FORM', {})
    dialog = cd.ConnectionDialog()
    try:
        assert dialog.port_spin.value() == 8899
        assert dialog.detect_hint.text() == ''
    finally:
        dialog.close()


def test_ai_settings_detects_ollama_models(monkeypatch):
    _app()
    monkeypatch.setattr(ac, 'list_ollama_models',
                        lambda base_url='', timeout=2.0: ['llama3.2:1b',
                                                          'qwen2.5:1.5b'])
    dialog = ac.AIConfigDialog(AIConfig(provider='ollama', model='llama3'))
    try:
        dialog._detect_models()
        assert dialog.model_edit.text() == 'llama3.2:1b'
        assert 'qwen2.5:1.5b' in dialog.model_hint.text()
    finally:
        dialog.close()


def test_ai_settings_detect_without_models_gives_pull_hint(monkeypatch):
    _app()
    monkeypatch.setattr(ac, 'list_ollama_models',
                        lambda base_url='', timeout=2.0: [])
    dialog = ac.AIConfigDialog(AIConfig(provider='ollama', model='llama3'))
    try:
        dialog._detect_models()
        assert 'ollama pull' in dialog.model_hint.text()
    finally:
        dialog.close()


def test_cursor_status_text_reports_line_column_and_selection():
    _app()
    from PySide6.QtGui import QTextCursor
    from PySide6.QtWidgets import QPlainTextEdit

    from lightdb_studio.ui.main_window import cursor_status_text

    editor = QPlainTextEdit()
    editor.setPlainText('SELECT 1;\nFROM demo_orders')
    cursor = editor.textCursor()
    cursor.movePosition(QTextCursor.End)
    editor.setTextCursor(cursor)
    assert cursor_status_text(editor).startswith('Ln 2, Col ')

    cursor = editor.textCursor()
    cursor.movePosition(QTextCursor.Start)
    cursor.movePosition(QTextCursor.Down)
    cursor.movePosition(QTextCursor.EndOfLine, QTextCursor.KeepAnchor)
    editor.setTextCursor(cursor)
    assert cursor_status_text(editor).startswith('Ln 2, Col 1')
    assert '选中' in cursor_status_text(editor)
    editor.close()


def test_ai_quick_action_prefers_selected_sql():
    _app()
    from PySide6.QtGui import QTextCursor
    from PySide6.QtWidgets import QPlainTextEdit

    from lightdb_studio.ui.ai_chat import AIChatPanel

    panel = AIChatPanel()
    editor = QPlainTextEdit()
    editor.setPlainText('SELECT 1;\nSELECT 2;')
    cursor = editor.textCursor()
    cursor.movePosition(QTextCursor.Start)
    cursor.movePosition(QTextCursor.Down)
    cursor.movePosition(QTextCursor.EndOfLine, QTextCursor.KeepAnchor)
    editor.setTextCursor(cursor)

    class _FakeWindow:
        def _current_widgets(self):
            return editor, None

    panel.window = lambda: _FakeWindow()
    try:
        assert panel._get_editor_sql() == 'SELECT 2;'
    finally:
        panel.close()
        editor.close()


def test_query_history_tooltip_shows_full_sql():
    _app()
    from lightdb_studio.ui.query_history import QueryHistoryPanel

    sql = 'SELECT ' + ', '.join(str(i) for i in range(40)) + ' FROM t;'

    class _FakeHistory:
        def recent(self, n):
            return [{'ts': 0, 'sql': sql, 'success': True}]

        def search(self, text):
            return []

        def clear(self):
            pass

    panel = QueryHistoryPanel(_FakeHistory())
    try:
        assert panel.list_widget.item(0).toolTip() == sql
    finally:
        panel.close()


def test_object_tree_shows_empty_hint_without_connections():
    _app()
    from lightdb_studio.ui.object_tree import ObjectTree

    tree = ObjectTree()
    try:
        assert tree.connections == {}
        assert not tree.empty_hint.isHidden()
        assert '未连接' in tree.empty_hint.text()
    finally:
        tree.close()


def test_result_table_ctrl_c_copies_selection():
    _app()
    from PySide6.QtGui import QKeySequence, QShortcut
    from PySide6.QtWidgets import QApplication, QTableWidgetSelectionRange

    from lightdb_studio.ui.result_table import ResultTable

    table = ResultTable()
    try:
        shortcuts = table.table.findChildren(QShortcut)
        assert any(s.key() == QKeySequence.Copy for s in shortcuts)
        table.show_result(['id', 'name'], [[1, 'a'], [2, 'b']])
        table.table.clearSelection()
        table.table.setRangeSelected(
            QTableWidgetSelectionRange(0, 1, 0, 1), True)
        copied = table.copy_selection()
        assert copied == 'a'
        assert QApplication.clipboard().text() == 'a'
    finally:
        table.close()


def test_ai_stop_discards_late_answer():
    _app()
    from lightdb_studio.ui.ai_chat import AIChatPanel

    panel = AIChatPanel()
    saved = {}

    class _SlowClient:
        def is_enabled(self):
            return True

        def chat(self, messages, schema, on_done, on_error):
            saved['done'] = on_done

    panel.client = _SlowClient()
    panel.input_edit.setPlainText('hi')
    panel._send()
    try:
        assert panel.stop_btn.isEnabled()
        panel._stop_generation()
        assert not panel.stop_btn.isEnabled()
        saved['done']('late answer')
        _QT_APP.processEvents()
        text = panel.chat_view.toPlainText()
        assert 'late answer' not in text
        assert '已停止等待' in text
    finally:
        panel.close()


def test_result_table_copy_column_names_and_sql_literals():
    _app()
    from PySide6.QtWidgets import QTableWidgetSelectionRange

    from lightdb_studio.ui.result_table import ResultTable

    table = ResultTable()
    try:
        table.show_result(['id', 'name'], [[1, 'a'], [2, 'b']])
        table.table.clearSelection()
        table.table.setRangeSelected(
            QTableWidgetSelectionRange(0, 0, 1, 1), True)
        assert table.copy_column_names() == 'id, name'
        assert table.copy_as_sql_literals() == "1, 'a', 2, 'b'"
    finally:
        table.close()


def test_object_tree_filter_reports_match_count():
    _app()
    from PySide6.QtCore import Qt
    from lightdb_studio.ui.object_tree_model import ObjectTreeItem

    from lightdb_studio.ui.object_tree import (
        NODE_CONN,
        NODE_DB,
        NODE_TABLE,
        NODE_TABLE_FOLDER,
        ObjectTree,
    )

    tree = ObjectTree()
    try:
        conn = ObjectTreeItem(tree.tree)
        conn.setData(0, Qt.UserRole, (NODE_CONN, 'demo'))
        db = ObjectTreeItem(conn)
        db.setData(0, Qt.UserRole, (NODE_DB, 'default'))
        folder = ObjectTreeItem(db)
        folder.setData(0, Qt.UserRole, (NODE_TABLE_FOLDER, '表'))
        for name in ('alpha', 'beta'):
            node = ObjectTreeItem(folder)
            node.setData(0, Qt.UserRole, (NODE_TABLE, name))
        tree._filter_text = 'alp'
        tree._apply_filter_now()
        assert '匹配 1 张表' in tree.refresh_status_label.text()
    finally:
        tree.close()


def test_query_history_fail_only_filter():
    _app()
    from lightdb_studio.ui.query_history import QueryHistoryPanel

    entries = [
        {'ts': 1, 'sql': 'SELECT 1;', 'success': True, 'conn': 'A'},
        {'ts': 2, 'sql': 'SELECT bad;', 'success': False, 'conn': 'B'},
    ]

    class _FakeHistory:
        def recent(self, n):
            return list(entries)

        def search(self, text):
            return [e for e in entries if text in e['sql']]

        def clear(self):
            pass

    panel = QueryHistoryPanel(_FakeHistory())
    try:
        assert panel.list_widget.count() == 2
        panel.fail_only.setChecked(True)
        assert panel.list_widget.count() == 1
        assert 'SELECT bad;' in panel.list_widget.item(0).text()
        panel.fail_only.setChecked(False)
        assert panel.conn_combo.findData('A') >= 0
        panel.conn_combo.setCurrentIndex(panel.conn_combo.findData('A'))
        assert panel.list_widget.count() == 1
        assert 'SELECT 1;' in panel.list_widget.item(0).text()
    finally:
        panel.close()


def test_result_table_copy_as_update_set():
    _app()
    from PySide6.QtWidgets import QTableWidgetSelectionRange

    from lightdb_studio.ui.result_table import ResultTable

    table = ResultTable()
    try:
        table.show_result(['id', 'name'], [[1, 'a'], [2, 'b']])
        table.table.clearSelection()
        table.table.setRangeSelected(
            QTableWidgetSelectionRange(0, 0, 0, 1), True)
        assert table.copy_as_update_set() == "id = 1, name = 'a'"
    finally:
        table.close()


def test_ai_prompt_templates_roundtrip(tmp_path, monkeypatch):
    from lightdb_studio.core import ai_prompts

    monkeypatch.setattr(ai_prompts, 'PROMPT_FILE',
                        tmp_path / 'ai_prompts.json')
    assert 'SELECT 1' in ai_prompts.render_prompt('explain', 'SELECT 1')
    assert ai_prompts.save_prompts({
        'explain': '解释：',
        'optimize': '优化：{sql}',
        'index': '',
    })
    saved = ai_prompts.load_prompts()
    assert saved['optimize'] == '优化：{sql}'
    assert ai_prompts.render_prompt('optimize', 'X') == '优化：X'
    # 没有 {sql} 占位时自动追加，保证 AI 一定拿到 SQL
    assert ai_prompts.render_prompt('explain', 'X').endswith('\n\nX')


def test_ribbon_customize_dialog_reports_hidden_and_order():
    _app()
    from PySide6.QtCore import Qt

    from lightdb_studio.ui.toolbar import RibbonActionSpec, RibbonCustomizeDialog

    specs = [
        RibbonActionSpec('a', 'A', 'A', lambda: None, group='连接'),
        RibbonActionSpec('b', 'B', 'B', lambda: None, group='表'),
    ]
    dialog = RibbonCustomizeDialog(
        specs, hidden=['b'], group_order=['表', '连接'])
    try:
        assert dialog.result_group_order() == ['表', '连接']
        assert dialog.hidden_actions() == ['b']
        for i in range(dialog.tree.topLevelItemCount()):
            top = dialog.tree.topLevelItem(i)
            for j in range(top.childCount()):
                top.child(j).setCheckState(0, Qt.Unchecked)
        assert set(dialog.hidden_actions()) == {'a', 'b'}
    finally:
        dialog.close()


def test_settings_roundtrip_ribbon_customization(tmp_path, monkeypatch):
    from lightdb_studio import config as cfg

    monkeypatch.setattr(cfg, 'SETTINGS_FILE', tmp_path / 'settings.json')
    settings = cfg.Settings()
    settings.hidden_ribbon_actions = ['execute', 'explain']
    settings.ribbon_group_order = ['查询', '连接']
    settings.save()
    loaded = cfg.Settings.load()
    assert loaded.hidden_ribbon_actions == ['execute', 'explain']
    assert loaded.ribbon_group_order == ['查询', '连接']


def test_navicat_theme_registered_and_runtime_tokens():
    _app()
    from lightdb_studio.ui.theme import (
        DESIGN_TOKENS, THEMES, apply_theme, theme_color, theme_qss,
        theme_tokens)

    assert 'navicat' in THEMES
    colors = theme_tokens('navicat')['colors']
    assert colors['bg'] == '#ffffff'
    assert colors['accent'] == '#1677ff'
    assert 'QToolBar#RibbonBar' in theme_qss('navicat')
    assert 'QStatusBar' in theme_qss('navicat')
    assert 'QTabBar::close-button:hover' in theme_qss('navicat')
    assert DESIGN_TOKENS['ribbon_button']['min_height'] <= 52
    app = _QT_APP
    apply_theme(app, 'navicat')
    try:
        assert theme_color('bg') == '#ffffff'
        assert theme_color('accent') == '#1677ff'
    finally:
        apply_theme(app, 'dark')


def test_object_tree_uses_monochrome_icons_without_emoji():
    _app()
    from lightdb_studio.ui.object_tree import (
        NODE_DB, NODE_TABLE, ObjectTree, mono_tree_icon)

    assert not mono_tree_icon(NODE_DB).isNull()
    assert not mono_tree_icon(NODE_TABLE).isNull()
    tree = ObjectTree()
    try:
        assert tree.tree.iconSize().width() == 16
        parent = tree.tree.invisibleRootItem()
        node = tree._add_table_node(parent, 'demo', 'default', 'demo_orders')
        assert node.text(0) == 'demo_orders'
        assert not node.icon(0).isNull()
        assert '📋' not in node.text(0)
    finally:
        tree.close()


def test_result_table_header_is_compact():
    _app()
    from lightdb_studio.ui.result_table import ResultTable

    table = ResultTable()
    try:
        assert table.table.horizontalHeader().height() == 24
        assert table.table.verticalHeader().defaultSectionSize() == 20
        assert table.virtual_view.horizontalHeader().height() == 24
    finally:
        table.close()


def test_ribbon_uses_compact_navicat_layout():
    _app()
    from PySide6.QtCore import Qt

    from lightdb_studio.ui.toolbar import RibbonActionSpec, RibbonBar

    ribbon = RibbonBar([
        RibbonActionSpec('a', 'A', 'A', lambda: None, group='连接')])
    try:
        assert ribbon.iconSize().width() == 16
        assert ribbon.toolButtonStyle() == Qt.ToolButtonTextBesideIcon
        button = ribbon.button('a')
        assert button.minimumHeight() <= 32
        assert ribbon.groups == ['连接']
    finally:
        ribbon.close()


def test_ribbon_overflow_menu_on_narrow_width():
    _app()
    from lightdb_studio.ui.toolbar import RibbonActionSpec, RibbonBar

    specs = [
        RibbonActionSpec(f'a{i}', f'动作{i}', f'动作{i}', lambda: None,
                         group=f'组{i}')
        for i in range(8)
    ]
    ribbon = RibbonBar(specs)
    try:
        ribbon.resize(240, 50)
        ribbon.show()
        _QT_APP.processEvents()
        ribbon._update_overflow()
        assert ribbon._hidden_groups, '窄窗口应隐藏部分分组'
        assert ribbon._overflow_btn.isVisible()
        ribbon._populate_overflow_menu()
        assert not ribbon._overflow_btn.menu().isEmpty()

        ribbon.resize(1500, 50)
        _QT_APP.processEvents()
        ribbon._update_overflow()
        assert not ribbon._hidden_groups
        assert not ribbon._overflow_btn.isVisible()
    finally:
        ribbon.close()


def test_ribbon_show_group_hides_other_context_groups():
    _app()
    from lightdb_studio.ui.toolbar import RibbonActionSpec, RibbonBar

    ribbon = RibbonBar([
        RibbonActionSpec('conn', '连接', '连接', lambda: None, group='连接'),
        RibbonActionSpec('table', '表', '表', lambda: None, group='表'),
    ])
    try:
        ribbon.show()
        _QT_APP.processEvents()
        ribbon.show_group('表')
        assert not ribbon.group_frames['连接'].isVisible()
        assert not ribbon._group_actions['连接'].isVisible()
        assert ribbon.group_frames['表'].isVisible()
        assert ribbon._group_actions['表'].isVisible()
    finally:
        ribbon.close()


def test_table_list_widget_shows_metadata_and_double_click():
    _app()
    from types import SimpleNamespace

    from lightdb_studio.ui.table_list import TableListWidget

    class _FakeConn:
        config = SimpleNamespace(database='default')

        def get_tables(self):
            return ['orders', 'customers']

        def query(self, sql):
            if 'information_schema.tables' in sql:
                return (['TABLE_NAME', 'ENGINE', 'TABLE_ROWS',
                         'TABLE_COMMENT'],
                        [['orders', 'InnoDB', 60, '订单'],
                         ['customers', 'InnoDB', 20, '客户']])
            return (['COUNT(*)'], [[1]])

    widget = TableListWidget()
    activated = []
    widget.table_activated.connect(activated.append)
    try:
        widget.refresh(_FakeConn(), async_load=False)
        assert widget.table.rowCount() == 2
        assert widget.table.item(0, 0).text() in ('orders', 'customers')
        assert widget.table.item(0, 1).text() in ('60', '20')
        assert not widget.table.item(0, 0).icon().isNull()
        widget._on_double_click(0, 0)
        assert activated == [widget.table.item(0, 0).text()]
    finally:
        widget.close()


def test_table_list_context_menu_signals():
    _app()
    from lightdb_studio.ui.table_list import TableListWidget

    widget = TableListWidget()
    opened, designed, deleted = [], [], []
    widget.table_activated.connect(opened.append)
    widget.design_table_requested.connect(designed.append)
    widget.table_delete_requested.connect(deleted.append)
    try:
        menu = widget.build_context_menu('demo_orders')
        actions = {a.text(): a for a in menu.actions() if not a.isSeparator()}
        assert all(not a.icon().isNull() for a in actions.values())
        actions['打开数据'].trigger()
        actions['设计表'].trigger()
        actions['删除表…'].trigger()
        assert opened == ['demo_orders']
        assert designed == ['demo_orders']
        assert deleted == ['demo_orders']
    finally:
        widget.close()


def test_table_list_state_persistence(tmp_path, monkeypatch):
    _app()
    from lightdb_studio.ui.table_list import TableListWidget

    monkeypatch.setattr(TableListWidget, 'state_path',
                        tmp_path / 'table_list.json')
    first = TableListWidget()
    try:
        first.filter_edit.setText('orders')
        first.table.setColumnWidth(0, 321)
        first.save_state()
    finally:
        first.close()
    second = TableListWidget()
    try:
        assert second.filter_edit.text() == 'orders'
        assert second.table.columnWidth(0) == 321
    finally:
        second.close()


def test_navicat_category_bar_selects_group():
    _app()
    from lightdb_studio.ui.toolbar import NavicatCategoryBar

    bar = NavicatCategoryBar([
        ('连接', '连接', 'new_connection'),
        ('表', '表', 'new_table'),
    ])
    try:
        assert set(bar.buttons) == {'连接', '表'}
        bar.select('表')
        assert bar.buttons['表'].property('navSelected') is True
        assert bar.buttons['连接'].property('navSelected') is False
        assert not bar.buttons['表'].icon().isNull()
    finally:
        bar.close()


def test_navicat_category_bar_overflow_on_narrow_width():
    _app()
    from lightdb_studio.ui.toolbar import NavicatCategoryBar, category_icon

    names = ['连接', '用户', '表', '视图', '查询', '报表', '备份',
             '计划', '模型', '工具']
    bar = NavicatCategoryBar([(n, n, 'view') for n in names])
    try:
        for kind in ('user', 'report', 'backup', 'schedule', 'model'):
            assert not category_icon(kind).isNull()
        bar.resize(260, 70)
        bar.show()
        _QT_APP.processEvents()
        bar._update_overflow()
        assert bar._hidden_categories
        assert bar._overflow_btn.isVisible()
        bar._populate_overflow_menu()
        assert not bar._overflow_btn.menu().isEmpty()

        bar.resize(1200, 70)
        _QT_APP.processEvents()
        bar._update_overflow()
        assert not bar._hidden_categories
        assert not bar._overflow_btn.isVisible()
    finally:
        bar.close()


def test_navicat_category_bar_keyboard_left_right():
    _app()
    from lightdb_studio.ui.toolbar import NavicatCategoryBar

    bar = NavicatCategoryBar([
        ('连接', '连接', 'view'),
        ('表', '表', 'view'),
        ('查询', '查询', 'view'),
    ])
    selected = []
    bar.category_selected.connect(selected.append)
    try:
        bar.select('连接')
        bar._move_category(1)
        bar._move_category(1)
        bar._move_category(1)
        assert selected == ['表', '查询', '连接']
        assert bar._current_group == '连接'
    finally:
        bar.close()


def _wcag_ratio(foreground, background):
    def luminance(color):
        value = color.lstrip('#')
        channels = [int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        channels = [c / 12.92 if c <= 0.03928
                    else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return (0.2126 * channels[0] + 0.7152 * channels[1]
                + 0.0722 * channels[2])

    first, second = luminance(foreground), luminance(background)
    high, low = max(first, second), min(first, second)
    return (high + 0.05) / (low + 0.05)


def test_dark_theme_category_and_header_contrast():
    _app()
    from lightdb_studio.ui.theme import theme_tokens

    for theme in ('dark', 'navicat', 'light', 'highcontrast'):
        colors = theme_tokens(theme)['colors']
        assert _wcag_ratio(colors['category_fg'], colors['bg']) >= 4.5, (
            theme, 'category')
        assert _wcag_ratio(colors['header_fg'], colors['panel']) >= 4.5, (
            theme, 'header')


def test_toast_is_non_modal():
    _app()
    from PySide6.QtWidgets import QWidget

    from lightdb_studio.ui.toast import show_toast

    window = QWidget()
    window.resize(400, 300)
    window.show()
    try:
        toast = show_toast(window, '已复制表名: demo_orders')
        assert toast is not None
        assert toast.isVisible()
        assert 'demo_orders' in toast.text()
        assert toast.parent() is window
    finally:
        window.close()


def test_information_schema_table_opens_as_query():
    _app()
    from lightdb_studio.ui.main_window import MainWindow

    sql = MainWindow._information_schema_sql('COLUMNS')
    assert sql == 'SELECT * FROM information_schema.`COLUMNS` LIMIT 200'


def test_user_management_sql_validates_password_and_grant_scope():
    _app()
    from lightdb_studio.ui.main_window import UserManagementDialog

    class _FakeConn:
        def query(self, _sql):
            raise RuntimeError('mysql.user 不存在')

    dialog = UserManagementDialog(_FakeConn())
    try:
        dialog.name_edit.setText('app_user')
        dialog.host_edit.setText('localhost')
        dialog.pwd_edit.setText('abc')
        assert dialog.generate_sql() == ''
        assert '6' in dialog.result_label.text()

        dialog.pwd_edit.setText('secret1')
        dialog.db_edit.setText('')
        sql = dialog.generate_sql()
        assert 'GRANT SELECT ON * TO' in sql
        assert '*.*' not in sql

        dialog.db_edit.setText('default')
        sql = dialog.generate_sql()
        assert 'GRANT SELECT ON `default`.* TO' in sql
    finally:
        dialog.close()


def test_query_session_restore_roundtrip(tmp_path, monkeypatch):
    _app()
    import lightdb_studio.config as cfg_mod
    import lightdb_studio.ui.main_window as mw

    monkeypatch.setattr(cfg_mod, 'CONFIG_DIR', tmp_path / 'cfg')
    monkeypatch.setattr(cfg_mod, 'CONFIG_FILE',
                        tmp_path / 'cfg' / 'connections.json')
    monkeypatch.setattr(cfg_mod, 'SETTINGS_FILE',
                        tmp_path / 'cfg' / 'settings.json')
    monkeypatch.setattr(mw, 'SESSION_FILE', tmp_path / 'session.json')
    cfg = cfg_mod.AppConfig()
    cfg.settings.auto_connect = False
    cfg.settings.restore_tabs = True

    first = mw.MainWindow(cfg)
    first.do_startup_restore = lambda: None
    try:
        index = first._add_new_query_tab(auto_switch=False)
        editor = first.tabs.widget(index).widget(0)
        editor.set_sql('SELECT 42')
        first.tabs.setTabText(index, '会话测试')
        first._save_session()
    finally:
        first.close()

    second = mw.MainWindow(cfg)
    second.do_startup_restore = lambda: None
    try:
        assert second._restore_session_tabs() >= 1
        texts = []
        for index in range(second.tabs.count()):
            widget = second.tabs.widget(index)
            if widget is not None and widget.widget(0) is not None:
                texts.append(widget.widget(0).toPlainText())
        assert 'SELECT 42' in texts
    finally:
        second.close()


def test_command_palette_filters_and_executes():
    _app()
    from lightdb_studio.ui.command_palette import Command, CommandPalette

    calls = []
    palette = CommandPalette()
    palette.set_commands([
        Command('新建查询', 'Ctrl+N', callback=lambda: calls.append('query')),
        Command('打开表: demo_orders', callback=lambda: calls.append('table')),
        Command('切换到分类: 报表', callback=lambda: calls.append('report')),
    ])
    try:
        palette.search.setText('表')
        assert palette.visible_titles()[0] in (
            '打开表: demo_orders', '切换到分类: 报表')
        palette.search.setText('报表')
        assert palette.visible_titles() == ['切换到分类: 报表']
        palette.search.setText('xyz')
        assert palette.visible_titles() == []
        palette.search.clear()
        palette.list.setCurrentRow(0)
        palette._execute_current()
        _QT_APP.processEvents()
        assert calls == ['query']
    finally:
        palette.close()


def test_category_page_emits_double_click_key():
    _app()
    from lightdb_studio.ui.category_pages import CategoryListPage

    page = CategoryListPage('报表')
    keys = []
    page.activated.connect(keys.append)
    try:
        page.set_content('报表', ['名称'], [('模板A', ['模板A'])], 'hint')
        assert page.table.rowCount() == 1
        page._on_double_click(0, 0)
        assert keys == ['模板A']
    finally:
        page.close()


def test_main_window_ctrl_k_and_category_page(tmp_path, monkeypatch):
    _app()
    import lightdb_studio.config as cfg_mod
    from lightdb_studio.ui.main_window import MainWindow

    monkeypatch.setattr(cfg_mod, 'CONFIG_DIR', tmp_path / 'cfg')
    monkeypatch.setattr(cfg_mod, 'CONFIG_FILE',
                        tmp_path / 'cfg' / 'connections.json')
    monkeypatch.setattr(cfg_mod, 'SETTINGS_FILE',
                        tmp_path / 'cfg' / 'settings.json')
    cfg = cfg_mod.AppConfig()
    cfg.settings.auto_connect = False
    window = MainWindow(cfg)
    window.do_startup_restore = lambda: None
    try:
        assert window._command_palette_action.shortcut().toString() == 'Ctrl+K'
        assert window._menu_focus_action.shortcut().toString() == 'F10'
        window._ensure_toolbar()
        assert window._fallback_menu_btn is not None
        menu = window._fallback_menu_btn.menu()
        window._fill_fallback_menu(menu)
        titles = [a.text() for a in menu.actions()]
        assert any('文件' in title for title in titles)
        assert any('工具' in title for title in titles)
        window._select_navicat_category('报表')
        page = window.tabs.currentWidget()
        assert page is not None
        assert page.category == '报表'
        assert any(tab == '报表' for tab in
                   [window.tabs.tabText(i)
                    for i in range(window.tabs.count())])
    finally:
        window.close()


def test_object_tree_column_and_index_icons():
    _app()
    from lightdb_studio.ui.object_tree import (
        NODE_COLUMN, NODE_INDEX, mono_tree_icon)

    assert not mono_tree_icon(NODE_COLUMN).isNull()
    assert not mono_tree_icon(NODE_INDEX).isNull()


def test_object_tree_context_menu_icons_and_separators():
    _app()
    from PySide6.QtCore import Qt
    from lightdb_studio.ui.object_tree_model import ObjectTreeItem

    from lightdb_studio.ui.object_tree import NODE_TABLE, ObjectTree

    tree = ObjectTree()
    try:
        item = ObjectTreeItem(tree.tree)
        item.setData(0, Qt.UserRole, (NODE_TABLE, 'demo_orders'))
        item.setData(0, Qt.UserRole + 1,
                     {'conn': 'demo', 'db': 'default'})
        menu, handlers = tree.build_context_menu(item)
        actions = [a for a in menu.actions() if not a.isSeparator()]
        assert len(actions) >= 8
        assert all(not a.icon().isNull() for a in actions), (
            [a.text() for a in actions if a.icon().isNull()])
        assert sum(1 for a in menu.actions() if a.isSeparator()) >= 2
        assert handlers
    finally:
        tree.close()


def test_result_header_menu_icons_and_separators():
    _app()
    from lightdb_studio.ui.result_table import ResultTable

    table = ResultTable()
    try:
        table.show_result(['id', 'name'], [[1, 'a']])
        menu = table.build_header_menu(0)
        actions = [a for a in menu.actions() if not a.isSeparator()]
        assert actions
        assert all(not a.icon().isNull() for a in actions), (
            [a.text() for a in actions if a.icon().isNull()])
        assert sum(1 for a in menu.actions() if a.isSeparator()) >= 3
    finally:
        table.close()


def test_tab_close_other_and_all_helpers():
    _app()
    from PySide6.QtWidgets import QLabel, QTabWidget

    from lightdb_studio.ui.main_window import MainWindow

    window = MainWindow.__new__(MainWindow)
    window.tabs = QTabWidget()
    for i in range(3):
        window.tabs.addTab(QLabel(str(i)), str(i))
    calls = []
    window._close_tab = lambda idx: (calls.append(idx),
                                      window.tabs.removeTab(idx))
    window._close_other_tabs(1)
    assert calls == [2, 0]
    assert window.tabs.count() == 1

    added = []
    window._add_new_query_tab = lambda auto=True: added.append(auto)
    window._current_widgets = lambda: (None, None)
    calls.clear()
    window._close_all_tabs()
    assert calls == [0]
    assert added


def test_result_table_copy_as_where_in():
    _app()
    from PySide6.QtWidgets import QTableWidgetSelectionRange

    from lightdb_studio.ui.result_table import ResultTable

    table = ResultTable()
    try:
        table.show_result(['id', 'name'], [[1, 'a'], [2, 'b']])
        table.table.clearSelection()
        table.table.setRangeSelected(
            QTableWidgetSelectionRange(0, 1, 1, 1), True)
        assert table.copy_as_where_in() == "name IN ('a', 'b')"
    finally:
        table.close()
