"""v4.2.0: Object Browser uses QAbstractItemModel + QTreeView."""
import ast
import os
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from lightdb_studio.ui.object_tree import (  # noqa: E402
    NODE_DB, NODE_TABLE, NODE_TABLE_FOLDER, ObjectTree, mono_tree_icon,
)
from lightdb_studio.ui.object_tree_model import (  # noqa: E402
    ObjectTreeItem, ObjectTreeModel,
)


def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class FakeConn:
    def __init__(self, name='c1', table_count=3):
        self.config = SimpleNamespace(
            name=name, host='h', port=8898, user='root')
        self.db = ''
        self.tables = [f'table_{i:03d}' for i in range(table_count)]

    def get_databases(self):
        return ['db1']

    def get_tables(self):
        return list(self.tables)

    def switch_database(self, db):
        self.db = db

    def get_columns(self, table):
        return [{'name': 'id', 'type': 'INT', 'null': 'NO', 'key': 'PRI'}]

    def query(self, sql, params=None):
        return [], []


def _setup_tree(table_count=3):
    tree = ObjectTree()
    tree.add_connection(FakeConn(table_count=table_count).config,
                        FakeConn(table_count=table_count))
    return tree


def _db_item(tree):
    conn = tree.tree.topLevelItem(0)
    return next(conn.child(i) for i in range(conn.childCount())
                if conn.child(i).data(0, 256)
                and conn.child(i).data(0, 256)[0] == NODE_DB)


def _table_item(tree):
    db = _db_item(tree)
    if db.childCount() == 1 and db.child(0).text(0) == '加载中...':
        tree._load_db_children(db)
    folder = next(db.child(i) for i in range(db.childCount())
                  if db.child(i).data(0, 256)
                  and db.child(i).data(0, 256)[0] == NODE_TABLE_FOLDER)
    return folder.child(0)


def test_object_tree_uses_qtreeview_and_real_model():
    from PySide6.QtCore import QAbstractItemModel
    from PySide6.QtWidgets import QTreeView

    qapp()
    tree = _setup_tree()
    try:
        assert isinstance(tree.tree, QTreeView)
        assert isinstance(tree.tree.model(), QAbstractItemModel)
        assert isinstance(tree.tree.model(), ObjectTreeModel)
        assert tree.model is tree.tree.model()
    finally:
        tree.close()


def test_object_tree_modules_do_not_import_qtreewidget():
    ui = Path(__file__).resolve().parents[1] / 'lightdb_studio' / 'ui'
    for name in ('object_tree.py', 'object_tree_model.py',
                 'object_tree_view.py', 'object_tree_async.py',
                 'object_tree_state.py', 'object_tree_search.py',
                 'object_tree_toolbar.py'):
        source = (ui / name).read_text(encoding='utf-8')
        parsed = ast.parse(source)
        for node in ast.walk(parsed):
            if isinstance(node, ast.ImportFrom) and \
                    node.module == 'PySide6.QtWidgets':
                imported = {alias.name for alias in node.names}
                assert not (imported & {'QTreeWidget', 'QTreeWidgetItem'}), (
                    name, imported)


def test_model_roles_and_index_roundtrip():
    from PySide6.QtCore import Qt

    qapp()
    tree = ObjectTree()
    try:
        item = ObjectTreeItem(tree.tree, [])
        item.setText(0, 'alpha')
        item.setData(0, Qt.UserRole, (NODE_TABLE, 'alpha'))
        item.setData(0, Qt.UserRole + 1, {'conn': 'c1', 'db': 'db1'})
        item.setToolTip(0, 'tip')
        item.setIcon(0, mono_tree_icon(NODE_TABLE))
        model = tree.tree.model()
        index = item.index()
        assert index.isValid()
        assert model.parent(index).isValid() is False
        assert model.rowCount(index.parent()) == 1
        assert model.columnCount(index) == 1
        assert model.data(index, Qt.DisplayRole) == 'alpha'
        assert model.data(index, Qt.UserRole) == (NODE_TABLE, 'alpha')
        assert model.data(index, Qt.UserRole + 1)['conn'] == 'c1'
        assert model.data(index, Qt.ToolTipRole) == 'tip'
        assert not model.data(index, Qt.DecorationRole).isNull()
        child = ObjectTreeItem(item, ['child'])
        child.setData(0, Qt.UserRole, (NODE_DB, 'db1'))
        child_index = child.index()
        assert model.parent(child_index) == index
        assert model.index(0, 0, index) == child_index
        assert model.rowCount(index) == 1
    finally:
        tree.close()


