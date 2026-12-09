"""对话框焦点/Tab 链专项：可达、无重复、有初始焦点。"""
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from lightdb_studio.config import Settings  # noqa: E402


def _app():
    return QApplication.instance() or QApplication([])


def _dialog_factories():
    from lightdb_studio.ui.connection_dialog import ConnectionDialog
    from lightdb_studio.ui.query_builder import QueryBuilderDialog
    from lightdb_studio.ui.settings_dialog import SettingsDialog
    from lightdb_studio.ui.snapshot_dialog import SnapshotDialog
    from lightdb_studio.ui.toolbox import ToolboxDialog

    cols = [{'name': 'id', 'type': 'INT', 'key': 'PRI', 'null': 'NO'}]
    return [
        ('connection', lambda: ConnectionDialog()),
        ('settings', lambda: SettingsDialog(Settings())),
        ('snapshot', lambda: SnapshotDialog(None)),
        ('toolbox', lambda: ToolboxDialog()),
        ('query_builder', lambda: QueryBuilderDialog(None, 'users', cols)),
    ]


def _focus_chain(dialog):
    seen = set()
    order = []
    widget = dialog
    for _ in range(4000):
        widget = widget.nextInFocusChain()
        if id(widget) in seen:
            break
        seen.add(id(widget))
        order.append(widget)
    return order


@pytest.mark.parametrize('name,factory', _dialog_factories())
def test_dialog_focus_chain_has_no_duplicates(name, factory):
    app = _app()
    dialog = factory()
    try:
        dialog.show()
        app.processEvents()
        order = _focus_chain(dialog)
        assert len(order) > 3, f'{name}: focus chain too short'
        ids = [id(w) for w in order]
        assert len(ids) == len(set(ids)), f'{name}: duplicate focus widgets'
        assert dialog.focusWidget() is not None, f'{name}: no initial focus'
    finally:
        dialog.close()
        app.processEvents()


@pytest.mark.parametrize('name,factory', _dialog_factories())
def test_dialog_has_focusable_controls(name, factory):
    from PySide6.QtCore import Qt

    app = _app()
    dialog = factory()
    try:
        dialog.show()
        app.processEvents()
        focusable = [w for w in dialog.findChildren(object)
                     if hasattr(w, 'focusPolicy')
                     and w.focusPolicy() != Qt.NoFocus
                     and getattr(w, 'isVisible', lambda: False)()]
        assert len(focusable) >= 3, f'{name}: too few focusable controls'
    finally:
        dialog.close()
        app.processEvents()
