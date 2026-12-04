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
    top = window._tools_menu
    assert 1 <= len(top.actions()) <= 8
    labels = [a.text() for a in top.actions()]
    assert 'AI 与协作' in labels
    assert '系统' in labels
    for action in top.actions():
        assert action.menu() is not None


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
