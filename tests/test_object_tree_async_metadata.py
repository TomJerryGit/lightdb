"""Async Object Browser search/metadata: non-blocking UI, cache, cancel, stale."""
import os
import threading
import time
from types import SimpleNamespace

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from lightdb_studio.ui.object_tree import (  # noqa: E402
    NODE_DB, NODE_INDEX_FOLDER, NODE_TABLE, NODE_TRIGGER_FOLDER, ObjectTree,
)
from lightdb_studio.utils.i18n import i18n  # noqa: E402


def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def wait_until(predicate, timeout=4.0):
    deadline = time.monotonic() + timeout
    app = qapp()
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    app.processEvents()
    return bool(predicate())


def _items(tree):
    out = []

    def walk(parent):
        for i in range(parent.childCount()):
            child = parent.child(i)
            out.append(child)
            walk(child)

    walk(tree.tree.invisibleRootItem())
    return out


def _node(tree, kind, name):
    for item in _items(tree):
        data = item.data(0, 256)
        if data and data[0] == kind and data[1] == name:
            return item
    return None


class GatedConn:
    """Thread-safe fake with a gate and call counters for async tests."""

    def __init__(self, tables=('t0',), block=True):
        self.config = SimpleNamespace(
            name='c1', host='h', port=8898, user='root', database='')
        self.db = ''
        self.tables = list(tables)
        self.calls = {'get_databases': 0, 'get_tables': 0, 'get_columns': 0,
                      'switch_database': 0}
        self.block_columns = block
        self.columns_started = threading.Event()
        self.columns_release = threading.Event()
        if not block:
            self.columns_release.set()
        self.killed = []
        self.worker_thread_id = 4242
        self.fail_switch = False

    def arm_block(self):
        self.block_columns = True
        self.columns_started = threading.Event()
        self.columns_release = threading.Event()

    def release(self):
        self.block_columns = False
        self.columns_release.set()

    def get_databases(self):
        self.calls['get_databases'] += 1
        return ['db1']

    def get_tables(self):
        self.calls['get_tables'] += 1
        return list(self.tables)

    def switch_database(self, db):
        self.calls['switch_database'] += 1
        if self.fail_switch:
            raise RuntimeError('switch failed (injected)')
        self.db = db

    def get_columns(self, table):
        self.calls['get_columns'] += 1
        if self.block_columns:
            self.columns_started.set()
            if not self.columns_release.wait(5):
                raise RuntimeError('test gate timeout')
        return [
            {'name': 'id', 'type': 'INT', 'null': 'NO', 'key': 'PRI',
             'default': None, 'extra': ''},
            {'name': 'email', 'type': 'VARCHAR(64)', 'null': 'YES',
             'key': '', 'default': None, 'extra': ''},
        ]

    def query(self, sql, params=None):
        up = str(sql).upper()
        if 'INFORMATION_SCHEMA' in up:
            return [], []
        if up.startswith('SHOW INDEX'):
            return (['Table', 'Non_unique', 'Key_name', 'Seq_in_index',
                     'Column_name'],
                    [('t0', 0, 'PRIMARY', 1, 'id')])
        if up.startswith('SHOW TRIGGERS'):
            return (['Trigger', 'Event', 'Table', 'Statement', 'Timing'],
                    [('trg_t0', 'INSERT', 't0', 'SET @x=1', 'BEFORE')])
        return [], []

    def thread_id(self):
        return self.worker_thread_id

    def kill_connection(self, tid):
        self.killed.append(tid)
        return True, None

    def close(self):
        pass


def _setup_tree(conn):
    tree = ObjectTree()
    tree.add_connection(conn.config, conn)
    tree.show()
    qapp().processEvents()
    return tree


