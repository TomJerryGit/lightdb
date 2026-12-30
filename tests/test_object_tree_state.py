"""v4.1.2: Object Browser refresh keeps its view, selection and filter."""
import os
from types import SimpleNamespace

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from lightdb_studio.ui.object_tree import (  # noqa: E402
    NODE_DB, NODE_TABLE, NODE_TABLE_FOLDER, ObjectTree,
)
from lightdb_studio.ui.object_tree_state import (  # noqa: E402
    load_persisted_view, restore_view_state, resume_view_state,
    save_persisted_view, view_key,
)


def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class FakeConn:
    def __init__(self, table_count=12, name='c1'):
        self.config = SimpleNamespace(
            name=name, host='h', port=8898, user='root')
        self.db = ''
        self.tables = [f'table_{i:03d}' for i in range(table_count)]

    def get_databases(self):
        return ['db1', 'db2']

    def get_tables(self):
        return list(self.tables)

    def switch_database(self, db):
        self.db = db

    def get_columns(self, table):
        return [{'name': 'id', 'type': 'INT', 'null': 'NO', 'key': 'PRI'}]

    def query(self, sql, params=None):
        up = str(sql).upper()
        if 'SHOW' in up:
            return [], []
        return ['id'], [[1]]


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


def _setup_tree():
    tree = ObjectTree()
    tree.add_connection(FakeConn().config, FakeConn())
    return tree


def test_refresh_preserves_expansion_selection_and_filter():
    qapp()
    tree = _setup_tree()
    try:
        db1 = _node(tree, NODE_DB, 'db1')
        tree._load_db_children(db1)
        db1.setExpanded(True)
        folder = next(
            i for i in _items(tree)
            if i.data(0, 256) == (NODE_TABLE_FOLDER, 'tables')
            and i.parent() is db1)
        folder.setExpanded(True)
        table3 = _node(tree, NODE_TABLE, 'table_003')
        table3.setExpanded(True)
        tree.tree.setCurrentItem(_node(tree, NODE_TABLE, 'table_004'))
        _node(tree, NODE_TABLE, 'table_005').setSelected(True)
        tree.filter_edit.setText('table_00')
        qapp().processEvents()

        assert tree.refresh_all() == []
        qapp().processEvents()

        assert tree.filter_edit.text() == 'table_00'
        assert tree._filter_text == 'table_00'
        db1b = _node(tree, NODE_DB, 'db1')
        assert db1b is not None and db1b.isExpanded()
        folderb = next(
            i for i in _items(tree)
            if i.data(0, 256) == (NODE_TABLE_FOLDER, 'tables')
            and i.parent() is db1b)
        assert folderb.isExpanded()
        table3b = _node(tree, NODE_TABLE, 'table_003')
        assert table3b.isExpanded()
        assert table3b.childCount() >= 2
        assert tree.tree.currentItem().data(0, 256) == (
            NODE_TABLE, 'table_004')
        selected = {i.data(0, 256)[1] for i in tree.tree.selectedItems()
                    if i.data(0, 256)}
        assert {'table_004', 'table_005'} <= selected
    finally:
        tree.close()


def test_filter_result_survives_refresh():
    qapp()
    tree = _setup_tree()
    try:
        tree.filter_edit.setText('table_003')
        qapp().processEvents()
        before = {i.text(0) for i in _items(tree)
                  if i.data(0, 256) and i.data(0, 256)[0] == NODE_TABLE
                  and not i.isHidden()}
        assert before == {'table_003'}
        assert tree.refresh_all() == []
        qapp().processEvents()
        after = {i.text(0) for i in _items(tree)
                 if i.data(0, 256) and i.data(0, 256)[0] == NODE_TABLE
                 and not i.isHidden()}
        assert after == {'table_003'}
        assert tree.filter_edit.text() == 'table_003'
    finally:
        tree.close()


def test_late_async_table_expands_when_resumed():
    qapp()
    tree = _setup_tree()
    try:
        key = ('table', 'c1', 'db1', '', 'table_003')
        state = {
            'expanded': {key}, 'selected': set(), 'current_chain': [],
            'anchor': None, 'scroll_y': 0, 'scroll_x': 0,
            'filter_text': '', 'focus_filter': False, 'focus_tree': False,
        }
        db1 = _node(tree, NODE_DB, 'db1')
        restore_view_state(tree, state)
        assert key in tree._pending_expansion
        tree._load_db_children(db1)
        assert _node(tree, NODE_TABLE, 'table_003') is not None
        resume_view_state(tree)
        assert _node(tree, NODE_TABLE, 'table_003').isExpanded()
        assert view_key(_node(tree, NODE_TABLE, 'table_003')) == key
        assert key not in tree._pending_expansion
    finally:
        tree.close()


