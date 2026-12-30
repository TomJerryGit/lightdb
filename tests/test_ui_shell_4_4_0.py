"""v4.4.0 milestone 1: unified shell tokens, chrome and command palette."""
import os
from types import SimpleNamespace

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
        win.close()
        app.processEvents()


def test_semantic_tokens_and_shell_qss_are_present():
    from lightdb_studio.ui.theme import THEMES, theme_qss, theme_tokens
    required = {
        'surface', 'surface_alt', 'border_strong', 'success_fg', 'success_bg',
        'warning_fg', 'warning_bg', 'danger_fg', 'danger_bg', 'info_fg',
        'info_bg', 'neutral_fg', 'neutral_bg',
    }
    for name in THEMES:
        colors = theme_tokens(name)['colors']
        assert required <= set(colors), (name, required - set(colors))
    qss = theme_qss('navicat')
    for marker in (
            'QToolButton[role="iconButton"]', 'QLabel[chip="true"]',
            'QToolButton#statusCommandHint', 'QLineEdit[searchField="true"]',
            'QDialog#commandPalette', 'QLabel[chipTone="success"]',
            'QTabBar::tab:selected', 'QStatusBar::item'):
        assert marker in qss, marker


def test_icon_button_search_field_and_status_chip_components():
    app = qapp()
    from lightdb_studio.ui.design_system import (
        IconButton, SearchField, StatusChip,
    )
    button = IconButton('search', '查找', parent=None)
    field = SearchField('搜索…', '搜索命令')
    chip = StatusChip('demo', 'success')
    try:
        assert not button.icon().isNull()
        assert button.toolTip() == '查找'
        assert button.accessibleName() == '查找'
        assert button.property('role') == 'iconButton'
        assert field.placeholderText() == '搜索…'
        assert field.accessibleName() == '搜索命令'
        assert field.isClearButtonEnabled()
        assert len(field.actions()) >= 1
        assert chip.property('chip') is True
        assert chip.tone() == 'success'
        chip.setTone('danger')
        assert chip.tone() == 'danger'
        chip.setTone('unknown')
        assert chip.tone() == 'neutral'
        assert chip.text() == 'demo'
    finally:
        for widget in (button, field, chip):
            widget.close()
        app.processEvents()


def test_menu_bar_is_hidden_and_f10_opens_fallback_menu(window, monkeypatch):
    assert window.menuBar().isHidden()
    assert window._fallback_menu_btn is not None
    assert window._command_palette_action in window.actions()
    calls = []
    monkeypatch.setattr(
        window._fallback_menu_btn, 'showMenu',
        lambda: calls.append(True))
    window._menu_focus_action.trigger()
    assert calls, 'F10 应打开唯一的备用主菜单入口'


def test_tab_change_uses_current_connection_for_table_list(window, monkeypatch):
    from PySide6.QtWidgets import QWidget

    class FakeTableList(QWidget):
        def __init__(self):
            super().__init__()
            self.refreshed = []

        def refresh(self, conn):
            self.refreshed.append(conn)

    fake = SimpleNamespace(
        config=SimpleNamespace(
            name='demo', host='127.0.0.1', port=8898,
            user='root', database='default'),
        is_connected=lambda probe=False: True)
    monkeypatch.setattr(window, '_get_current_conn', lambda: fake)
    widget = FakeTableList()
    window._table_list_widget = widget
    index = window.tabs.addTab(widget, '表')
    window.tabs.setCurrentIndex(index)
    assert widget.refreshed and widget.refreshed[-1] is fake
    window.tabs.setCurrentIndex(0)


def test_status_chips_show_connection_db_and_command_hint(window):
    from lightdb_studio.ui.design_system import StatusChip
    from lightdb_studio.utils.i18n import i18n
    assert isinstance(window.conn_label, StatusChip)
    assert isinstance(window.db_label, StatusChip)
    assert window.command_hint.text() == i18n.t('status.command_hint')
    assert window.db_label.text() == i18n.t(
        'status.database_context').format(name=i18n.t('status.no_database'))
    assert window.conn_label.tone() == 'neutral'

    fake = SimpleNamespace(config=SimpleNamespace(
        name='demo', host='127.0.0.1', port=8898, database='default'))
    window._refresh_status_context(fake, True)
    assert window.db_label.text() == i18n.t(
        'status.database_context').format(name='default')
    assert window.db_label.tone() == 'info'
    assert window.conn_label.tone() == 'success'
    tooltip = window.tabs.tabToolTip(0)
    assert 'demo' in tooltip and 'default' in tooltip

    window._refresh_status_context(fake, False)
    assert window.db_label.tone() == 'neutral'
    assert window.conn_label.tone() == 'neutral'


