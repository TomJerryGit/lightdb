"""v4.6.0: Object Browser visible search-scope chip and menu sync."""
import os
import time
from types import SimpleNamespace

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('LIGHTDB_ALLOW_EMPTY_PASSWORD', '1')


def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class FakeConn:
    def __init__(self, name='c1', table_count=6,
                 databases=('db1', 'db2'), database=''):
        self.config = SimpleNamespace(
            name=name, host='h', port=8898, user='root',
            database=database, color='', group='')
        self.db = database
        self.databases = list(databases)
        self.tables = [f'table_{i:03d}' for i in range(table_count)]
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


def _make_tree(conns=1):
    from lightdb_studio.ui.object_tree import ObjectTree
    tree = ObjectTree()
    for i in range(conns):
        conn = FakeConn(name=f'c{i + 1}')
        tree.add_connection(conn.config, conn)
    return tree


def _items(tree):
    out = []

    def walk(parent):
        for i in range(parent.childCount()):
            child = parent.child(i)
            out.append(child)
            walk(child)

    walk(tree.tree.invisibleRootItem())
    return out


def _visible_tables(tree):
    return [i for i in _items(tree)
            if i.data(0, 256) and i.data(0, 256)[0] == 'table'
            and not i.isHidden()]


def _all_tables(tree):
    return [i for i in _items(tree)
            if i.data(0, 256) and i.data(0, 256)[0] == 'table']


def _wait_table_nodes(tree, expected, timeout=5):
    deadline = time.monotonic() + timeout
    while len(_all_tables(tree)) < expected and time.monotonic() < deadline:
        qapp().processEvents()
        time.sleep(0.01)
    qapp().processEvents()


def _wait_visible_tables(tree, expected, timeout=5):
    deadline = time.monotonic() + timeout
    while len(_visible_tables(tree)) != expected \
            and time.monotonic() < deadline:
        qapp().processEvents()
        time.sleep(0.01)
    qapp().processEvents()


def _chip(tree):
    from PySide6.QtWidgets import QToolButton
    return tree.findChild(QToolButton, 'treeSearchScopeChip')


def test_scope_chip_is_installed_compact_and_shows_default_scope():
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QSizePolicy
    from lightdb_studio.utils.i18n import i18n

    app = qapp()
    tree = _make_tree()
    tree.show()
    app.processEvents()
    try:
        chip = _chip(tree)
        assert chip is not None
        assert tree.scope_chip is chip
        assert chip.objectName() == 'treeSearchScopeChip'
        assert chip.parentWidget() is tree.more_btn.parentWidget()
        assert chip.isVisible()
        assert not chip.isHidden()
        layout = chip.parentWidget().layout()
        assert abs(layout.indexOf(chip) - layout.indexOf(tree.more_btn)) == 1
        assert chip.text() == i18n.t('tree.scope_tables')
        expected_tip = chip.text() + '\n' + i18n.t('tree.scope_tip')
        assert chip.toolTip() == expected_tip
        assert chip.accessibleName() == expected_tip
        assert chip.toolButtonStyle() == Qt.ToolButtonTextOnly
        assert chip.menu() is not None
        assert chip.sizePolicy().horizontalPolicy() == QSizePolicy.Preferred
        assert chip.minimumSizeHint().width() == 0
        assert chip.minimumWidth() == 0
        assert chip.maximumWidth() <= 160
        assert tree.filter_edit.minimumWidth() == 90
        assert tree.minimumSizeHint().width() <= 320

        menu = chip.menu()
        menu.aboutToShow.emit()
        actions = [a for a in menu.actions() if not a.isSeparator()]
        assert len(actions) == 2
        assert [a.text() for a in actions] == [
            i18n.t('tree.search_columns'),
            i18n.t('tree.search_current_conn')]
        assert all(a.isCheckable() for a in actions)
        assert not any(a.isChecked() for a in actions)
    finally:
        tree.close()
        app.processEvents()