def test_model_row_signals_for_insert_and_remove():
    qapp()
    tree = ObjectTree()
    try:
        model = tree.tree.model()
        inserted = []
        removed = []
        changed = []
        model.rowsInserted.connect(
            lambda parent, first, last: inserted.append((first, last)))
        model.rowsRemoved.connect(
            lambda parent, first, last: removed.append((first, last)))
        model.dataChanged.connect(
            lambda top_left, bottom_right, roles: changed.append(
                (top_left.row(), list(roles))))
        parent = ObjectTreeItem(tree.tree)
        item = ObjectTreeItem(parent, ['table_000'])
        item.setData(0, 256, ('table', 'table_000'))
        assert inserted == [(0, 0), (0, 0)]
        assert changed and changed[-1][1] == [256]
        assert parent.childCount() == 1
        tree.tree.takeTopLevelItem(0)
        assert removed == [(0, 0)]
        assert not parent.is_attached()
    finally:
        tree.close()


def test_removing_current_row_uses_qt_style_fallback():
    qapp()
    tree = ObjectTree()
    try:
        items = [ObjectTreeItem(tree.tree, [name]) for name in ('a', 'b', 'c')]
        tree.tree.setCurrentItem(items[1])
        qapp().processEvents()
        tree.tree.takeTopLevelItem(1)
        assert tree.tree.currentItem().text(0) == 'c'
        assert [i.text(0) for i in tree.tree.selectedItems()] == ['c']

        tree.tree.takeTopLevelItem(1)        # remove current last row 'c'
        assert tree.tree.currentItem().text(0) == 'a'
        assert [i.text(0) for i in tree.tree.selectedItems()] == ['a']

        parent = tree.tree.topLevelItem(0)
        only = ObjectTreeItem(parent, ['only'])
        tree.tree.setCurrentItem(only)
        qapp().processEvents()
        parent.removeChild(only)              # only child -> parent
        assert tree.tree.currentItem() == parent
        assert tree.tree.selectedItems() == [parent]
    finally:
        tree.close()


def test_child_indicator_policy_accepts_qt_enums():
    from PySide6.QtWidgets import QTreeWidgetItem

    qapp()
    tree = ObjectTree()
    try:
        item = ObjectTreeItem(tree.tree)
        model = tree.tree.model()
        item.setChildIndicatorPolicy(QTreeWidgetItem.ShowIndicator)
        assert model.hasChildren(item.index()) is True
        item.setChildIndicatorPolicy(QTreeWidgetItem.DontShowIndicator)
        assert model.hasChildren(item.index()) is False
        assert ObjectTreeItem.ShowIndicator == int(QTreeWidgetItem.ShowIndicator.value)
        assert ObjectTreeItem.DontShowIndicator == int(
            QTreeWidgetItem.DontShowIndicator.value)
    finally:
        tree.close()


def test_stale_and_foreign_indexes_are_rejected_safely():
    from PySide6.QtCore import QModelIndex, Qt

    qapp()
    tree = ObjectTree()
    other = ObjectTree()
    try:
        parent = ObjectTreeItem(tree.tree)
        ObjectTreeItem(parent, ['child1'])
        ObjectTreeItem(parent, ['child2'])
        old_index = parent.index()
        tree.tree.takeTopLevelItem(0)
        model = tree.tree.model()
        assert not parent.is_attached()
        assert model.rowCount(old_index) == 0
        assert model.hasChildren(old_index) is False
        assert not model.index(0, 0, old_index).isValid()
        assert model.data(old_index, Qt.DisplayRole) is None
        assert model.take_children(parent._node) == []

        other_item = ObjectTreeItem(other.tree, ['foreign'])
        foreign = other_item.index()
        assert model.rowCount(foreign) == 0
        assert model.hasChildren(foreign) is False
        assert not model.index(0, 0, foreign).isValid()
        assert model.data(foreign, Qt.DisplayRole) is None
        assert model.flags(foreign) == Qt.NoItemFlags
        assert not model.index(0, 0, QModelIndex()).isValid()
    finally:
        tree.close()
        other.close()


def test_lazy_table_indicator_and_expand_through_view():
    qapp()
    tree = _setup_tree()
    try:
        table = _table_item(tree)
        model = tree.tree.model()
        index = table.index()
        assert model.rowCount(index) == 0
        assert model.hasChildren(index) is True
        table.setExpanded(True)
        qapp().processEvents()
        assert table.childCount() >= 2
        assert tree.table_cache_size() == 1
        assert model.hasChildren(index) is True
    finally:
        tree.close()


def test_filter_hides_table_rows_in_the_view():
    qapp()
    tree = _setup_tree()
    try:
        tree.filter_edit.setText('table_001')
        qapp().processEvents()
        visible = []
        for conn_i in range(tree.tree.topLevelItemCount()):
            conn = tree.tree.topLevelItem(conn_i)
            for db_i in range(conn.childCount()):
                db = conn.child(db_i)
                for folder_i in range(db.childCount()):
                    folder = db.child(folder_i)
                    for table_i in range(folder.childCount()):
                        table = folder.child(table_i)
                        if table.data(0, 256) and \
                                table.data(0, 256)[0] == NODE_TABLE:
                            if not table.isHidden():
                                visible.append(table.data(0, 256)[1])
        assert visible == ['table_001']
        assert tree.tree.isRowHidden(
            _table_item(tree).index().row(),
            _table_item(tree).index().parent()) is True
    finally:
        tree.close()
