"""统一的空态 / 加载态 / 错误态 / 禁用态小组件。

这些组件只负责显示语义和 objectName，不绑定业务。新增面板优先复用，
避免每个面板各写一套 QLabel + 颜色 + 对齐。
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget


class EmptyStateLabel(QLabel):
    """空态：居中、自动换行、可放纯文本或富文本。"""

    def __init__(self, text: str = '', parent: QWidget = None):
        super().__init__(text, parent)
        self.setObjectName('empty_state')
        self.setAlignment(Qt.AlignCenter)
        self.setWordWrap(True)
        self.setTextFormat(Qt.RichText)
        self.setAccessibleName(text or 'Empty state')


class LoadingStateLabel(QLabel):
    """加载态：统一 spinner 文案与 objectName（不内置定时器）。"""

    def __init__(self, text: str = 'Loading...', parent: QWidget = None):
        super().__init__(text, parent)
        self.setObjectName('loading_state')
        self.setAlignment(Qt.AlignCenter)
        self.setAccessibleName(text or 'Loading')


class ErrorStateLabel(QLabel):
    """错误态：红色文本、自动换行；调用方可把原始错误完整放入。"""

    def __init__(self, text: str = '', parent: QWidget = None):
        super().__init__(text, parent)
        self.setObjectName('error_state')
        self.setWordWrap(True)
        self.setStyleSheet('color: #f48771;')
        self.setAccessibleName(text or 'Error')


def set_controls_enabled(controls, enabled: bool) -> None:
    """批量设置控件 enabled，忽略 None/异常对象。"""
    for widget in controls or ():
        if widget is None:
            continue
        try:
            widget.setEnabled(bool(enabled))
        except Exception:
            continue
