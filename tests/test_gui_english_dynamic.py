"""动态英文回归：右键菜单/表头菜单也必须在 en_US 下无中文。"""
import os
import re

import pytest
from PySide6.QtWidgets import QApplication

from lightdb_studio.utils.i18n import i18n

CJK = re.compile(r'[\u4e00-\u9fff]')


@pytest.fixture()
def app():
    widget_app = QApplication.instance() or QApplication([])
    old = i18n.lang
    i18n.set_lang('en_US')
    yield widget_app
    i18n.set_lang(old)


def _texts(menu):
    return [a.text() for a in menu.actions() if a.text()]


def _assert_english(menu, name):
    residual = [t for t in _texts(menu) if CJK.search(t)]
    assert not residual, f'{name}: {residual}'


def test_result_table_context_menus_are_english(app):
    from lightdb_studio.ui.result_table import ResultTable
    table = ResultTable()
    try:
        table.show_result(['id', 'name'], [[1, 'a']])
        _assert_english(table.build_copy_menu(), 'result.copy')
        _assert_english(table.build_context_menu(), 'result.context')
        _assert_english(table.build_header_menu(0), 'result.header')
    finally:
        table.close()


def test_object_tree_context_menus_are_english(app):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QTreeWidgetItem

    from lightdb_studio.ui.object_tree import (
        NODE_COLUMN, NODE_CONN, NODE_DB, NODE_TABLE, ObjectTree)

    tree = ObjectTree()
    try:
        checks = [
            (NODE_CONN, 'demo', {'conn': 'demo'}),
            (NODE_DB, 'default', {'conn': 'demo', 'db': 'default'}),
            (NODE_TABLE, 'orders', {'conn': 'demo', 'db': 'default'}),
            (NODE_COLUMN, 'id', {'conn': 'demo', 'db': 'default',
                                 'table': 'orders'}),
        ]
        for node_type, name, meta in checks:
            item = QTreeWidgetItem(tree.tree)
            item.setData(0, Qt.UserRole, (node_type, name))
            item.setData(0, Qt.UserRole + 1, meta)
            menu, _handlers = tree.build_context_menu(item)
            _assert_english(menu, f'object_tree.{node_type}')
    finally:
        tree.close()
