"""参数化查询对话框：`?` 占位 + 参数绑定执行。"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPlainTextEdit,
    QPushButton, QMessageBox,
)

from .ui_fit import FitToScreenMixin
from ..utils.sql_params import (
    parse_params, placeholder_count, to_pymysql_sql, validate_params,
)


class ParameterizedQueryDialog(FitToScreenMixin, QDialog):
    def __init__(self, sql='', parent=None):
        super().__init__(parent)
        self.setWindowTitle('参数化执行')
        self.resize(680, 560)
        self.final_sql = ''
        self.params = []
        self.original_sql = str(sql or '')
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(
            'SQL 使用 ? 占位（字符串/注释里的 ? 不替换）。'
            '参数每行一个，NULL/数字/TRUE/FALSE 自动识别。'))
        self.sql_edit = QPlainTextEdit()
        self.sql_edit.setPlainText(self.original_sql)
        self.sql_edit.setPlaceholderText(
            'SELECT * FROM users WHERE name = ? AND age > ?')
        layout.addWidget(self.sql_edit, 3)
        layout.addWidget(QLabel('参数（每行一个）:'))
        self.params_edit = QPlainTextEdit()
        self.params_edit.setPlaceholderText('Alice\n18')
        layout.addWidget(self.params_edit, 2)
        self.count_label = QLabel('占位符: 0，参数: 0')
        layout.addWidget(self.count_label)
        row = QHBoxLayout()
        row.addStretch()
        cancel = QPushButton('取消')
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        execute = QPushButton('执行')
        execute.setDefault(True)
        execute.clicked.connect(self._validate_and_accept)
        row.addWidget(execute)
        layout.addLayout(row)
        self.sql_edit.textChanged.connect(self._update_count)
        self.params_edit.textChanged.connect(self._update_count)
        self._update_count()

    def _update_count(self):
        count = placeholder_count(self.sql_edit.toPlainText())
        params = parse_params(self.params_edit.toPlainText())
        self.count_label.setText(f'占位符: {count}，参数: {len(params)}')

    def _validate_and_accept(self):
        template = self.sql_edit.toPlainText()
        params = parse_params(self.params_edit.toPlainText())
        try:
            validate_params(template, params)
        except ValueError as exc:
            QMessageBox.warning(self, '参数不匹配', str(exc))
            return
        self.original_sql = template
        self.final_sql = to_pymysql_sql(template)
        self.params = params
        self.accept()

    def result_query(self):
        return self.final_sql, self.params
