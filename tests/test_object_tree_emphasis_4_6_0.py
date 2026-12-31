"""v4.6.0: current connection / active database emphasis in Object Browser."""
import os
from types import SimpleNamespace

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('LIGHTDB_ALLOW_EMPTY_PASSWORD', '1')


def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class FakeConn:
    def __init__(self, name='c1', database='db1', color='',
                 databases=('db1', 'db2')):
        self.config = SimpleNamespace(
            name=name, host='h', port=8898, user='root',
            database=database, color=color, group='')
        self.db = database
        self.databases = list(databases)
        self.tables = ['table_000', 'table_001']
        self.switched = []

    def get_databases(self):
        return list(self.databases)

    def get_tables(self):
        return list(self.tables)

    def switch_database(self, db):
        self.db = db
        self.config.database = db
        self.switched.append(db)

    def get_columns(self, table):
        return [{'name': 'id', 'type': 'INT', 'null': 'NO', 'key': 'PRI'}]

    def query(self, sql, params=None):
        return [], []

    def close(self):
        pass


@pytest.fixture(autouse=True)
def _headless_env(tmp_path, monkeypatch):
    monkeypatch.setenv('HOME', str(tmp_path / 'home'))
    monkeypatch.setenv('USERPROFILE', str(tmp_path / 'home'))
    monkeypatch.setenv('LIGHTDB_STUDIO_LAYOUT_DIR', str(tmp_path / 'layout'))
    from lightdb_studio.utils.i18n import i18n
    old = i18n.lang
    i18n.set_lang('zh_CN')
    yield
    i18n.set_lang(old)


def _make_tree(*conns):
    from lightdb_studio.ui.object_tree import ObjectTree
    tree = ObjectTree()
    for conn in conns:
        tree.add_connection(conn.config, conn)
    return tree


def _conn_item(tree, name):
    item = tree._find_connection_item(name)
    assert item is not None
    return item


def _db_item(tree, conn_name, db_name):
    root = _conn_item(tree, conn_name)
    for i in range(root.childCount()):
        child = root.child(i)
        data = child.data(0, 256)
        if data and data[0] == 'db' and data[1] == db_name:
            return child
    raise AssertionError(f'missing db {conn_name}.{db_name}')


def _fg_name(item):
    from PySide6.QtCore import Qt
    brush = item.data(0, Qt.ForegroundRole)
    if brush is None:
        return None
    return brush.color().name().lower()


def _bold(item):
    from PySide6.QtCore import Qt
    font = item.data(0, Qt.FontRole)
    return bool(font is not None and font.bold())


def _assert_emphasized(item, accent):
    from PySide6.QtGui import QColor
    assert _bold(item), item.data(0, 256)
    color = _fg_name(item)
    assert color == QColor(accent).name().lower()


def _assert_db_restored(item):
    assert not _bold(item)
    assert _fg_name(item) is None


def _accent():
    from lightdb_studio.ui.theme import theme_color
    return theme_color('accent')


def test_current_connection_and_active_database_are_emphasized():
    from PySide6.QtCore import Qt

    app = qapp()
    c1 = FakeConn('c1', database='db2', color='#ff8800')
    c2 = FakeConn('c2', database='db2', color='#00aa88')
    tree = _make_tree(c1, c2)
    try:
        accent = _accent()
        c1_root = _conn_item(tree, 'c1')
        c1_db1 = _db_item(tree, 'c1', 'db1')
        c1_db2 = _db_item(tree, 'c1', 'db2')
        c2_root = _conn_item(tree, 'c2')
        c2_db1 = _db_item(tree, 'c2', 'db1')
        c2_db2 = _db_item(tree, 'c2', 'db2')
        assert tree.tree.currentItem() == c1_root

        _assert_emphasized(c1_root, accent)
        _assert_emphasized(c1_db2, accent)
        _assert_db_restored(c1_db1)
        assert _fg_name(c2_root) == '#00aa88'
        assert not _bold(c2_db2)

        # The active database follows config.database, not the selected DB
        # node: selecting db1 under c1 still emphasizes c1's db2.
        tree.tree.setCurrentItem(c1_db1)
        app.processEvents()
        assert tree.tree.currentItem() == c1_db1
        _assert_emphasized(c1_root, accent)
        _assert_emphasized(c1_db2, accent)
        _assert_db_restored(c1_db1)
        assert _fg_name(c2_root) == '#00aa88'

        # Moving to a c2 node moves emphasis to c2 + c2's active DB and
        # restores c1's user-configured color and db base style.
        tree.tree.setCurrentItem(c2_db2)
        app.processEvents()
        _assert_emphasized(c2_root, accent)
        _assert_emphasized(c2_db2, accent)
        _assert_db_restored(c2_db1)
        assert _fg_name(c1_root) == '#ff8800'
        _assert_db_restored(c1_db2)
        assert c1_root.text(0) == 'c1'
        assert c2_db2.text(0) == 'db2'
        assert tree.tree.currentItem() == c2_db2

        # Selecting the connection root itself works too.
        tree.tree.setCurrentItem(c1_root)
        app.processEvents()
        _assert_emphasized(c1_root, accent)
        _assert_emphasized(c1_db2, accent)
        assert _fg_name(c2_root) == '#00aa88'
        assert not _bold(c2_db2)

        # Clearing the current item restores every base style.
        tree.tree.setCurrentItem(None)
        tree.refresh_emphasis()
        app.processEvents()
        assert _fg_name(c1_root) == '#ff8800'
        assert _fg_name(c2_root) == '#00aa88'
        assert not _bold(c1_db2)
        assert not _bold(c2_db2)
        assert c1_root.text(0) == 'c1'
        assert tree.tree.currentItem() is None
    finally:
        tree.close()
        app.processEvents()


