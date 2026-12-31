"""v4.6.0: main-window wiring for result states, context, toolbar and theme."""
import os
import time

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
        self.dbs = ['default', 'analytics', 'other_db']
        self.queries = []

    def is_connected(self, probe=True):
        return True

    def get_databases(self):
        return list(self.dbs)

    def get_tables(self):
        return ['demo_orders']

    def get_columns(self, table):
        return [{'name': 'id', 'type': 'INT', 'null': 'NO', 'key': 'PRI'}]

    def query(self, sql):
        self.queries.append(sql)
        return ['id'], [[1]]

    def execute(self, sql):
        return 1, None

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
        password='', database='analytics', charset='utf8mb4')
    conn = FakeConn(info)
    win.object_tree.add_connection(info, conn)
    win.object_tree.select_connection('demo')
    win._refresh_connection_status()
    win._refresh_context_bar()
    try:
        yield win, conn
    finally:
        i18n.set_lang('zh_CN')
        win._skip_close_event_guard = True
        win._skip_tab_close_guard = True
        win.close()
        app.processEvents()


def test_initial_empty_result_state_and_language_switch(window):
    app = qapp()
    from lightdb_studio.utils.i18n import i18n
    win, _conn = window
    _editor, result = win._current_widgets()
    assert result.result_state == 'empty'
    assert result.context_label.isHidden()
    assert not result.state_label.isHidden()
    assert result.state_label.text() == i18n.t('result.empty')
    assert win.object_tree.scope_chip.text() == i18n.t('tree.scope_tables')

    assert i18n.set_lang('en_US') is True
    win._retranslate_ui()
    app.processEvents()
    assert result.state_label.text() == i18n.t('result.empty')
    assert win.object_tree.scope_chip.text() == 'Scope: Tables'
    assert result.export_button.text() == i18n.t('result.export')

    result.show_result(['id'], [[1], [2]])
    assert result.result_state == 'ready'
    assert i18n.set_lang('zh_CN') is True
    win._retranslate_ui()
    app.processEvents()
    assert result.table.rowCount() == 2, 'retranslate must not clear rows'
    assert win.object_tree.scope_chip.text() == i18n.t('tree.scope_tables')
    assert result.quick_export_btns['csv'].text() == i18n.t('result.export_csv')


def test_async_execution_shows_loading_and_pins_context(window, monkeypatch):
    app = qapp()
    win, conn = window
    editor, result = win._current_widgets()
    captured = {}
    monkeypatch.setattr(
        win, '_start_worker',
        lambda worker, ctx: captured.update(worker=worker, ctx=ctx))
    win._execute_sql_async('SELECT 1', editor, result)
    app.processEvents()
    assert captured['ctx']['conn_name'] == 'demo'
    assert captured['ctx']['database'] == 'analytics'
    assert result.result_state == 'loading'
    assert not result.context_label.isHidden()
    assert 'demo' in result.context_label.text()
    assert 'analytics' in result.context_label.text()
    assert not result.export_button.isEnabled()
    assert result.state_label.text().startswith('正在执行查询')

    ctx = captured['ctx']
    win._active_ctx = ctx
    win._on_async_result({
        'columns': ['id'], 'rows': [[1]], 'elapsed_ms': 1.5,
        'truncated': False, 'message': '',
    })
    app.processEvents()
    assert result.result_state == 'ready'
    assert result.table.rowCount() == 1
    assert result.export_button.isEnabled()
    assert 'analytics' in result.context_label.text()

    # Changing the current connection/database must not relabel an old result.
    conn.config.database = 'other_db'
    win._refresh_context_bar()
    app.processEvents()
    assert 'analytics' in result.context_label.text()
    assert 'other_db' not in result.context_label.text()
    win._active_ctx = None
    win._set_busy_ui(False)


def test_async_failure_keeps_execution_context_and_disables_export(window):
    app = qapp()
    win, _conn = window
    editor, result = win._current_widgets()
    result.set_context('demo', 'analytics')
    result.show_loading()
    win._active_ctx = {
        'editor': editor, 'result': result, 'sql': 'SELECT bad',
        'statements': ['SELECT bad'], 'conn_name': 'demo',
        'database': 'analytics', 'started': time.time(),
    }
    win._on_async_failed(RuntimeError('boom'))
    app.processEvents()
    assert result.result_state == 'error'
    assert not result.error_view.isHidden()
    assert 'demo' in result.context_label.text()
    assert 'analytics' in result.context_label.text()
    assert not result.export_button.isEnabled()
    win._active_ctx = None


def test_theme_refresh_repaints_emphasis_and_results(window, monkeypatch):
    win, _conn = window
    calls = []
    monkeypatch.setattr(win.object_tree, 'refresh_emphasis',
                        lambda: calls.append('tree'))
    _editor, result = win._current_widgets()
    monkeypatch.setattr(result, 'refresh_theme',
                        lambda: calls.append('result'))
    win._refresh_theme_colors()
    assert 'tree' in calls
    assert 'result' in calls


def test_new_460_qss_selectors_are_present():
    from lightdb_studio.ui.theme import theme_qss
    qss = theme_qss('navicat')
    for marker in ('QToolButton#treeSearchScopeChip',
                   'QLabel#resultContextLabel',
                   'QToolButton#resultExportButton',
                   'QLabel#resultStateLabel'):
        assert marker in qss, marker
