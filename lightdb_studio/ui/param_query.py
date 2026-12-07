"""参数化查询对话框：`?` 占位 + 参数绑定执行。"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPlainTextEdit,
    QPushButton, QMessageBox,
)

from .ui_fit import FitToScreenMixin
from ..utils.i18n import i18n
from ..utils.sql_params import (
    parse_params, placeholder_count, to_pymysql_sql, validate_params,
)


class ParameterizedQueryDialog(FitToScreenMixin, QDialog):
    def __init__(self, sql='', parent=None):
        super().__init__(parent)
        self.setWindowTitle(i18n.t('param.title'))
        self.resize(680, 560)
        self.final_sql = ''
        self.params = []
        self.original_sql = str(sql or '')
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(i18n.t('param.hint')))
        self.sql_edit = QPlainTextEdit()
        self.sql_edit.setPlainText(self.original_sql)
        self.sql_edit.setPlaceholderText(i18n.t('param.sql_placeholder'))
        layout.addWidget(self.sql_edit, 3)
        layout.addWidget(QLabel(i18n.t('param.params_label')))
        self.params_edit = QPlainTextEdit()
        self.params_edit.setPlaceholderText(
            i18n.t('param.params_placeholder'))
        layout.addWidget(self.params_edit, 2)
        self.count_label = QLabel(i18n.t('param.count').format(p=0, n=0))
        layout.addWidget(self.count_label)
        row = QHBoxLayout()
        row.addStretch()
        cancel = QPushButton(i18n.t('param.cancel'))
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        execute = QPushButton(i18n.t('param.execute'))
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
        self.count_label.setText(
            i18n.t('param.count').format(p=count, n=len(params)))

    def _validate_and_accept(self):
        template = self.sql_edit.toPlainText()
        params = parse_params(self.params_edit.toPlainText())
        try:
            validate_params(template, params)
        except ValueError as exc:
            QMessageBox.warning(
                self, i18n.t('param.mismatch_title'), str(exc))
            return
        self.original_sql = template
        self.final_sql = to_pymysql_sql(template)
        self.params = params
        self.accept()

    def result_query(self):
        return self.final_sql, self.params