def test_column_search_is_nonblocking_with_loading_state_and_result():
    from lightdb_studio.ui.object_tree_search import (
        is_column_search_pending, set_search_option,
    )

    qapp()
    conn = GatedConn(tables=('t0', 't1'))
    tree = _setup_tree(conn)
    try:
        tree.filter_edit.setText('id')
        qapp().processEvents()
        assert tree._visible_table_count() == 0
        set_search_option(tree, 'columns', True)
        qapp().processEvents()
        assert wait_until(conn.columns_started.is_set)
        assert is_column_search_pending(tree)
        assert tree._column_index is None
        assert tree.filter_count_label.text() == i18n.t(
            'tree.column_search_loading')
        # The UI thread is free while the worker waits behind the gate.
        assert tree.filter_edit.isEnabled()
        conn.release()
        assert wait_until(lambda: tree._column_search_state is None)
        qapp().processEvents()
        assert tree._column_index
        assert tree.filter_count_label.text() == i18n.t(
            'tree.filter_match_count').format(count=2)
        assert tree._visible_table_count() == 2
    finally:
        conn.release()
        tree.close()


def test_column_search_cancel_kills_session_and_discards_results():
    from lightdb_studio.ui.object_tree_search import set_search_option

    qapp()
    conn = GatedConn(tables=('t0',))
    tree = _setup_tree(conn)
    try:
        tree.filter_edit.setText('id')
        qapp().processEvents()
        set_search_option(tree, 'columns', True)
        assert wait_until(conn.columns_started.is_set)
        assert wait_until(
            lambda: (getattr(tree, '_column_search_state', None) or {})
            .get('thread_id') == 4242)
        state = tree._column_search_state
        # A stale token is ignored while the current search is still pending.
        tree._on_column_index_ready(
            state['token'] - 1, {('c1', 'db1', 't0'): {'stale'}}, '')
        assert tree._column_index is None
        assert tree._column_search_state is state

        set_search_option(tree, 'columns', False)
        qapp().processEvents()
        assert state['cancel'].is_set()
        assert tree._column_search_state is None
        assert tree._column_index is None
        assert conn.killed == [4242]
        assert tree.filter_count_label.text() == i18n.t(
            'tree.filter_no_match')
        conn.release()
        time.sleep(0.05)
        qapp().processEvents()
        assert tree._column_index is None, '已取消的搜索不能回写旧索引'
    finally:
        conn.release()
        tree.close()


def _prepare_table_nodes(tree):
    db = _node(tree, NODE_DB, 'db1')
    assert db is not None
    tree._load_db_children(db)
    table = _node(tree, NODE_TABLE, 't0')
    assert table is not None
    return table


def test_table_expand_async_loading_cache_and_force_refresh(monkeypatch):
    monkeypatch.setenv('LIGHTDB_SYNC_TREE', '1')
    qapp()
    conn = GatedConn(tables=('t0',), block=False)
    tree = _setup_tree(conn)
    try:
        table = _prepare_table_nodes(tree)
        assert conn.calls['get_columns'] == 0
        monkeypatch.setenv('LIGHTDB_SYNC_TREE', '0')
        conn.arm_block()
        table.setExpanded(True)
        qapp().processEvents()
        assert wait_until(conn.columns_started.is_set)
        assert table.childCount() == 1
        assert table.child(0).text(0) == i18n.t('tree.loading')
        assert tree.table_cache_size() == 0
        assert tree._table_meta_loaders

        conn.release()
        assert wait_until(lambda: table.childCount() >= 4)
        qapp().processEvents()
        assert tree.table_cache_size() == 1
        assert not tree._table_meta_loaders
        assert conn.calls['get_columns'] == 1
        values = [table.child(i).text(0) for i in range(table.childCount())]
        assert any('id' in value for value in values)
        assert any('email' in value for value in values)
        index_folder = next(
            table.child(i) for i in range(table.childCount())
            if (table.child(i).data(0, 256) or (None,))[0]
            == NODE_INDEX_FOLDER)
        trg_folder = next(
            table.child(i) for i in range(table.childCount())
            if (table.child(i).data(0, 256) or (None,))[0]
            == NODE_TRIGGER_FOLDER)
        assert index_folder.childCount() == 1
        assert trg_folder.childCount() == 1

        # Cache hit on collapse/re-expand: no new worker/query.
        table.setExpanded(False)
        table.setExpanded(True)
        qapp().processEvents()
        assert conn.calls['get_columns'] == 1
        assert not tree._table_meta_loaders

        # Force refresh always refetches asynchronously and shows loading.
        conn.arm_block()
        tree._reload_table(table)
        qapp().processEvents()
        assert wait_until(conn.columns_started.is_set)
        assert table.childCount() == 1
        assert table.child(0).text(0) == i18n.t('tree.loading')
        assert tree.table_cache_size() == 0
        conn.release()
        assert wait_until(lambda: table.childCount() >= 4)
        qapp().processEvents()
        assert conn.calls['get_columns'] == 2
        assert tree.table_cache_size() == 1
    finally:
        conn.release()
        tree.close()


