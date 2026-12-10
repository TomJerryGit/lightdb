"""轻量可访问性辅助：表单标签 → 控件 accessibleName；首焦点。"""
from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QLabel, QLineEdit, QListWidget, QSpinBox,
    QTableWidget, QTextEdit, QWidget,
)


def _clean_label(text: str) -> str:
    return str(text or '').replace('&', '').strip().rstrip(':：')


def _first_input(container: QWidget):
    for cls in (QLineEdit, QComboBox, QSpinBox, QTextEdit,
                QListWidget, QTableWidget):
        for widget in container.findChildren(cls):
            try:
                if widget.isVisible() and widget.isEnabled() \
                        and widget.focusPolicy().value != 0:
                    return widget
            except Exception:
                continue
    return None


def apply_form_accessible_names(root: QWidget) -> None:
    """为 QFormLayout 的字段控件补 accessibleName（不覆盖已有值）。"""
    for form in root.findChildren(QFormLayout):
        for row in range(form.rowCount()):
            label_item = form.itemAt(row, QFormLayout.LabelRole)
            field_item = form.itemAt(row, QFormLayout.FieldRole)
            if label_item is None or field_item is None:
                continue
            label_widget = label_item.widget()
            label = _clean_label(
                label_widget.text() if isinstance(label_widget, QLabel) else '')
            if not label:
                continue
            field = field_item.widget()
            if field is None:
                continue
            if not field.accessibleName():
                target = field if field.focusPolicy().value != 0 else None
                if target is None:
                    target = _first_input(field)
                if target is not None and not target.accessibleName():
                    target.setAccessibleName(label)


def focus_first_input(root: QWidget) -> QWidget:
    """把焦点放到首个可见输入控件；找不到时保持现状。"""
    target = _first_input(root)
    if target is not None:
        target.setFocus()
    return target


def _single_shot(parent: QWidget, callback) -> None:
    """父对象销毁时定时器一并销毁，避免关闭对话框后回调悬空。"""
    timer = QTimer(parent)
    timer.setSingleShot(True)
    timer.timeout.connect(callback)
    parent._a11y_focus_timer = timer
    timer.start(0)


def schedule_first_focus(root: QWidget) -> None:
    """show() 之后再聚焦；定时器挂在 root 上，销毁即取消。"""
    if root is not None:
        _single_shot(root, lambda: focus_first_input(root))


def schedule_focus(widget: QWidget) -> None:
    """显式指定首焦点（例如 QTabWidget 抢焦点时）。"""
    if widget is not None:
        _single_shot(widget, widget.setFocus)
