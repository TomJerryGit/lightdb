"""连接对话框布局回归（2026-12-03）。

缺陷：SSL/SSH 共约 20 行表单且没有滚动区，对话框高度（约 1223px）超过
1080p 屏幕可用高度；居中后标题栏与底部按钮都在屏幕外，表现为无法移动/
关闭/确认/缩放。修复：表单放滚动区 + 按屏幕可用区域限制并居中。
"""
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

pytest.importorskip('PySide6')

from PySide6.QtCore import Qt                       # noqa: E402
from PySide6.QtGui import QGuiApplication           # noqa: E402
from PySide6.QtWidgets import (                     # noqa: E402
    QApplication, QDialogButtonBox, QScrollArea)

from lightdb_studio.ui.connection_dialog import ConnectionDialog  # noqa: E402


_QT_APP = None


def _app():
    global _QT_APP
    _QT_APP = QApplication.instance() or _QT_APP or QApplication([])
    return _QT_APP


def test_dialog_fits_screen_and_footer_visible():
    _app()
    dialog = ConnectionDialog()
    try:
        # 不 show()：offscreen + pytest-qt 下 show/close 会在退出阶段触发原生
        # 崩溃（Qt teardown，与本功能无关）；isVisibleTo 足以验证按钮会显示。
        screen = dialog.screen() or QGuiApplication.primaryScreen()
        assert screen is not None
        available = screen.availableGeometry()
        assert dialog.height() <= available.height(), (
            dialog.height(), available.height())
        assert dialog.width() <= available.width()
        assert dialog.ok_btn.isVisibleTo(dialog)
        assert dialog.buttons.button(QDialogButtonBox.Cancel).isVisibleTo(dialog)
        assert isinstance(dialog.scroll, QScrollArea)
    finally:
        dialog.close()


def test_dialog_keeps_standard_window_controls():
    _app()
    dialog = ConnectionDialog()
    try:
        flags = dialog.windowFlags()
        assert flags & Qt.WindowCloseButtonHint
        # 标题栏/移动由原生窗口提供；不再是无边框全屏面板
        assert not flags & Qt.FramelessWindowHint
    finally:
        dialog.close()
