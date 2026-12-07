"""分类内容页：用户/报表/备份/计划/模型 的主区域列表。

点击顶部分类不再直接弹模态对话框；主区域显示真实数据列表，双击行才进入
原有管理对话框。数据源不可用时显式提示，不造假数据。
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView, QPushButton,
)
from ..utils.i18n import i18n

_CATEGORY_KEYS = {
    '连接': 'ribbon.cat.connect',
    '用户': 'ribbon.cat.user',
    '表': 'ribbon.cat.table',
    '视图': 'ribbon.cat.view',
    '查询': 'ribbon.cat.query',
    '报表': 'ribbon.cat.report',
    '备份': 'ribbon.cat.backup',
    '计划': 'ribbon.cat.plan',
    '模型': 'ribbon.cat.model',
    '工具': 'ribbon.cat.tools',
}


def category_display(category):
    key = _CATEGORY_KEYS.get(str(category))
    return i18n.t(key) if key else str(category)


class CategoryListPage(QWidget):
    activated = Signal(str)
    manage_requested = Signal()

    def __init__(self, category, parent=None):
        super().__init__(parent)
        self.category = category
        self.loaded_at = 0.0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        self.title_label = QLabel(category_display(category))
        self.title_label.setStyleSheet('font-size: 16px; font-weight: 600;')
        self.header = QHBoxLayout()
        self.header.addWidget(self.title_label)
        self.header.addStretch()
        self.manage_btn = QPushButton(i18n.t('category.manage'))
        self.manage_btn.setToolTip(
            f'{i18n.t("category.manage")} {category_display(category)}')
        self.manage_btn.setAccessibleName(
            f'{i18n.t("category.manage")} {category_display(category)}')
        self.manage_btn.clicked.connect(self.manage_requested.emit)
        self.header.addWidget(self.manage_btn)
        layout.addLayout(self.header)
        self._action_buttons = {}
        self.hint_label = QLabel('')
        self.hint_label.setWordWrap(True)
        layout.addWidget(self.hint_label)
        self.table = QTableWidget(0, 4)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.cellDoubleClicked.connect(self._on_double_click)
        layout.addWidget(self.table, 1)

    def set_loading(self, message=None):
        self.table.setRowCount(0)
        self.hint_label.setText(message or i18n.t('common.loading'))

    def add_action_button(self, label, callback, tooltip=''):
        if label in self._action_buttons:
            return None
        button = QPushButton(label)
        if tooltip:
            button.setToolTip(tooltip)
        button.setAccessibleName(label)
        button.clicked.connect(callback)
        self.header.insertWidget(self.header.count() - 1, button)
        self._action_buttons[label] = button
        return button

    def set_content(self, title, headers, rows, hint=''):
        if str(title) == str(self.category):
            title = category_display(title)
        self.title_label.setText(title)
        self.hint_label.setText(hint)
        self.table.setSortingEnabled(False)
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        for column in range(len(headers)):
            self.table.horizontalHeader().setSectionResizeMode(
                column, QHeaderView.Stretch)
        self.table.setRowCount(len(rows))
        for row_index, (key, values) in enumerate(rows):
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(Qt.UserRole, str(key))
                self.table.setItem(row_index, column, item)
        self.table.setSortingEnabled(True)

    def _on_double_click(self, row, _column):
        item = self.table.item(row, 0)
        if item is None:
            return
        key = item.data(Qt.UserRole)
        if key:
            self.activated.emit(str(key))
