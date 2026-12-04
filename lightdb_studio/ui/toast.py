"""非模态 Toast 提示（2026-12-03）。

用于复制、刷新、导出成功等**不需要用户确认**的反馈，避免每件小事都弹
QMessageBox 打断操作。危险/需要确认的操作仍保留模态对话框。
"""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel

from .theme import theme_color


def show_toast(parent, message, timeout=2500):
    if parent is None:
        return None
    try:
        window = parent.window()
    except Exception:
        window = parent
    if window is None:
        return None
    toast = getattr(window, '_lightdb_toast', None)
    if toast is None:
        toast = QLabel(window)
        toast.setObjectName('lightdbToast')
        toast.setTextFormat(Qt.PlainText)
        toast.setAlignment(Qt.AlignCenter)
        toast.setWordWrap(True)
        toast.setMaximumWidth(460)
        toast.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        window._lightdb_toast = toast
    toast.setStyleSheet(
        "QLabel#lightdbToast { background: %s; color: %s; "
        "border: 1px solid %s; border-left: 3px solid %s; "
        "border-radius: 4px; padding: 8px 14px; font-size: 12px; }"
        % (theme_color('panel'), theme_color('fg'),
           theme_color('border'), theme_color('accent')))
    toast.setText(str(message))
    toast.adjustSize()
    margin = 24
    x = max(8, window.width() - toast.width() - margin)
    y = max(8, window.height() - toast.height() - margin)
    toast.move(x, y)
    toast.raise_()
    toast.show()
    QTimer.singleShot(int(timeout), toast.hide)
    return toast