def test_table_expand_cancel_discards_stale_result(monkeypatch):
    from lightdb_studio.ui.object_tree_metadata import (
        cancel_table_metadata_loaders,
    )

    monkeypatch.setenv('LIGHTDB_SYNC_TREE', '1')
    qapp()
    conn = GatedConn(tables=('t0',), block=False)
    tree = _setup_tree(conn)
    try:
        table = _prepare_table_nodes(tree)
        monkeypatch.setenv('LIGHTDB_SYNC_TREE', '0')
        conn.arm_block()
        table.setExpanded(True)
        qapp().processEvents()
        assert wait_until(conn.columns_started.is_set)
        assert wait_until(
            lambda: any(state.get('thread_id') == 4242
                        for state in tree._table_meta_loaders.values()))
        token = table.data(0, 256 + 2)
        assert token in tree._table_meta_loaders
        assert cancel_table_metadata_loaders(tree) == 1
        assert conn.killed == [4242]
        assert not tree._table_meta_loaders
        assert table.data(0, 256 + 2) is None
        assert table.childCount() == 0
        assert tree.table_cache_size() == 0

        # Even an explicit late delivery after cancellation is ignored.
        tree._on_table_meta_ready(
            table, token,
            {'columns': [{'name': 'stale'}], 'indexes': [], 'triggers': []},
            '')
        assert table.childCount() == 0
        assert tree.table_cache_size() == 0
        conn.release()
        time.sleep(0.05)
        qapp().processEvents()
        assert table.childCount() == 0
        assert tree.table_cache_size() == 0
    finally:
        conn.release()
        tree.close()


def test_table_expand_worker_error_clears_loading(monkeypatch):
    monkeypatch.setenv('LIGHTDB_SYNC_TREE', '1')
    qapp()
    conn = GatedConn(tables=('t0',), block=False)
    tree = _setup_tree(conn)
    try:
        table = _prepare_table_nodes(tree)
        monkeypatch.setenv('LIGHTDB_SYNC_TREE', '0')
        conn.fail_switch = True
        table.setExpanded(True)
        qapp().processEvents()
        assert wait_until(lambda: not tree._table_meta_loaders)
        qapp().processEvents()
        assert table.data(0, 256 + 2) is None
        assert table.childCount() >= 2
        assert table.child(0).text(0) == i18n.t('tree.no_columns')
        assert tree.table_cache_size() == 1
        assert tree._table_cache[('c1', 'db1', 't0')] == {
            'columns': [], 'indexes': [], 'triggers': []}
    finally:
        conn.release()
        tree.close()


def test_close_cancels_metadata_worker(monkeypatch):
    monkeypatch.setenv('LIGHTDB_SYNC_TREE', '1')
    qapp()
    conn = GatedConn(tables=('t0',), block=False)
    tree = _setup_tree(conn)
    try:
        table = _prepare_table_nodes(tree)
        monkeypatch.setenv('LIGHTDB_SYNC_TREE', '0')
        conn.arm_block()
        table.setExpanded(True)
        qapp().processEvents()
        assert wait_until(conn.columns_started.is_set)
        assert tree._table_meta_loaders
        state = next(iter(tree._table_meta_loaders.values()))
        tree.close()
        assert state['cancel'].is_set()
        assert not tree._table_meta_loaders
        conn.release()
        time.sleep(0.05)
        qapp().processEvents()
    finally:
        conn.release()
        tree.close()
