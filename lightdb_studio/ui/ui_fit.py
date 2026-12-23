"""对话框尺寸适配（2026-12-03）。

背景：长表单对话框的高度可能超过屏幕可用区域；Qt 把它居中后，原生标题栏
与底部按钮会落到屏幕外，表现为"无法移动 / 关闭 / 确认 / 缩放"。

提供三件小工具：

* :func:`fit_dialog_to_screen`：按 ``availableGeometry()`` 限制尺寸并居中，
  不把窗口放大到超过自身的 ``sizeHint``；
* :func:`make_scrollable`：把内容 widget 包进无边框滚动区，按钮留在外面；
* :class:`FitToScreenMixin`：在 ``showEvent`` 里自动做一次适配，接入成本是
  把对话框基类改成 ``(FitToScreenMixin, QDialog)``。
"""
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFrame, QScrollArea


def available_geometry(widget=None):
    screen = widget.screen() if widget is not None else None
    screen = screen or QGuiApplication.primaryScreen()
    return screen.availableGeometry() if screen is not None else None


def fit_dialog_to_screen(dialog, min_width=420, min_height=320,
                         max_width=None, max_height=None, margin=80):
    """把对话框限制在屏幕可用区域内并居中，保证标题栏/按钮可达。

    小对话框保持 ``sizeHint`` 尺寸；大对话框被压到可用区域（若内容本身没有
    滚动区，布局的最小高度仍可能撑开窗口，这种对话框应配合 ``make_scrollable``）。
    """
    avail = available_geometry(dialog)
    if avail is None:                             # pragma: no cover - 无屏
        return dialog
    max_w = max_width or max(min_width, avail.width() - margin)
    max_h = max_height or max(min_height, avail.height() - margin)
    hint = dialog.sizeHint()
    width = max(min_width, min(max_w, hint.width()))
    height = max(min_height, min(max_h, hint.height()))
    dialog.setMinimumSize(min(min_width, width), min(min_height, height))
    dialog.resize(width, height)
    geo = dialog.frameGeometry()
    geo.moveCenter(avail.center())
    dialog.move(geo.topLeft())
    return dialog


def make_scrollable(body):
    """把内容 widget 包进滚动区（无边框、宽度自适应）。"""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    # 滚动区内容与 viewport 默认 autoFillBackground=True，会使用系统浅色
    # Window 角色，在暗色主题里露出白色条带（连接对话框左边标签列）。
    # 让背景透出 QDialog 的主题底色。
    scroll.setWidget(body)
    scroll.setAutoFillBackground(False)
    scroll.viewport().setAutoFillBackground(False)
    scroll.widget().setAutoFillBackground(False)
    return scroll


class FitToScreenMixin:
    """在首次 show 时自动适配屏幕的对话框 mixin。

    用法：``class XDialog(FitToScreenMixin, QDialog): ...``；只在第一次显示时
    适配，之后用户手动缩放不会被覆盖。
    """

    def showEvent(self, event):
        super().showEvent(event)
        if not getattr(self, '_fit_to_screen_done', False):
            self._fit_to_screen_done = True
            fit_dialog_to_screen(self)