def test_filter_enter_opens_first_match_and_badge_clears():
    qapp()
    tree = _setup_tree()
    tree.show()
    qapp().processEvents()
    try:
        opened = []
        tree.table_double_clicked.connect(opened.append)
        tree.filter_edit.setText('table_003')
        qapp().processEvents()
        assert tree.filter_count_label.isVisible()
        assert tree.filter_count_label.text() == '匹配 2 张表'
        tree.filter_edit.returnPressed.emit()
        qapp().processEvents()
        assert opened == ['table_003']
        tree._clear_filter()
        qapp().processEvents()
        assert tree.filter_edit.text() == ''
        assert tree.filter_count_label.isHidden()
    finally:
        tree.close()


def test_stale_table_result_ignored_and_error_has_retry():
    from PySide6.QtCore import Qt
    from lightdb_studio.ui.object_tree_model import ObjectTreeItem

    from lightdb_studio.ui.object_tree import NODE_TABLES_RETRY

    qapp()
    tree = _setup_tree()
    try:
        folder = ObjectTreeItem(tree.tree)
        folder.setData(0, Qt.UserRole, (NODE_TABLE_FOLDER, 'tables'))
        folder.setData(0, Qt.UserRole + 1, {'conn': 'c1', 'db': 'db1'})
        folder.setData(0, Qt.UserRole + 2, 7)
        tree._on_tables_ready(folder, 6, ['stale_table'], '')
        assert folder.childCount() == 0
        folder.setData(0, Qt.UserRole + 2, 8)
        tree._on_tables_ready(folder, 8, [], 'boom')
        assert folder.childCount() == 1
        assert folder.child(0).data(0, Qt.UserRole)[0] == NODE_TABLES_RETRY
        assert folder.data(0, Qt.UserRole + 2) is None
        folder.takeChildren()
        folder.setData(0, Qt.UserRole + 2, 9)
        tree._on_tables_ready(folder, 9, [], '')
        assert folder.childCount() == 1
        assert folder.child(0).text(0) == '（无表）'
    finally:
        tree.close()


def test_object_browser_more_menu_exposes_deferred_actions():
    from lightdb_studio.ui.object_tree_toolbar import populate_more_menu

    qapp()
    tree = _setup_tree()
    try:
        assert tree.more_btn is not None
        assert tree.group_filter.isHidden()
        menu = tree.more_btn.menu()
        populate_more_menu(tree, menu)
        texts = [a.text() for a in menu.actions() if not a.isSeparator()]
        assert any('刷新当前连接' in t for t in texts)
        assert any('刷新全部连接' in t for t in texts)
        assert any('折叠全部' in t for t in texts)
        sub = getattr(tree, '_more_group_menu', None)
        assert sub is not None and sub.actions()
        assert any('全部分组' in a.text() for a in sub.actions())
        search_menu = getattr(tree, '_more_search_menu', None)
        assert search_menu is not None and len(search_menu.actions()) == 2
        search_menu.actions()[0].setChecked(True)
        assert tree._search_columns is True
    finally:
        tree.close()


def test_persisted_view_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv('LIGHTDB_STUDIO_LAYOUT_DIR', str(tmp_path / 'layout'))
    qapp()
    tree = _setup_tree()
    try:
        db1 = _node(tree, NODE_DB, 'db1')
        tree._load_db_children(db1)
        db1.setExpanded(True)
        table3 = _node(tree, NODE_TABLE, 'table_003')
        table3.setExpanded(True)
        tree.tree.setCurrentItem(_node(tree, NODE_TABLE, 'table_004'))
        _node(tree, NODE_TABLE, 'table_005').setSelected(True)
        tree.filter_edit.setText('table_00')
        qapp().processEvents()
        assert save_persisted_view(tree) is True
        loaded = load_persisted_view()
        assert loaded is not None
        assert ('table', 'c1', 'db1', '', 'table_003') in loaded['expanded']
        assert loaded['filter_text'] == 'table_00'

        tree2 = _setup_tree()
        try:
            restore_view_state(tree2, loaded)
            qapp().processEvents()
            assert _node(tree2, NODE_DB, 'db1').isExpanded()
            assert _node(tree2, NODE_TABLE, 'table_003').isExpanded()
            assert tree2.filter_edit.text() == 'table_00'
        finally:
            tree2.close()
    finally:
        tree.close()


