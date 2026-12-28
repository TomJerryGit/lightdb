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
    from lightdb_studio.ui.object_tree_model import ObjectTreeItem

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
            item = ObjectTreeItem(tree.tree)
            item.setData(0, Qt.UserRole, (node_type, name))
            item.setData(0, Qt.UserRole + 1, meta)
            menu, _handlers = tree.build_context_menu(item)
            _assert_english(menu, f'object_tree.{node_type}')
    finally:
        tree.close()


def test_object_tree_delete_messages_are_english(app, monkeypatch):
    """真实调用删除/清空/删存储过程，捕获 QMessageBox 标题与正文。"""
    from PySide6.QtWidgets import QMessageBox

    from lightdb_studio.ui.object_tree import ObjectTree

    class _Conn:
        def execute(self, _sql):
            return 0, None

    captured = []

    def _question(parent, title, text, *args, **kwargs):
        captured.append((str(title), str(text)))
        return QMessageBox.Yes

    def _critical(parent, title, text, *args, **kwargs):
        captured.append((str(title), str(text)))

    monkeypatch.setattr(QMessageBox, 'question', _question)
    monkeypatch.setattr(QMessageBox, 'critical', _critical)
    class _Item:
        def parent(self):
            return None

    tree = ObjectTree()
    try:
        monkeypatch.setattr(tree, 'get_current_connection', lambda: _Conn())
        monkeypatch.setattr(tree, '_table_key', lambda _item: '')
        tree._drop_table(_Item(), 'orders')
        tree._truncate_table('orders')
        tree._drop_procedure('proc')
    finally:
        tree.close()
    assert captured, 'no QMessageBox captured'
    residual = [f'{t}: {b}' for t, b in captured if CJK.search(t + b)]
    assert not residual, residual


def test_snapshot_prune_messages_are_english(app, monkeypatch):
    """真实点击“执行清理”路径：确认框与完成提示均不得含中文。"""
    from PySide6.QtWidgets import QMessageBox

    from lightdb_studio.ui.snapshot_dialog import SnapshotDialog

    captured = []

    def _question(parent, title, text, *args, **kwargs):
        captured.append((str(title), str(text)))
        return QMessageBox.Yes

    def _information(parent, title, text, *args, **kwargs):
        captured.append((str(title), str(text)))

    monkeypatch.setattr(QMessageBox, 'question', _question)
    monkeypatch.setattr(QMessageBox, 'information', _information)
    dialog = SnapshotDialog(None)
    try:
        monkeypatch.setattr(dialog, 'prune_apply', lambda: {
            'ok': True, 'message': 'cleaned 1 snapshot'})
        dialog._on_prune_apply()
    finally:
        dialog.close()
        app.processEvents()
    assert captured, 'no QMessageBox captured'
    residual = [f'{t}: {b}' for t, b in captured if CJK.search(t + b)]
    assert not residual, residual


def test_table_designer_validation_message_is_english(app, monkeypatch):
    """真实点击“创建表”（空表单）路径：校验提示不得含中文。"""
    from PySide6.QtWidgets import QMessageBox

    from lightdb_studio.ui.table_designer import TableDesigner

    captured = []

    def _warning(parent, title, text, *args, **kwargs):
        captured.append((str(title), str(text)))

    monkeypatch.setattr(QMessageBox, 'warning', _warning)
    dialog = TableDesigner(None)
    try:
        dialog._on_accept()
    finally:
        dialog.close()
        app.processEvents()
    assert captured, 'no QMessageBox captured'
    residual = [f'{t}: {b}' for t, b in captured if CJK.search(t + b)]
    assert not residual, residual