def test_database_switched_refreshes_status_and_schema(window, monkeypatch):
    fake = SimpleNamespace(
        config=SimpleNamespace(
            name='demo', host='127.0.0.1', port=8898,
            user='root', database='default'),
        is_connected=lambda probe=False: True)
    monkeypatch.setattr(window, '_get_current_conn', lambda: fake)
    calls = []
    monkeypatch.setattr(
        window, '_refresh_schema_cache_async',
        lambda *a, **k: calls.append((a, k)))
    window.object_tree.database_switched.emit('default')
    assert calls, '数据库切换后应刷新 schema 缓存'
    assert window.db_label.tone() == 'info'
    assert 'default' in window.db_label.text()


def test_command_service_skips_menu_containers_and_finds_settings_by_keyword(
        window):
    from lightdb_studio.ui.command_palette import CommandPalette
    from lightdb_studio.ui.command_service import build_commands
    commands = build_commands(window)
    titles = [command.title for command in commands]
    assert '文件' not in titles and '编辑' not in titles
    assert any('settings' in command.keywords for command in commands)
    palette = CommandPalette(window)
    try:
        palette.set_commands(commands)
        palette.search.setText('settings')
        visible = palette.visible_titles()
        assert any('设置' in title for title in visible), visible[:5]
        palette.search.setText('zzz-no-such-command')
        assert palette.visible_titles() == []
        assert palette.list.isHidden()
        assert not palette.empty_label.isHidden()
    finally:
        palette.close()
        qapp().processEvents()


def test_fallback_menu_shares_actions_without_palette_duplicates(window):
    from lightdb_studio.ui.command_service import build_commands
    from lightdb_studio.utils.i18n import i18n
    from lightdb_studio.utils.text import strip_emoji
    before = build_commands(window)
    window._fill_fallback_menu(window._fallback_menu_btn.menu())
    # Rebuilding the fallback menu must not accumulate shared actions.
    window._fill_fallback_menu(window._fallback_menu_btn.menu())
    after = build_commands(window)
    assert [c.title for c in after] == [c.title for c in before]
    settings_title = strip_emoji(i18n.t('action.settings'))
    assert len([c for c in after if c.title == settings_title]) == 1


def test_command_service_adds_table_command_from_schema_cache(
        window, monkeypatch):
    from lightdb_studio.ui.command_service import build_commands
    from lightdb_studio.utils.i18n import i18n
    fake = SimpleNamespace(config=SimpleNamespace(
        name='demo', host='127.0.0.1', port=8898, user='root',
        database='default'))
    monkeypatch.setattr(window, '_get_current_conn', lambda: fake)
    window._schema_cache = {
        'tables': ['demo_orders'], 'columns': {}, 'ts': 0.0,
        'scope': window._schema_connection_scope(fake),
    }
    commands = build_commands(window)
    titles = [command.title for command in commands]
    expected = i18n.t('palette.open_table').format(table='demo_orders')
    assert expected in titles


def test_command_service_ignores_schema_cache_from_another_context(
        window, monkeypatch):
    from lightdb_studio.ui.command_service import build_commands
    fake = SimpleNamespace(config=SimpleNamespace(
        name='demo', host='127.0.0.1', port=8898, user='root',
        database='default'))
    monkeypatch.setattr(window, '_get_current_conn', lambda: fake)
    window._schema_cache = {
        'tables': ['stale_table'], 'columns': {}, 'ts': 0.0,
        'scope': ('other', '127.0.0.1', 8898, 'root', 'default'),
    }
    assert not any('stale_table' in c.title
                   for c in build_commands(window))
    window._schema_cache['scope'] = (
        window._schema_connection_scope(fake)[:-1] + ('old_db',))
    assert not any('stale_table' in c.title
                   for c in build_commands(window))


def test_command_palette_is_frameless_and_has_empty_state():
    from PySide6.QtCore import Qt
    from lightdb_studio.ui.command_palette import Command, CommandPalette
    from lightdb_studio.utils.i18n import i18n
    palette = CommandPalette()
    try:
        assert bool(palette.windowFlags() & Qt.FramelessWindowHint)
        assert palette.objectName() == 'commandPalette'
        palette.set_commands([Command('Alpha')])
        assert palette.empty_label.isHidden()
        assert not palette.list.isHidden()
        palette.search.setText('zzz')
        assert palette.list.isHidden()
        assert not palette.empty_label.isHidden()
        palette.search.setText('alp')
        assert palette.visible_titles() == ['Alpha']
        assert not palette.list.isHidden()
        palette.search.setText('')
        palette.set_commands([Command(f'Cmd {i}') for i in range(250)])
        assert palette.list.count() == 200
        assert palette.count_label.text() == i18n.t(
            'palette.count').format(count=200)
    finally:
        palette.close()
        qapp().processEvents()