def test_table_batches_render_progressively_and_finish():
    import time
    from PySide6.QtCore import Qt
    from lightdb_studio.ui.object_tree_model import ObjectTreeItem

    qapp()
    tree = _setup_tree()
    try:
        folder = ObjectTreeItem(tree.tree)
        folder.setData(0, Qt.UserRole, (NODE_TABLE_FOLDER, 'tables'))
        folder.setData(0, Qt.UserRole + 1, {'conn': 'c1', 'db': 'db1'})
        folder.setData(0, Qt.UserRole + 2, 77)
        names = [f'batch_{i:03d}' for i in range(240)]
        tree._on_tables_ready(folder, 77, names, '')
        assert 0 < folder.childCount() < len(names)
        deadline = time.monotonic() + 3
        while folder.childCount() < len(names) and time.monotonic() < deadline:
            qapp().processEvents()
            time.sleep(0.01)
        qapp().processEvents()
        assert folder.childCount() == len(names)
        assert folder.data(0, Qt.UserRole + 2) is None
        assert tree._table_count == len(names)
        assert not getattr(tree, '_table_batches', {})
    finally:
        tree.close()


def test_cancel_table_loaders_sets_event_and_kills_session():
    import threading
    from lightdb_studio.ui.object_tree_async import cancel_table_loaders

    qapp()
    tree = _setup_tree()
    try:
        killed = []
        tree.connections['c1'].kill_connection = (
            lambda tid: killed.append(tid))
        event = threading.Event()
        tree._table_loaders = {
            9: {'cancel': event, 'thread_id': 4242,
                'conn_name': 'c1', 'token': 9},
        }
        assert cancel_table_loaders(tree) == 1
        assert event.is_set()
        assert killed == [4242]
        assert tree._table_loaders == {}
    finally:
        tree.close()


def test_column_name_search_finds_tables_by_column():
    import time
    from lightdb_studio.ui.object_tree_search import set_search_option

    qapp()
    tree = _setup_tree()
    try:
        tree.filter_edit.setText('id')
        qapp().processEvents()
        assert tree._visible_table_count() == 0
        set_search_option(tree, 'columns', True)
        qapp().processEvents()
        assert tree._search_columns is True
        deadline = time.monotonic() + 5
        while (tree._column_index is None or tree._column_search_state is not None) \
                and time.monotonic() < deadline:
            qapp().processEvents()
            time.sleep(0.01)
        qapp().processEvents()
        assert tree._column_index
        assert tree._visible_table_count() == 24
        names = {i.text(0) for i in _items(tree)
                 if i.data(0, 256) and i.data(0, 256)[0] == NODE_TABLE
                 and not i.isHidden()}
        assert 'table_000' in names and 'table_011' in names
    finally:
        tree.close()


def test_current_connection_only_search_scope():
    from lightdb_studio.ui.object_tree_search import set_search_option

    qapp()
    tree = ObjectTree()
    c1 = FakeConn(name='c1')
    c2 = FakeConn(name='c2')
    tree.add_connection(c1.config, c1)
    tree.add_connection(c2.config, c2)
    try:
        root2 = tree._find_connection_item('c2')
        tree.tree.setCurrentItem(root2)
        tree.filter_edit.setText('table_00')
        qapp().processEvents()
        assert tree._visible_table_count() == 40
        set_search_option(tree, 'current_connection', True)
        qapp().processEvents()
        visible = [i for i in _items(tree)
                   if i.data(0, 256) and i.data(0, 256)[0] == NODE_TABLE
                   and not i.isHidden()]
        assert len(visible) == 20
        assert all((i.data(0, 256 + 1) or {}).get('conn') == 'c2'
                   for i in visible)
    finally:
        tree.close()


def test_database_switch_signal_from_tree_paths():
    """Shell context refresh depends on these emits (v4.4.0 milestone 1)."""
    qapp()
    tree = _setup_tree()
    try:
        seen = []
        tree.database_switched.connect(seen.append)
        tree._load_db_children(_node(tree, NODE_DB, 'db1'))
        assert seen == ['db1']
        tree.select_connection('c1')
        tree._switch_database('db2')
        assert seen == ['db1', 'db2']
    finally:
        tree.close()
