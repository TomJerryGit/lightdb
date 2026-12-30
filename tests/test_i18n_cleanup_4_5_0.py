"""v4.5.0: English command palette must not expose hardcoded Chinese actions."""
import os
import re

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('LIGHTDB_ALLOW_EMPTY_PASSWORD', '1')

import pytest

CJK = re.compile(r'[\u4e00-\u9fff]')


def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _populate_lazy_menus(win):
    for attr, fn in (
            ('_recent_conn_menu', '_fill_recent_connections_menu'),
            ('_recent_sql_menu', '_fill_recent_sql_menu'),
            ('_layout_restore_menu', '_fill_layout_menu'),
            ('_window_list_menu', '_fill_window_list_menu')):
        menu = getattr(win, attr, None)
        if menu is not None:
            getattr(win, fn)(menu)
    win._fill_fallback_menu(win._fallback_menu_btn.menu())


def _titles(win):
    from lightdb_studio.ui.command_service import build_commands
    return [c.title for c in build_commands(win)]


@pytest.fixture
def window_en(tmp_path, monkeypatch):
    app = qapp()
    monkeypatch.setenv('HOME', str(tmp_path / 'home'))
    monkeypatch.setenv('USERPROFILE', str(tmp_path / 'home'))
    monkeypatch.setenv('LIGHTDB_STUDIO_LAYOUT_DIR', str(tmp_path / 'layout'))
    import lightdb_studio.config as cfg_mod
    from lightdb_studio.ui.main_window import MainWindow
    from lightdb_studio.utils.i18n import i18n
    monkeypatch.setattr(cfg_mod, 'CONFIG_DIR', tmp_path / 'cfg')
    monkeypatch.setattr(cfg_mod, 'CONFIG_FILE',
                        tmp_path / 'cfg' / 'connections.json')
    monkeypatch.setattr(cfg_mod, 'SETTINGS_FILE',
                        tmp_path / 'cfg' / 'settings.json')
    cfg = cfg_mod.AppConfig()
    cfg.settings.auto_connect = False
    cfg.settings.language = 'en_US'
    i18n.set_lang('en_US')
    win = MainWindow(cfg)
    win.do_startup_restore = lambda: None
    win._ensure_toolbar()
    try:
        yield win
    finally:
        win.close()
        app.processEvents()
        i18n.set_lang('zh_CN')


def test_english_palette_has_no_chinese_action_labels(window_en):
    from lightdb_studio.utils.i18n import i18n
    from lightdb_studio.utils.text import strip_emoji
    _populate_lazy_menus(window_en)
    titles = _titles(window_en)
    bad = [title for title in titles if CJK.search(title)]
    assert not bad, bad
    assert strip_emoji(i18n.t('action.settings')) in titles
    assert i18n.t('action.undo') in titles  # Undo
    assert '撤销' not in titles
    assert any(title.startswith(i18n.t('menu.window_tab_item')
                                .split('{')[0].strip()) for title in titles)


def test_english_examples_menu_uses_english_titles(window_en):
    from lightdb_studio.ui.ai_examples import example_menu_entries
    from lightdb_studio.utils.i18n import i18n
    examples_menu = window_en._examples_menu_widget()
    assert examples_menu is not None
    assert examples_menu.title() == i18n.t('menu.sql_examples')
    shown = [a.text() for a in examples_menu.actions()]
    expected = [title for _id, title in example_menu_entries('en_US')]
    assert shown == expected
    assert shown and not any(CJK.search(title) for title in shown)
    assert '建表：用户表（主键/非空/唯一/时间）' not in shown


def test_language_hot_switch_keeps_dynamic_menus_in_sync(window_en):
    app = qapp()
    from PySide6.QtCore import QEvent
    from lightdb_studio.utils.i18n import i18n
    _populate_lazy_menus(window_en)
    i18n.set_lang('zh_CN')
    window_en._retranslate_ui()
    app.processEvents()
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    _populate_lazy_menus(window_en)
    app.processEvents()
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    zh_titles = _titles(window_en)
    assert '撤销' in zh_titles
    assert '深色 (Dark)' in zh_titles
    assert 'Tab: Query' not in zh_titles

    i18n.set_lang('en_US')
    window_en._retranslate_ui()
    app.processEvents()
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    _populate_lazy_menus(window_en)
    en_titles = _titles(window_en)
    assert 'Undo' in en_titles
    assert 'Dark' in en_titles
    assert not [t for t in en_titles if CJK.search(t)]