def test_scope_chip_menu_toggles_options_and_invalidates_column_index():
    from lightdb_studio.utils.i18n import i18n

    app = qapp()
    tree = _make_tree()
    try:
        chip = _chip(tree)
        menu = chip.menu()
        menu.aboutToShow.emit()
        columns_action, current_action = [
            a for a in menu.actions() if not a.isSeparator()]

        tree._column_index = {('c1', 'db1', 'table_000'): {'id'}}
        tree._column_index_signature = ('stale',)
        columns_action.setChecked(True)
        app.processEvents()
        assert tree._search_columns is True
        assert tree._column_index is None
        assert tree._column_index_signature is None
        assert chip.text() == i18n.t('tree.scope_columns')
        assert chip.toolTip() == (
            chip.text() + '\n' + i18n.t('tree.scope_tip'))
        assert chip.accessibleName() == chip.toolTip()
        assert columns_action.isChecked()

        current_action.setChecked(True)
        app.processEvents()
        assert tree._search_current_connection is True
        assert chip.text() == i18n.t('tree.scope_both')

        columns_action.setChecked(False)
        app.processEvents()
        assert tree._search_columns is False
        assert chip.text() == i18n.t('tree.scope_current')

        current_action.setChecked(False)
        app.processEvents()
        assert tree._search_current_connection is False
        assert chip.text() == i18n.t('tree.scope_tables')
    finally:
        tree.close()
        app.processEvents()


def test_scope_chip_and_more_menu_search_options_stay_in_sync():
    from lightdb_studio.ui.object_tree_toolbar import (
        populate_more_menu, populate_scope_menu,
    )
    from lightdb_studio.utils.i18n import i18n

    app = qapp()
    tree = _make_tree()
    try:
        chip = _chip(tree)
        more_menu = tree.more_btn.menu()
        populate_more_menu(tree, more_menu)
        populate_scope_menu(tree, chip.menu())
        more_search = getattr(tree, '_more_search_menu')
        assert more_search is not None and len(more_search.actions()) == 2
        more_columns, more_current = more_search.actions()
        scope_columns = tree._scope_menu_actions['columns']
        scope_current = tree._scope_menu_actions['current_connection']

        more_columns.setChecked(True)
        app.processEvents()
        assert tree._search_columns is True
        assert chip.text() == i18n.t('tree.scope_columns')
        assert scope_columns.isChecked()

        scope_current.setChecked(True)
        app.processEvents()
        assert tree._search_current_connection is True
        assert chip.text() == i18n.t('tree.scope_both')
        assert more_current.isChecked()

        # Rebuilding the more menu keeps the option state from the chip.
        populate_more_menu(tree, more_menu)
        rebuilt = getattr(tree, '_more_search_menu').actions()
        assert [a.isChecked() for a in rebuilt] == [True, True]
        assert tree.more_btn.toolTip().startswith(i18n.t('tree.more_tip'))

        scope_columns.setChecked(False)
        app.processEvents()
        assert tree._search_columns is False
        assert tree._search_current_connection is True
        assert chip.text() == i18n.t('tree.scope_current')
        assert not getattr(tree, '_more_search_menu').actions()[0].isChecked()
        assert getattr(tree, '_more_search_menu').actions()[1].isChecked()
    finally:
        tree.close()
        app.processEvents()


