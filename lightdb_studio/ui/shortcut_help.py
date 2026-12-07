"""快捷键速查对话框。"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QPushButton, QHBoxLayout,
)

from .shortcuts import DEFAULT_SHORTCUTS
from ..utils.i18n import i18n


class ShortcutHelpDialog(QDialog):
    def __init__(self, overrides=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(i18n.t('shortcut.title'))
        self.resize(560, 620)
        layout = QVBoxLayout(self)
        hint = QLabel(i18n.t('shortcut.hint'))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        table = QTableWidget(0, 2)
        table.setAccessibleName(i18n.t('shortcut.a11y'))
        table.setAccessibleDescription(
            'Function and default/custom shortcut comparison')
        table.setHorizontalHeaderLabels([
            i18n.t('shortcut.feature'), i18n.t('shortcut.key')])
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.Stretch)
        table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeToContents)
        overrides = overrides or {}
        table.setRowCount(len(DEFAULT_SHORTCUTS))
        for row, (key, spec) in enumerate(sorted(
                DEFAULT_SHORTCUTS.items(),
                key=lambda item: item[1]['label'])):
            label = str(spec.get('label') or key)
            value = str(overrides.get(key) or spec.get('key') or '')
            table.setItem(row, 0, QTableWidgetItem(label))
            table.setItem(row, 1, QTableWidgetItem(value))
        layout.addWidget(table, 1)
        row = QHBoxLayout()
        row.addStretch()
        close = QPushButton(i18n.t('shortcut.close'))
        close.clicked.connect(self.accept)
        row.addWidget(close)
        layout.addLayout(row)
