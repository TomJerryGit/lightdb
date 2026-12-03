"""对话框尺寸适配工具与长表单对话框接入回归（2026-12-03）。"""
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

pytest.importorskip('PySide6')

from PySide6.QtGui import QGuiApplication                    # noqa: E402
from PySide6.QtWidgets import (                              # noqa: E402
    QApplication, QDialog, QFormLayout, QLineEdit, QVBoxLayout,
    QWidget, QScrollArea)

from lightdb_studio.ui.ui_fit import (                       # noqa: E402
    FitToScreenMixin, fit_dialog_to_screen, make_scrollable)


_QT_APP = None


def _app():
    global _QT_APP
    _QT_APP = QApplication.instance() or _QT_APP or QApplication([])
    return _QT_APP


def _screen_height(dialog):
    screen = dialog.screen() or QGuiApplication.primaryScreen()
    assert screen is not None
    return screen.availableGeometry().height()


def _tall_form(rows=60):
    body = QWidget()
    layout = QVBoxLayout(body)
    form = QFormLayout()
    for i in range(rows):
        form.addRow(f'row {i}', QLineEdit())
    layout.addLayout(form)
    return body


def test_scroll_area_allows_dialog_to_fit_screen():
    _app()
    dialog = QDialog()
    outer = QVBoxLayout(dialog)
    outer.addWidget(make_scrollable(_tall_form()), 1)
    fit_dialog_to_screen(dialog)
    try:
        assert isinstance(dialog.findChild(QScrollArea), QScrollArea)
        assert dialog.height() <= _screen_height(dialog)
    finally:
        dialog.close()


def test_fit_centers_dialog_in_available_geometry():
    _app()
    dialog = QDialog()
    dialog.resize(400, 300)
    fit_dialog_to_screen(dialog)
    try:
        screen = dialog.screen() or QGuiApplication.primaryScreen()
        available = screen.availableGeometry()
        center = dialog.frameGeometry().center()
        assert abs(center.x() - available.center().x()) <= 2
        assert abs(center.y() - available.center().y()) <= 2
    finally:
        dialog.close()


@pytest.mark.parametrize('module,names', [
    ('lightdb_studio.ui.settings_dialog', ['SettingsDialog']),
    ('lightdb_studio.ui.scheduler_panel',
     ['JobEditorDialog', 'SchedulerPanel']),
    ('lightdb_studio.ui.alerts_panel',
     ['AlertRuleEditorDialog', 'AlertsPanel']),
    ('lightdb_studio.ui.backup_center', ['BackupCenterDialog']),
    ('lightdb_studio.ui.snapshot_dialog', ['SnapshotDialog']),
    ('lightdb_studio.ui.cloud_sync_dialog', ['CloudSyncDialog']),
    ('lightdb_studio.ui.environment_bar', ['EnvironmentManageDialog']),
])
def test_long_dialogs_use_fit_mixin(module, names):
    import importlib
    mod = importlib.import_module(module)
    for name in names:
        cls = getattr(mod, name)
        assert issubclass(cls, FitToScreenMixin), (module, name)