def test_refresh_toolbar_texts_updates_chip_menus_and_more_tooltip():
    from lightdb_studio.ui.object_tree_toolbar import (
        populate_more_menu, populate_scope_menu, refresh_toolbar_texts,
        refresh_scope_chip,
    )
    from lightdb_studio.utils.i18n import i18n

    app = qapp()
    tree = _make_tree()
    try:
        chip = _chip(tree)
        populate_more_menu(tree, tree.more_btn.menu())
        populate_scope_menu(tree, chip.menu())
        tree._search_columns = True
        tree._search_current_connection = True

        i18n.set_lang('en_US')
        tree.refresh_toolbar_texts()
        app.processEvents()
        assert chip.text() == i18n.t('tree.scope_both')
        assert chip.text() == 'Scope: Columns·Conn'
        assert chip.toolTip() == (
            chip.text() + '\n' + i18n.t('tree.scope_tip'))
        assert chip.accessibleName() == chip.toolTip()
        assert [a.text() for a in chip.menu().actions()] == [
            i18n.t('tree.search_columns'),
            i18n.t('tree.search_current_conn')]
        assert [a.text() for a in getattr(tree, '_more_search_menu').actions()] == [
            i18n.t('tree.search_columns'),
            i18n.t('tree.search_current_conn')]
        assert tree.more_btn.toolTip().startswith(i18n.t('tree.more_tip'))
        assert all(not ('范围' in a.text())
                   for a in chip.menu().actions())

        i18n.set_lang('zh_CN')
        tree.refresh_scope_chip()
        app.processEvents()
        assert chip.text() == i18n.t('tree.scope_both')
        assert 'Scope:' not in chip.text()
        assert tree.more_btn.toolTip().startswith(i18n.t('tree.more_tip'))
    finally:
        tree.close()
        app.processEvents()

    # Helper functions are safe for a tree-like object without toolbar widgets.
    from lightdb_studio.ui.object_tree import ObjectTree
    bare = ObjectTree()
    try:
        bare.__dict__.pop('scope_chip', None)
        bare.__dict__.pop('more_btn', None)
        bare.refresh_toolbar_texts()
        bare.refresh_scope_chip()
        assert refresh_toolbar_texts(SimpleNamespace()) is None
        assert refresh_scope_chip(SimpleNamespace()) is None
    finally:
        bare.close()
        app.processEvents()


def test_chip_toggle_reapplies_filter_and_current_connection_scope():
    from lightdb_studio.ui.object_tree_search import set_search_option
    from lightdb_studio.utils.i18n import i18n

    app = qapp()
    from lightdb_studio.ui.object_tree import ObjectTree
    tree = ObjectTree()
    c1 = FakeConn(name='c1', table_count=6)
    c2 = FakeConn(name='c2', table_count=6)
    tree.add_connection(c1.config, c1)
    tree.add_connection(c2.config, c2)
    try:
        tree.tree.setCurrentItem(tree._find_connection_item('c2'))
        tree.filter_edit.setText('table_00')
        _wait_visible_tables(tree, 24)
        assert len(_visible_tables(tree)) == 24

        chip = _chip(tree)
        chip.menu().aboutToShow.emit()
        current_action = chip.menu().actions()[1]
        current_action.setChecked(True)
        _wait_visible_tables(tree, 12)
        visible = _visible_tables(tree)
        assert len(visible) == 12
        assert all((i.data(0, 257) or {}).get('conn') == 'c2'
                   for i in visible)
        assert chip.text() == i18n.t('tree.scope_current')

        # Direct service calls also refresh the chip label.
        set_search_option(tree, 'current_connection', False)
        _wait_visible_tables(tree, 24)
        assert len(_visible_tables(tree)) == 24
        assert chip.text() == i18n.t('tree.scope_tables')
    finally:
        tree.close()
        app.processEvents()


def test_chip_column_scope_still_searches_column_names():
    app = qapp()
    tree = _make_tree()
    try:
        tree.filter_edit.setText('id')
        _wait_table_nodes(tree, 12)
        assert len(_visible_tables(tree)) == 0

        chip = _chip(tree)
        chip.menu().aboutToShow.emit()
        chip.menu().actions()[0].setChecked(True)
        assert tree._search_columns is True
        deadline = time.monotonic() + 5
        while (tree._column_index is None
               or tree._column_search_state is not None) \
                and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        app.processEvents()
        assert tree._column_index
        assert len(_visible_tables(tree)) == 12

        chip.menu().aboutToShow.emit()
        chip.menu().actions()[0].setChecked(False)
        app.processEvents()
        assert tree._search_columns is False
        assert len(_visible_tables(tree)) == 0
    finally:
        tree.close()
        app.processEvents()
