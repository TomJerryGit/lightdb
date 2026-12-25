"""v4.1.1: object browser dock width must be stable across refresh/float/reset."""
import time

import pytest
from PySide6.QtCore import Qt


def _wait(qapp, ms=80):
    end = time.monotonic() + ms / 1000.0
    while time.monotonic() < end:
        qapp.processEvents()
        time.sleep(0.01)
    qapp.processEvents()


def _make_window(tmp_path, monkeypatch, qapp):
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
    win.ensure_on_screen = lambda: None
    win.resize(1200, 800)
    win.show()
    win._add_new_query_tab(auto_switch=True)
    _wait(qapp)
    return win


def test_refresh_status_does_not_expand_dock(tmp_path, monkeypatch, qapp):
    win = _make_window(tmp_path, monkeypatch, qapp)
    try:
        assert win.tree_dock.width() <= 320
        before = win.tree_dock.width()
        win.object_tree.refresh_all()
        _wait(qapp)
        win.object_tree.refresh_status_label.setText(
            '已刷新对象树（20 个连接）')
        _wait(qapp)
        assert win.object_tree.refresh_status_label.text()
        assert win.object_tree.minimumSizeHint().width() <= 320
        assert win.tree_dock.width() <= before + 2
    finally:
        win.close()
        qapp.processEvents()


def test_dock_can_shrink_and_float_redock_restores_width(
        tmp_path, monkeypatch, qapp):
    win = _make_window(tmp_path, monkeypatch, qapp)
    try:
        win.resizeDocks([win.tree_dock], [280], Qt.Horizontal)
        _wait(qapp)
        assert win.tree_dock.width() == 280
        win.tree_dock.setFloating(True)
        _wait(qapp)
        assert win.tree_dock.isFloating()
        win.tree_dock.resize(430, 650)
        _wait(qapp)
        win.tree_dock.setFloating(False)
        _wait(qapp, 150)
        assert not win.tree_dock.isFloating()
        assert win.dockWidgetArea(win.tree_dock) == Qt.LeftDockWidgetArea
        assert win.tree_dock.width() == 280
    finally:
        win.close()
        qapp.processEvents()


def test_reset_layout_redocks_browser_at_default_width(
        tmp_path, monkeypatch, qapp):
    win = _make_window(tmp_path, monkeypatch, qapp)
    try:
        win.resizeDocks([win.tree_dock], [280], Qt.Horizontal)
        _wait(qapp)
        win.tree_dock.setFloating(True)
        _wait(qapp)
        win._reset_layout()
        _wait(qapp, 150)
        assert not win.tree_dock.isFloating()
        assert win.dockWidgetArea(win.tree_dock) == Qt.LeftDockWidgetArea
        assert win.tree_dock.width() == 300
        assert win.right_dock.isHidden()
    finally:
        win.close()
        qapp.processEvents()


def test_dock_width_persists_across_windows(tmp_path, monkeypatch, qapp):
    win = _make_window(tmp_path, monkeypatch, qapp)
    win.resizeDocks([win.tree_dock], [280], Qt.Horizontal)
    _wait(qapp)
    assert win.tree_dock.width() == 280
    win.close()
    qapp.processEvents()
    win2 = _make_window(tmp_path, monkeypatch, qapp)
    try:
        assert win2.tree_dock.width() == 280
    finally:
        win2.close()
        qapp.processEvents()
