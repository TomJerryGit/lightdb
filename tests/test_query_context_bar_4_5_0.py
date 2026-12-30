"""v4.5.0: query workspace context bar and run controls."""
import os
from types import SimpleNamespace

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('LIGHTDB_ALLOW_EMPTY_PASSWORD', '1')

import pytest


def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class FakeConn:
    def __init__(self, info):
        self.config = info
        self.switched = []
        self.dbs = ['default', 'analytics']

    def is_connected(self, probe=True):
        return True

    def get_databases(self):
        return list(self.dbs)

    def get_tables(self):
        return ['demo_orders']

    def get_columns(self, table):
        return [{'name': 'id', 'type': 'INT', 'null': 'NO', 'key': 'PRI'}]

    def switch_database(self, db):
        self.config.database = db
        self.switched.append(db)

    def close(self):
        pass


@pytest.fixture
def window(tmp_path, monkeypatch):
    app = qapp()
    from lightdb_studio.utils.i18n import i18n
    i18n.set_lang('zh_CN')
    monkeypatch.setenv('HOME', str(tmp_path / 'home'))
    monkeypatch.setenv('USERPROFILE', str(tmp_path / 'home'))
    monkeypatch.setenv('LIGHTDB_STUDIO_LAYOUT_DIR', str(tmp_path / 'layout'))
    import lightdb_studio.config as cfg_mod
    import lightdb_studio.core.environments as env_mod
    from lightdb_studio.ui.main_window import MainWindow
    monkeypatch.setattr(env_mod, 'ENV_FILE', tmp_path / 'environments.json')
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
    info = cfg_mod.ConnectionInfo(
        name='demo', host='127.0.0.1', port=8898, user='root',
        password='', database='', charset='utf8mb4')
    conn = FakeConn(info)
    win.object_tree.add_connection(info, conn)
    win.object_tree.select_connection('demo')
    win._refresh_connection_status()
    win._refresh_context_bar()
    try:
        yield win, conn
    finally:
        win._skip_close_event_guard = True
        win.close()
        app.processEvents()


def test_context_shows_connection_database_and_env_and_switches_db(window):
    app = qapp()
    win, conn = window
    bar = win.context_bar
    assert bar.conn_combo.currentData() == 'demo'
    assert bar.env_combo.count() >= 4
    assert bar.db_combo.findData('analytics') >= 0
    bar.db_combo.setCurrentIndex(bar.db_combo.findData('analytics'))
    app.processEvents()
    assert conn.switched[-1] == 'analytics'
    assert 'analytics' in win.db_label.text()
    assert 'analytics' in win.tabs.tabToolTip(0)


def test_context_environment_applies_connection_and_database(window):
    app = qapp()
    win, conn = window
    from lightdb_studio.core.environments import Environment
    win.env_mgr.add(Environment(
        name='qa', label='QA', connection='demo', database='analytics'))
    win._refresh_context_bar()
    idx = win.context_bar.env_combo.findData('qa')
    win.context_bar.env_combo.setCurrentIndex(idx)
    app.processEvents()
    assert win.env_mgr.get_current().name == 'qa'
    assert conn.config.database == 'analytics'
    assert win._get_current_conn() is conn


def test_context_buttons_track_editor_and_run_actions(window, monkeypatch):
    app = qapp()
    win, conn = window
    bar = win.context_bar
    editor, _ = win._current_widgets()
    assert not bar.buttons['run'].isEnabled()
    assert not bar.buttons['selection'].isEnabled()
    editor.setPlainText('SELECT 1')
    app.processEvents()
    assert bar.buttons['run'].isEnabled()
    assert bar.buttons['format'].isEnabled()
    assert not bar.buttons['selection'].isEnabled()
    editor.selectAll()
    app.processEvents()
    assert bar.buttons['selection'].isEnabled()
    called = []
    monkeypatch.setattr(win, '_exec_current', lambda: called.append('run'))
    monkeypatch.setattr(win, '_exec_selection',
                        lambda: called.append('selection'))
    bar.buttons['run'].click()
    bar.buttons['selection'].click()
    assert called == ['run', 'selection']

    editor.setPlainText('SELECT 2')
    win._active_ctx = {'editor': editor, 'result': None}
    win._set_busy_ui(True)
    app.processEvents()
    assert not bar.buttons['run'].isEnabled()
    assert bar.buttons['cancel'].isEnabled()
    assert '▶ ' in win.tabs.tabText(0)
    win._active_ctx = None
    win._set_busy_ui(False)
    app.processEvents()
    assert bar.buttons['run'].isEnabled()
    assert not bar.buttons['cancel'].isEnabled()
