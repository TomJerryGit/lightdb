"""英文界面回归：关键对话框中不得残留静态中文。

不是像素截图回归，而是 offscreen 文本断言；比截图稳定，适合 CI。
用户数据、SQL、错误原文不在此测试范围内。
"""
import re

import pytest
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QGroupBox, QLabel, QPushButton, QRadioButton,
    QTabWidget,
)

from lightdb_studio.config import Settings
from lightdb_studio.utils.i18n import i18n
from lightdb_studio.utils.ui_i18n import (
    install_ui_translator, translate_widget_tree)

CJK = re.compile(r'[\u4e00-\u9fff]')


def _app():
    app = QApplication.instance() or QApplication([])
    install_ui_translator(app)
    i18n.set_lang('en_US')
    return app


def _visible_texts(widget):
    texts = []
    for cls in (QLabel, QPushButton, QCheckBox, QRadioButton):
        for child in widget.findChildren(cls):
            texts.append(child.text())
    for group in widget.findChildren(QGroupBox):
        texts.append(group.title())
    for tabs in widget.findChildren(QTabWidget):
        texts.extend(tabs.tabText(i) for i in range(tabs.count()))
    return [t for t in texts if t and CJK.search(t)]


def _make_dialogs():
    from lightdb_studio.ui.ai_sql_dialog import AISQLDialog
    from lightdb_studio.ui.audit_viewer import AuditViewer
    from lightdb_studio.ui.chart_view import ChartDialog
    from lightdb_studio.ui.connection_dialog import ConnectionDialog
    from lightdb_studio.ui.query_builder import QueryBuilderDialog
    from lightdb_studio.ui.settings_dialog import SettingsDialog
    from lightdb_studio.ui.snapshot_dialog import SnapshotDialog
    from lightdb_studio.ui.table_designer import TableDesigner
    from lightdb_studio.ui.toolbox import ToolboxDialog

    columns = [
        {'name': 'id', 'type': 'INT', 'key': 'PRI', 'null': 'NO'},
        {'name': 'name', 'type': 'VARCHAR', 'key': '', 'null': 'YES'},
    ]
    return [
        ('connection', ConnectionDialog()),
        ('table_designer', TableDesigner(None)),
        ('settings', SettingsDialog(Settings())),
        ('snapshot', SnapshotDialog(None)),
        ('ai_sql', AISQLDialog()),
        ('toolbox', ToolboxDialog()),
        ('query_builder', QueryBuilderDialog(None, 'users', columns)),
        ('chart', ChartDialog(['id', 'name'], [[1, 'a']])),
        ('audit', AuditViewer(lambda: None)),
    ]


def test_connection_type_combo_shows_type_not_hint(qapp):
    app = _app()
    from lightdb_studio.ui.connection_dialog import ConnectionDialog
    dialog = ConnectionDialog()
    try:
        dialog.show()
        app.processEvents()
        translate_widget_tree(dialog)
        assert dialog.type_combo.currentText() == 'LightDB (local)'
    finally:
        dialog.close()
        i18n.set_lang('zh_CN')


@pytest.mark.parametrize(
    'name,dialog_factory', [
        ('connection', 'ConnectionDialog'),
        ('table_designer', 'TableDesigner'),
        ('settings', 'SettingsDialog'),
        ('snapshot', 'SnapshotDialog'),
        ('ai_sql', 'AISQLDialog'),
        ('toolbox', 'ToolboxDialog'),
        ('query_builder', 'QueryBuilderDialog'),
        ('chart', 'ChartDialog'),
        ('audit', 'AuditViewer'),
    ])
def test_english_dialog_has_no_static_chinese(qapp, name, dialog_factory):
    app = _app()
    dialogs = {n: d for n, d in _make_dialogs()}
    dialog = dialogs[name]
    try:
        dialog.show()
        app.processEvents()
        app.processEvents()
        translate_widget_tree(dialog)
        residual = _visible_texts(dialog)
        assert not residual, f'{name}: {residual[:20]}'
    finally:
        dialog.close()
        dialog.deleteLater()
        app.processEvents()
        i18n.set_lang('zh_CN')