def test_refresh_emphasis_rereads_theme_accent():
    import lightdb_studio.ui.object_tree_emphasis as emphasis_module

    app = qapp()
    tree = _make_tree(FakeConn('c1', database='db1', color='#ff8800'))
    try:
        monkeypatch_color = '#123456'
        original = emphasis_module.theme_color
        emphasis_module.theme_color = lambda key, default=None, theme_name=None: (
            monkeypatch_color if key == 'accent' else '#000000')
        try:
            tree.refresh_emphasis()
            _assert_emphasized(_conn_item(tree, 'c1'), '#123456')
            _assert_emphasized(_db_item(tree, 'c1', 'db1'), '#123456')
            monkeypatch_color = '#abcdef'
            tree.refresh_emphasis()
            _assert_emphasized(_conn_item(tree, 'c1'), '#abcdef')
            _assert_emphasized(_db_item(tree, 'c1', 'db1'), '#abcdef')
        finally:
            emphasis_module.theme_color = original
        tree.refresh_emphasis()
        _assert_emphasized(_conn_item(tree, 'c1'), _accent())
        _assert_emphasized(_db_item(tree, 'c1', 'db1'), _accent())
    finally:
        tree.close()
        app.processEvents()


def test_emphasis_moves_when_database_switches_and_db_node_expands():
    app = qapp()
    c1 = FakeConn('c1', database='db1')
    c2 = FakeConn('c2', database='db2')
    tree = _make_tree(c1, c2)
    try:
        accent = _accent()
        c1_root = _conn_item(tree, 'c1')
        c1_db1 = _db_item(tree, 'c1', 'db1')
        c1_db2 = _db_item(tree, 'c1', 'db2')
        tree.tree.setCurrentItem(c1_root)
        app.processEvents()
        _assert_emphasized(c1_db1, accent)
        assert not _bold(c1_db2)

        assert tree.switch_database('db2') is True
        app.processEvents()
        assert c1.config.database == 'db2'
        _assert_emphasized(c1_root, accent)
        _assert_emphasized(c1_db2, accent)
        assert not _bold(c1_db1)
        assert tree.tree.currentItem() == c1_root

        tree._switch_database('db1')
        app.processEvents()
        _assert_emphasized(c1_db1, accent)
        assert not _bold(c1_db2)

        # Expanding db2 switches c1's database and moves emphasis.
        tree._on_expand(_db_item(tree, 'c1', 'db2'))
        app.processEvents()
        assert c1.config.database == 'db2'
        _assert_emphasized(_db_item(tree, 'c1', 'db2'), accent)
        assert not _bold(_db_item(tree, 'c1', 'db1'))

        # The database_switched signal alone is enough as well.
        c1.config.database = 'db1'
        tree.database_switched.emit('db1')
        app.processEvents()
        _assert_emphasized(_db_item(tree, 'c1', 'db1'), accent)
        assert not _bold(_db_item(tree, 'c1', 'db2'))
        assert tree.tree.currentItem() == c1_root
    finally:
        tree.close()
        app.processEvents()


