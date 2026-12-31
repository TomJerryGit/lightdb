"""v4.6.0: background database-list loading in the query context bar.

Design contract under test:

* Real ``DBConnection`` instances and test doubles that opt in with
  ``supports_async_metadata = True`` load the database list in a daemon
  worker; ``_refresh_context_bar`` returns while the combo shows a disabled
  loading placeholder.
* Plain test doubles without that flag keep the v4.5.0 synchronous read so
  existing tests can assert items immediately after ``_refresh_context_bar``.
* Results are cached per (name, host, port); stale/failed/disconnected
  results never overwrite the bar and never emit ``database_changed``.
"""
import os
import threading
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('LIGHTDB_ALLOW_EMPTY_PASSWORD', '1')

import pytest
from PySide6.QtCore import QObject, Slot


def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def make_info(cfg_mod, name='demo', host='127.0.0.1', port=8898,
              database=''):
    return cfg_mod.ConnectionInfo(
        name=name, host=host, port=port, user='root', password='',
        database=database, charset='utf8mb4')


def wait_until(predicate, app, timeout=3.0):
    """Pump the Qt event loop until predicate() is true or timeout."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    app.processEvents()
    return bool(predicate())


class SignalRecorder(QObject):
    """QObject receiver so delivery is queued to the main thread."""

    def __init__(self):
        super().__init__()
        self.received = []

    @Slot(int, object, object, str)
    def on_ready(self, token, cache_key, databases, error):
        self.received.append(
            (token, cache_key, list(databases or []), error))


class FakeSyncConn:
    """Plain v4.5.0-style double: read databases synchronously on the GUI."""

    def __init__(self, info, dbs=None, fail=None):
        self.config = info
        self.dbs = list(dbs if dbs is not None
                        else ['default', 'analytics'])
        self.fail = fail
        self.switched = []
        self.calls = 0
        self.threads = []

    def is_connected(self, probe=True):
        return True

    def get_databases(self):
        self.calls += 1
        self.threads.append(threading.get_ident())
        if self.fail is not None:
            raise self.fail
        return list(self.dbs)

    def switch_database(self, db):
        self.config.database = db
        self.switched.append(db)

    def close(self):
        pass


class FakeAsyncConn:
    """Opt-in async double; get_databases is thread-safe and gate-able."""

    supports_async_metadata = True

    def __init__(self, info, dbs=None):
        self.config = info
        self.dbs = list(dbs or ['default', 'analytics'])
        self.gate = threading.Event()
        self.gate.set()
        self.online = True
        self.fail = None
        self.switched = []
        self._lock = threading.Lock()
        self.calls = 0
        self.threads = []
        self.started = threading.Event()
        self.finished = threading.Event()

    def is_connected(self, probe=True):
        return self.online

    def get_databases(self):
        with self._lock:
            self.calls += 1
            self.threads.append(threading.get_ident())
            fail = self.fail
        self.started.set()
        self.gate.wait(3)
        self.finished.set()
        if fail is not None:
            raise fail
        return list(self.dbs)

    def reset_calls(self):
        with self._lock:
            self.calls = 0
            self.threads = []
        self.started.clear()
        self.finished.clear()

    def switch_database(self, db):
        self.config.database = db
        self.switched.append(db)

    def close(self):
        pass


def add_connection(win, conn):
    """Add + select without firing tree signals (keeps setup synchronous)."""
    tree = win.object_tree
    tree.tree.blockSignals(True)
    try:
        tree.add_connection(conn.config, conn)
        tree.select_connection(conn.config.name)
    finally:
        tree.tree.blockSignals(False)


def select_connection(win, name):
    tree = win.object_tree
    tree.tree.blockSignals(True)
    try:
        tree.select_connection(name)
    finally:
        tree.tree.blockSignals(False)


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
    try:
        yield win, cfg_mod
    finally:
        win._skip_close_event_guard = True
        win.close()
        app.processEvents()


def test_async_refresh_is_non_blocking_and_populates_after_completion(window):
    app = qapp()
    win, cfg_mod = window
    from lightdb_studio.utils.i18n import i18n

    conn = FakeAsyncConn(make_info(cfg_mod, name='slow'),
                         ['default', 'analytics'])
    add_connection(win, conn)
    conn.reset_calls()
    conn.gate.clear()
    bar = win.context_bar
    changed = []
    bar.database_changed.connect(changed.append)

    started = time.monotonic()
    win._refresh_context_bar()
    elapsed = time.monotonic() - started

    assert elapsed < 1.0, f'_refresh_context_bar blocked for {elapsed:.2f}s'
    assert conn.started.wait(2.0), 'worker never called get_databases'
    assert conn.calls == 1
    assert conn.threads and conn.threads[0] != threading.get_ident(), \
        'get_databases ran on the GUI thread'
    assert bar.db_combo.currentText() == i18n.t('context.loading_databases')
    assert bar.db_combo.currentData(), 'loading needs a non-empty sentinel'
    assert not bar.db_combo.isEnabled()
    assert bar.db_combo.toolTip() == i18n.t('context.db_loading_tip')
    assert changed == []

    # Repeated refreshes while loading must not launch another worker.
    for _ in range(3):
        win._refresh_context_bar()
    app.processEvents()
    assert conn.calls == 1
    assert bar.db_combo.currentText() == i18n.t('context.loading_databases')
    assert not bar.db_combo.isEnabled()
    assert changed == []

    conn.gate.set()
    assert wait_until(
        lambda: bar.db_combo.findData('analytics') >= 0, app), \
        'database list did not arrive after the worker finished'
    assert conn.calls == 1
    assert bar.db_combo.isEnabled()
    assert bar.db_combo.toolTip() == ''
    assert bar.db_combo.currentData() == ''  # select_database placeholder
    assert bar.db_combo.findData('default') >= 0
    assert changed == [], 'loading/populating must not emit database_changed'


def test_stale_result_from_previous_connection_is_ignored(window):
    app = qapp()
    win, cfg_mod = window
    from lightdb_studio.utils.i18n import i18n

    conn_a = FakeAsyncConn(make_info(cfg_mod, name='a'), ['a1', 'a2'])
    conn_b = FakeAsyncConn(make_info(cfg_mod, name='b'), ['b1', 'b2'])
    add_connection(win, conn_a)
    add_connection(win, conn_b)
    select_connection(win, 'a')
    conn_a.reset_calls()
    conn_b.reset_calls()
    conn_a.gate.clear()
    bar = win.context_bar

    win._refresh_context_bar()
    assert conn_a.started.wait(2.0)
    assert bar.db_combo.currentText() == i18n.t('context.loading_databases')

    # Switch to B while A is still loading in the background.
    select_connection(win, 'b')
    win._refresh_context_bar()
    assert wait_until(lambda: bar.db_combo.findData('b1') >= 0, app)
    assert bar.conn_combo.currentData() == 'b'
    assert bar.db_combo.findData('a1') == -1
    assert conn_b.calls == 1

    recorder = SignalRecorder()
    win._context_db_signals.databases_ready.connect(recorder.on_ready)
    conn_a.gate.set()
    assert wait_until(
        lambda: any(rec[1][0] == 'a' for rec in recorder.received), app), \
        'A worker result was never delivered'

    # A's late result was delivered but belongs to an older generation/key.
    assert bar.conn_combo.currentData() == 'b'
    assert bar.db_combo.findData('b1') >= 0
    assert bar.db_combo.findData('a1') == -1
    assert bar.db_combo.currentText() != i18n.t('context.loading_databases')
    assert bar.db_combo.isEnabled()


def test_database_cache_is_reused_across_refreshes_and_connection_switches(
        window):
    app = qapp()
    win, cfg_mod = window
    from lightdb_studio.utils.i18n import i18n

    conn_a = FakeAsyncConn(make_info(cfg_mod, name='a'), ['a1'])
    conn_b = FakeAsyncConn(make_info(cfg_mod, name='b'), ['b1'])
    add_connection(win, conn_a)
    add_connection(win, conn_b)
    select_connection(win, 'a')
    conn_a.reset_calls()
    conn_b.reset_calls()
    bar = win.context_bar

    win._refresh_context_bar()
    assert wait_until(lambda: bar.db_combo.findData('a1') >= 0, app)
    assert conn_a.calls == 1

    # Repeated refresh on the loaded connection: cache hit, no reload/loading.
    for _ in range(3):
        win._refresh_context_bar()
        assert bar.db_combo.isEnabled()
        assert bar.db_combo.findData('a1') >= 0
        assert bar.db_combo.currentText() != i18n.t(
            'context.loading_databases')
    assert conn_a.calls == 1

    # Switching to B loads B once.
    select_connection(win, 'b')
    win._refresh_context_bar()
    assert wait_until(lambda: bar.db_combo.findData('b1') >= 0, app)
    assert conn_b.calls == 1

    # Returning to A is instant from the per-connection cache.
    select_connection(win, 'a')
    win._refresh_context_bar()
    assert bar.db_combo.isEnabled()
    assert bar.db_combo.findData('a1') >= 0
    assert bar.db_combo.currentText() != i18n.t('context.loading_databases')
    app.processEvents()
    assert conn_a.calls == 1


def test_async_failure_shows_error_state_and_retries_after_key_change(window):
    app = qapp()
    win, cfg_mod = window
    from lightdb_studio.utils.i18n import i18n

    conn = FakeAsyncConn(make_info(cfg_mod, name='broken'))
    add_connection(win, conn)
    conn.reset_calls()
    conn.fail = RuntimeError('boom')
    bar = win.context_bar
    changed = []
    bar.database_changed.connect(changed.append)

    win._refresh_context_bar()  # must return immediately, not raise
    assert wait_until(
        lambda: bar.db_combo.currentText() == i18n.t(
            'context.db_load_failed'), app)
    assert conn.calls == 1
    assert not bar.db_combo.isEnabled()
    assert bar.db_combo.toolTip() == i18n.t('context.db_load_failed_tip')
    assert bar.db_combo.currentData(), 'error needs a non-empty sentinel'
    assert changed == []

    # Same key + same connection: error stays latched, no extra server hit.
    win._refresh_context_bar()
    app.processEvents()
    assert conn.calls == 1
    assert bar.db_combo.currentText() == i18n.t('context.db_load_failed')
    assert not bar.db_combo.isEnabled()

    # A changed connection key is a new generation: retry succeeds.
    conn.fail = None
    conn.config.host = '127.0.0.2'
    win._refresh_context_bar()
    assert wait_until(lambda: bar.db_combo.findData('analytics') >= 0, app)
    assert conn.calls == 2
    assert bar.db_combo.isEnabled()
    assert bar.db_combo.toolTip() == ''
    assert changed == []


def test_tree_refresh_connection_retries_failed_database_load(window):
    app = qapp()
    win, cfg_mod = window
    from lightdb_studio.utils.i18n import i18n

    conn = FakeAsyncConn(make_info(cfg_mod, name='demo'), ['recovered_db'])
    add_connection(win, conn)
    conn.reset_calls()
    conn.fail = RuntimeError('boom')
    bar = win.context_bar

    win._refresh_context_bar()
    assert wait_until(
        lambda: bar.db_combo.currentText() == i18n.t(
            'context.db_load_failed'), app)
    assert conn.calls == 1

    # A plain refresh on the same selection keeps the latched error ...
    win._refresh_context_bar()
    app.processEvents()
    assert conn.calls == 1
    assert bar.db_combo.currentText() == i18n.t('context.db_load_failed')

    # ... but the tree's "refresh connection" rebuilds its items, which is
    # the retry path promised by context.db_load_failed_tip.
    conn.fail = None
    win.object_tree.refresh_all()
    assert wait_until(lambda: bar.db_combo.findData('recovered_db') >= 0, app)
    assert bar.db_combo.isEnabled()
    worker_threads = [tid for tid in conn.threads
                      if tid != threading.get_ident()]
    assert len(worker_threads) == 2  # failed attempt + retried attempt


def test_failure_retries_after_disconnect_reconnect(window):
    app = qapp()
    win, cfg_mod = window
    from lightdb_studio.utils.i18n import i18n

    conn = FakeAsyncConn(make_info(cfg_mod, name='broken'), ['db1'])
    add_connection(win, conn)
    conn.reset_calls()
    conn.fail = RuntimeError('boom')
    bar = win.context_bar

    win._refresh_context_bar()
    assert wait_until(
        lambda: bar.db_combo.currentText() == i18n.t(
            'context.db_load_failed'), app)
    assert conn.calls == 1

    # Observing the connection as unavailable clears the latched failure.
    conn.fail = None
    conn.online = False
    win._refresh_context_bar()
    assert bar.db_combo.currentText() == i18n.t('context.no_database')
    # v4.5.0 compatibility: the single no-database placeholder is selectable
    # but carries an empty value, so it can never emit database_changed.
    assert bar.db_combo.currentData() == ''

    conn.online = True
    win._refresh_context_bar()
    assert wait_until(lambda: bar.db_combo.findData('db1') >= 0, app)
    assert conn.calls == 2
    assert bar.db_combo.isEnabled()


def test_disconnect_discards_inflight_result_and_reconnect_reloads(window):
    app = qapp()
    win, cfg_mod = window
    from lightdb_studio.utils.i18n import i18n

    conn = FakeAsyncConn(make_info(cfg_mod, name='slow'), ['slow_db'])
    add_connection(win, conn)
    conn.reset_calls()
    conn.gate.clear()
    bar = win.context_bar

    win._refresh_context_bar()
    assert conn.started.wait(2.0)
    assert bar.db_combo.currentText() == i18n.t('context.loading_databases')

    conn.online = False
    win._refresh_context_bar()
    assert bar.db_combo.currentText() == i18n.t('context.no_database')
    assert bar.db_combo.currentData() == ''

    recorder = SignalRecorder()
    win._context_db_signals.databases_ready.connect(recorder.on_ready)
    conn.gate.set()
    assert wait_until(lambda: bool(recorder.received), app), \
        'in-flight worker result was never delivered'

    # The invalidated result must not resurrect the database list.
    assert bar.db_combo.currentText() == i18n.t('context.no_database')
    assert bar.db_combo.currentData() == ''
    assert bar.db_combo.findData('slow_db') == -1

    # Reconnect: the discarded request was not cached, so a fresh load runs.
    conn.online = True
    win._refresh_context_bar()
    assert wait_until(lambda: bar.db_combo.findData('slow_db') >= 0, app)
    assert conn.calls == 2
    assert bar.db_combo.isEnabled()


def test_cached_connection_is_instant_after_disconnect_and_reconnect(window):
    app = qapp()
    win, cfg_mod = window
    from lightdb_studio.utils.i18n import i18n

    conn = FakeAsyncConn(make_info(cfg_mod, name='demo'), ['cached_db'])
    add_connection(win, conn)
    conn.reset_calls()
    bar = win.context_bar

    win._refresh_context_bar()
    assert wait_until(lambda: bar.db_combo.findData('cached_db') >= 0, app)
    assert conn.calls == 1

    conn.online = False
    win._refresh_context_bar()
    assert bar.db_combo.currentText() == i18n.t('context.no_database')
    assert bar.db_combo.currentData() == ''

    conn.online = True
    changed = []
    bar.database_changed.connect(changed.append)
    win._refresh_context_bar()
    # Served from the per-key cache: immediate, enabled, no worker/placeholder.
    assert bar.db_combo.findData('cached_db') >= 0
    assert bar.db_combo.isEnabled()
    assert bar.db_combo.currentText() != i18n.t('context.loading_databases')
    app.processEvents()
    assert conn.calls == 1
    assert changed == []


def test_sync_fake_still_populates_immediately(window):
    win, cfg_mod = window
    conn = FakeSyncConn(make_info(cfg_mod, name='demo'))
    add_connection(win, conn)
    conn.calls = 0
    conn.threads = []
    bar = win.context_bar

    win._refresh_context_bar()
    # No event loop pumping: v4.5.0-style doubles must populate immediately.
    assert conn.calls == 1
    assert conn.threads == [threading.get_ident()]
    assert bar.db_combo.isEnabled()
    assert bar.db_combo.findData('default') >= 0
    assert bar.db_combo.findData('analytics') >= 0
    assert bar.db_combo.currentData() == ''  # select_database placeholder
    assert bar.db_combo.toolTip() == ''
    assert win._context_db_cache_key == ('demo', '127.0.0.1', 8898)
    assert win._context_db_cache == ['default', 'analytics']

    # Cached: a second refresh does not call the double again.
    win._refresh_context_bar()
    assert conn.calls == 1


def test_sync_failure_shows_error_without_raising(window):
    win, cfg_mod = window
    from lightdb_studio.utils.i18n import i18n

    conn = FakeSyncConn(make_info(cfg_mod, name='demo'),
                        fail=RuntimeError('nope'))
    add_connection(win, conn)
    bar = win.context_bar

    win._refresh_context_bar()  # must not raise
    assert bar.db_combo.currentText() == i18n.t('context.db_load_failed')
    assert not bar.db_combo.isEnabled()
    assert bar.db_combo.toolTip() == i18n.t('context.db_load_failed_tip')


def test_real_dbconnection_path_uses_independent_worker_session(
        window, monkeypatch):
    app = qapp()
    win, cfg_mod = window
    import lightdb_studio.ui.main_window_context as ctx_mod

    info = make_info(cfg_mod, name='real', host='127.0.0.3', port=8899)
    gate = threading.Event()
    worker_started = threading.Event()
    lock = threading.Lock()
    records = {
        'main_calls': 0, 'worker_calls': 0, 'connect': 0, 'worker_close': 0,
        'connect_worker': None, 'connect_thread': None, 'worker_thread': None,
    }

    class PatchedDBConnection:
        """Stands in for DBConnection; the copy is distinguishable by config."""

        def __init__(self, config):
            self.config = config
            self.is_worker = config is not info

        def connect(self):
            with lock:
                records['connect'] += 1
                records['connect_worker'] = self.is_worker
                records['connect_thread'] = threading.get_ident()

        def is_connected(self, probe=True):
            return True

        def get_databases(self):
            if not self.is_worker:
                with lock:
                    records['main_calls'] += 1
                return ['default', 'analytics']
            worker_started.set()
            gate.wait(3)
            with lock:
                records['worker_calls'] += 1
                records['worker_thread'] = threading.get_ident()
            return ['default', 'analytics', 'real_db']

        def close(self):
            if self.is_worker:
                with lock:
                    records['worker_close'] += 1

    monkeypatch.setattr(ctx_mod, 'DBConnection', PatchedDBConnection)
    conn = PatchedDBConnection(info)
    add_connection(win, conn)  # the tree's own metadata load uses the main fake
    with lock:
        records['main_calls'] = 0
    bar = win.context_bar
    try:
        started = time.monotonic()
        win._refresh_context_bar()
        elapsed = time.monotonic() - started
        assert elapsed < 1.0, \
            f'real DBConnection refresh blocked for {elapsed:.2f}s'
        with lock:
            assert records['main_calls'] == 0, \
                'get_databases() ran on the GUI thread for DBConnection'
        assert worker_started.wait(2.0), 'worker never started'
        from lightdb_studio.utils.i18n import i18n
        assert bar.db_combo.currentText() == i18n.t(
            'context.loading_databases')
        assert bar.db_combo.currentData()
        assert not bar.db_combo.isEnabled()
        gate.set()
        assert wait_until(lambda: bar.db_combo.findData('real_db') >= 0, app)
    finally:
        gate.set()
    with lock:
        assert records['worker_calls'] == 1
        assert records['connect'] == 1
        assert records['connect_worker'] is True
        assert records['connect_thread'] != threading.get_ident()
        assert records['worker_thread'] != threading.get_ident()
        assert records['worker_close'] == 1
    assert bar.db_combo.isEnabled()


def test_query_context_bar_status_api_is_backward_compatible():
    app = qapp()
    from lightdb_studio.utils.i18n import i18n
    from lightdb_studio.ui.query_context_bar import QueryContextBar

    # The four v4.6.0 keys exist in both shipped locales (no extra keys used).
    required = {
        'context.loading_databases', 'context.db_load_failed',
        'context.db_loading_tip', 'context.db_load_failed_tip',
    }
    for lang in ('zh_CN', 'en_US'):
        assert required <= i18n.key_set(lang), (lang, required - i18n.key_set(lang))

    bar = QueryContextBar()
    try:
        changed = []
        bar.database_changed.connect(changed.append)
        # Legacy six-positional-argument call.
        bar.set_context(['c1'], 'c1', [('db1', 'db1'), ('db2', 'db2')],
                        'db1', [('E', 'e')], 'e')
        assert bar.db_combo.currentData() == 'db1'
        assert bar.db_combo.isEnabled()

        bar.set_database_status('loading')
        assert bar.db_combo.currentText() == i18n.t(
            'context.loading_databases')
        assert bar.db_combo.currentData()
        assert not bar.db_combo.isEnabled()
        assert bar.db_combo.toolTip() == i18n.t('context.db_loading_tip')

        bar.set_database_status('error')
        assert bar.db_combo.currentText() == i18n.t('context.db_load_failed')
        assert bar.db_combo.currentData()
        assert not bar.db_combo.isEnabled()
        assert bar.db_combo.toolTip() == i18n.t('context.db_load_failed_tip')

        bar.set_database_status('ready')
        assert bar.db_combo.currentData() == 'db1'
        assert bar.db_combo.findData('db2') >= 0
        assert bar.db_combo.isEnabled()
        assert bar.db_combo.toolTip() == ''
        assert changed == []

        # Integrated optional state argument, still no database_changed.
        bar.set_context(['c1'], 'c1', [('db1', 'db1')], 'db1',
                        [('E', 'e')], 'e', database_state='loading')
        assert bar.db_combo.currentText() == i18n.t(
            'context.loading_databases')
        assert not bar.db_combo.isEnabled()
        assert changed == []
        bar.set_database_status('ready')
        assert bar.db_combo.findData('db1') >= 0
        assert bar.db_combo.isEnabled()
        assert changed == []
    finally:
        bar.close()
        app.processEvents()
