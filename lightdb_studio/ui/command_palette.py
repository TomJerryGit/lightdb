"""Ctrl+K 命令面板：模糊搜索动作/表/分类，回车执行。"""
from dataclasses import dataclass
from typing import Callable, List, Optional

from PySide6.QtCore import Qt, QEvent, QTimer
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QLabel,
)

from .theme import theme_color
from ..utils.i18n import i18n


@dataclass
class Command:
    title: str
    subtitle: str = ''
    shortcut: str = ''
    callback: Optional[Callable] = None


def _score(query, text):
    """轻量模糊匹配：子序列 + 连续/前缀加分；不匹配返回 -1。"""
    query = (query or '').strip().lower()
    text = (text or '').lower()
    if not query:
        return 0
    if query in text:
        return 100 - text.index(query)
    position = -1
    score = 0
    for char in query:
        found = text.find(char, position + 1)
        if found < 0:
            return -1
        score += 1 if found == position + 1 else 0
        position = found
    return score


class CommandPalette(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(i18n.t('palette.title'))
        self.setModal(True)
        self.resize(660, 460)
        self._commands = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)
        self.search = QLineEdit()
        self.search.setPlaceholderText(i18n.t('palette.placeholder'))
        self.search.textChanged.connect(self._refresh)
        self.search.installEventFilter(self)
        layout.addWidget(self.search)
        self.list = QListWidget()
        self.list.setAlternatingRowColors(True)
        self.list.itemDoubleClicked.connect(
            lambda _item: self._execute_current())
        layout.addWidget(self.list, 1)
        self.hint = QLabel(i18n.t('palette.hint'))
        self.hint.setStyleSheet(
            'color: %s; font-size: 11px;' % theme_color('fg_dim'))
        layout.addWidget(self.hint)
        self.setStyleSheet(
            "QDialog { background: %s; }"
            "QLineEdit { background: %s; color: %s; border: 1px solid %s;"
            " padding: 7px 9px; border-radius: 4px; }"
            "QListWidget { background: %s; color: %s; border: 1px solid %s; }"
            "QListWidget::item { padding: 6px 8px; }"
            "QListWidget::item:selected { background: %s; color: %s; }"
            % (theme_color('bg'), theme_color('bg'), theme_color('fg'),
               theme_color('border'), theme_color('bg'), theme_color('fg'),
               theme_color('border'), theme_color('accent'),
               theme_color('bg')))

    def set_commands(self, commands):
        self._commands = list(commands or [])
        self._refresh(self.search.text())
        self.search.setFocus()

    def _filtered(self):
        query = self.search.text()
        scored = []
        for index, command in enumerate(self._commands):
            score = _score(query, command.title + ' ' + command.subtitle)
            if score >= 0:
                scored.append((score, index, command))
        scored.sort(key=lambda row: (-row[0], row[1]))
        return [row[2] for row in scored]

    def _refresh(self, _text=''):
        self.list.clear()
        for command in self._filtered()[:200]:
            label = command.title
            if command.shortcut:
                label += '    ' + command.shortcut
            item = QListWidgetItem(label)
            item.setToolTip(command.subtitle or command.title)
            item.setData(Qt.UserRole, command)
            self.list.addItem(item)
        if self.list.count():
            self.list.setCurrentRow(0)

    def visible_titles(self):
        return [command.title for command in self._filtered()]

    def _execute_current(self):
        item = self.list.currentItem()
        if item is None:
            if self.list.count():
                item = self.list.item(0)
            else:
                return
        command = item.data(Qt.UserRole)
        callback = getattr(command, 'callback', None)
        self.accept()
        if callable(callback):
            QTimer.singleShot(0, callback)

    def eventFilter(self, obj, event):
        if obj is self.search and event.type() == QEvent.KeyPress:
            key = event.key()
            if key in (Qt.Key_Down, Qt.Key_Up):
                row = self.list.currentRow()
                count = self.list.count()
                if count:
                    row = 0 if key == Qt.Key_Down and row < 0 else row
                    step = 1 if key == Qt.Key_Down else -1
                    self.list.setCurrentRow((row + step) % count)
                return True
            if key in (Qt.Key_Return, Qt.Key_Enter):
                self._execute_current()
                return True
            if key == Qt.Key_Escape:
                self.reject()
                return True
        return super().eventFilter(obj, event)
