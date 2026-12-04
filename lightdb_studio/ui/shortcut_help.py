"""快捷键速查对话框。"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QPushButton, QHBoxLayout,
)

from .shortcuts import DEFAULT_SHORTCUTS


class ShortcutHelpDialog(QDialog):
    def __init__(self, overrides=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle('快捷键速查')
        self.resize(560, 620)
        layout = QVBoxLayout(self)
        hint = QLabel('可在 设置 → 快捷键 中修改；编辑器内快捷键以焦点控件为准。')
        hint.setWordWrap(True)
        layout.addWidget(hint)
        table = QTableWidget(0, 2)
        table.setAccessibleName('快捷键表')
        table.setAccessibleDescription('功能与默认/自定义快捷键对照')
        table.setHorizontalHeaderLabels(['功能', '快捷键'])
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
        close = QPushButton('关闭')
        close.clicked.connect(self.accept)
        row.addWidget(close)
        layout.addLayout(row)