def test_emphasis_is_idempotent_and_preserves_user_colors():
    from PySide6.QtGui import QColor
    from lightdb_studio.ui import object_tree_emphasis as emphasis_module
    from lightdb_studio.ui.object_tree_emphasis import refresh_emphasis

    app = qapp()
    c1 = FakeConn('c1', database='db1', color='#ff8800')
    c2 = FakeConn('c2', database='db2', color='#00aa88')
    tree = _make_tree(c1, c2)
    try:
        accent = _accent()
        c1_root = _conn_item(tree, 'c1')
        c2_root = _conn_item(tree, 'c2')
        c1_db1 = _db_item(tree, 'c1', 'db1')
        for _ in range(3):
            refresh_emphasis(tree)
            app.processEvents()
        _assert_emphasized(c1_root, accent)
        _assert_emphasized(c1_db1, accent)
        assert _fg_name(c2_root) == '#00aa88'
        assert c2_root.data(0, emphasis_module.EMPHASIS_APPLIED_ROLE) is None
        assert c1_root.data(0, emphasis_module.EMPHASIS_APPLIED_ROLE) is True
        base_fg = c1_root.data(0, emphasis_module.BASE_FOREGROUND_ROLE)
        assert base_fg is not None
        assert QColor(base_fg.color()) == QColor('#ff8800')
        assert c1_db1.data(0, emphasis_module.BASE_FONT_ROLE) is None
        assert c1_db1.data(0, emphasis_module.BASE_FOREGROUND_ROLE) is None
        assert c1_root.text(0) == 'c1'
        assert tree.tree.currentItem() == c1_root

        for _ in range(2):
            tree.tree.setCurrentItem(c2_root)
            refresh_emphasis(tree)
            app.processEvents()
            _assert_emphasized(c2_root, accent)
            assert _fg_name(c1_root) == '#ff8800'
            assert not _bold(c1_db1)
            assert c1_root.data(0, emphasis_module.EMPHASIS_APPLIED_ROLE) is False
            tree.tree.setCurrentItem(c1_root)
            refresh_emphasis(tree)
            app.processEvents()
            _assert_emphasized(c1_root, accent)
            assert _fg_name(c2_root) == '#00aa88'
        tree.tree.setCurrentItem(c2_root)
        tree.refresh_emphasis()
        app.processEvents()
        assert _fg_name(c1_root) == '#ff8800'
        assert c1_root.data(0, 256) == ('conn', 'c1')
    finally:
        tree.close()
        app.processEvents()


def test_emphasis_refreshes_after_refresh_all_add_and_remove():
    from lightdb_studio.ui.object_tree_emphasis import refresh_emphasis

    app = qapp()
    c1 = FakeConn('c1', database='db1', color='#ff8800')
    c2 = FakeConn('c2', database='db2', color='#00aa88')
    tree = _make_tree(c1, c2)
    try:
        accent = _accent()
        tree.tree.setCurrentItem(_conn_item(tree, 'c1'))
        app.processEvents()
        _assert_emphasized(_conn_item(tree, 'c1'), accent)
        _assert_emphasized(_db_item(tree, 'c1', 'db1'), accent)

        assert tree.refresh_all() == []
        app.processEvents()
        c1_root = _conn_item(tree, 'c1')
        c2_root = _conn_item(tree, 'c2')
        _assert_emphasized(c1_root, accent)
        _assert_emphasized(_db_item(tree, 'c1', 'db1'), accent)
        assert _fg_name(c2_root) == '#00aa88'
        assert tree.tree.currentItem() == c1_root

        c3 = FakeConn('c3', database='db3', color='#336699',
                      databases=('db3',))
        tree.add_connection(c3.config, c3)
        app.processEvents()
        _assert_emphasized(_conn_item(tree, 'c1'), accent)
        _assert_emphasized(_db_item(tree, 'c1', 'db1'), accent)
        assert _fg_name(_conn_item(tree, 'c3')) == '#336699'
        assert not _bold(_db_item(tree, 'c3', 'db3'))

        tree.remove_connection('c3')
        app.processEvents()
        _assert_emphasized(_conn_item(tree, 'c1'), accent)
        _assert_emphasized(_db_item(tree, 'c1', 'db1'), accent)

        tree.remove_connection('c1')
        app.processEvents()
        current = tree.tree.currentItem()
        if current is not None and current.data(0, 256) == ('conn', 'c2'):
            _assert_emphasized(_conn_item(tree, 'c2'), accent)
            _assert_emphasized(_db_item(tree, 'c2', 'db2'), accent)
        else:
            refresh_emphasis(tree)
            assert _fg_name(_conn_item(tree, 'c2')) == '#00aa88'

        tree.remove_connection('c2')
        tree.refresh_emphasis()
        app.processEvents()
        assert tree.tree.currentItem() is None
    finally:
        tree.close()
        app.processEvents()


def test_emphasis_public_api_is_safe_without_connections():
    from lightdb_studio.ui.object_tree import ObjectTree
    from lightdb_studio.ui.object_tree_emphasis import refresh_emphasis

    app = qapp()
    tree = ObjectTree()
    try:
        assert refresh_emphasis(tree) is None
        assert tree.refresh_emphasis() is None
        assert refresh_emphasis(None) is None
        assert tree.tree.currentItem() is None
    finally:
        tree.close()
        app.processEvents()
