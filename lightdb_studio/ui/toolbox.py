"""开发者实用工具箱：JSON/Base64/URL/哈希/时间戳/SQL 转义。

纯函数便于单测；对话框只做输入输出与复制，不访问数据库。
"""
import base64
import hashlib
import json
import time
import urllib.parse
import uuid
from datetime import datetime

from PySide6.QtWidgets import (
    QApplication, QDialog, QVBoxLayout, QHBoxLayout, QLineEdit,
    QPlainTextEdit, QPushButton, QTabWidget, QWidget, QComboBox,
    QFormLayout,
)

from .toast import show_toast
from ..utils.i18n import i18n


def format_json(text, indent=2):
    data = json.loads(text)
    return json.dumps(data, ensure_ascii=False, indent=int(indent))


def minify_json(text):
    data = json.loads(text)
    return json.dumps(data, ensure_ascii=False, separators=(',', ':'))


def base64_encode(text):
    return base64.b64encode(str(text).encode('utf-8')).decode('ascii')


def base64_decode(text):
    return base64.b64decode(str(text).strip(), validate=True).decode('utf-8')


def url_encode(text):
    return urllib.parse.quote(str(text), safe='')


def url_decode(text):
    return urllib.parse.unquote(str(text))


def hash_text(text, algorithm='sha256'):
    return hashlib.new(str(algorithm),
                       str(text).encode('utf-8')).hexdigest()


def timestamp_to_datetime(value, fmt='%Y-%m-%d %H:%M:%S'):
    return datetime.fromtimestamp(float(value)).strftime(fmt)


def datetime_to_timestamp(text, fmt='%Y-%m-%d %H:%M:%S'):
    return int(datetime.strptime(str(text).strip(), fmt).timestamp())


def escape_sql_string(text):
    return str(text).replace('\\', '\\\\').replace("'", "\\'")


def unescape_sql_string(text):
    return str(text).replace("\\'", "'").replace('\\\\', '\\')


class ToolboxDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(i18n.t('toolbox.title'))
        self.resize(760, 560)
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._json_tab(), 'JSON')
        self.tabs.addTab(self._base64_tab(), 'Base64')
        self.tabs.addTab(self._url_tab(), 'URL')
        self.tabs.addTab(self._hash_tab(), '哈希')
        self.tabs.addTab(self._time_tab(), '时间戳')
        self.tabs.addTab(self._sql_tab(), 'SQL 转义')
        layout.addWidget(self.tabs, 1)
        close = QPushButton('关闭')
        close.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(close)
        layout.addLayout(row)

    @staticmethod
    def _text_pair():
        source = QPlainTextEdit()
        source.setPlaceholderText('输入')
        output = QPlainTextEdit()
        output.setReadOnly(True)
        output.setPlaceholderText('结果')
        return source, output

    @staticmethod
    def _buttons(dialog, output, actions):
        row = QHBoxLayout()
        for label, handler in actions:
            button = QPushButton(label)
            button.clicked.connect(handler)
            row.addWidget(button)
        copy = QPushButton('复制结果')
        copy.clicked.connect(
            lambda: dialog._copy(output.toPlainText()))
        row.addWidget(copy)
        row.addStretch()
        return row

    def _copy(self, text):
        if not text:
            return
        QApplication.clipboard().setText(text)
        show_toast(self, '已复制到剪贴板')

    def _json_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        source, output = self._text_pair()
        layout.addWidget(source, 1)
        layout.addWidget(output, 1)

        def run(kind):
            try:
                output.setPlainText(
                    format_json(source.toPlainText())
                    if kind == 'format'
                    else minify_json(source.toPlainText()))
            except Exception as exc:                  # noqa: BLE001
                output.setPlainText(f'错误: {exc}')

        layout.addLayout(self._buttons(self, output, [
            ('格式化', lambda: run('format')),
            ('压缩', lambda: run('minify')),
        ]))
        return page

    def _base64_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        source, output = self._text_pair()
        layout.addWidget(source, 1)
        layout.addWidget(output, 1)

        def run(kind):
            try:
                output.setPlainText(
                    base64_encode(source.toPlainText())
                    if kind == 'encode'
                    else base64_decode(source.toPlainText()))
            except Exception as exc:                  # noqa: BLE001
                output.setPlainText(f'错误: {exc}')

        layout.addLayout(self._buttons(self, output, [
            ('编码', lambda: run('encode')),
            ('解码', lambda: run('decode')),
        ]))
        return page

    def _url_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        source, output = self._text_pair()
        layout.addWidget(source, 1)
        layout.addWidget(output, 1)

        def run(kind):
            try:
                output.setPlainText(
                    url_encode(source.toPlainText())
                    if kind == 'encode'
                    else url_decode(source.toPlainText()))
            except Exception as exc:                  # noqa: BLE001
                output.setPlainText(f'错误: {exc}')

        layout.addLayout(self._buttons(self, output, [
            ('编码', lambda: run('encode')),
            ('解码', lambda: run('decode')),
        ]))
        return page

    def _hash_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        source = QPlainTextEdit()
        source.setPlaceholderText('输入文本')
        layout.addWidget(source, 1)
        self.hash_algo = QComboBox()
        self.hash_algo.addItems(['MD5', 'SHA1', 'SHA256', 'SHA512'])
        form = QFormLayout()
        form.addRow('算法:', self.hash_algo)
        layout.addLayout(form)
        output = QPlainTextEdit()
        output.setReadOnly(True)
        output.setPlaceholderText('哈希结果')
        layout.addWidget(output, 1)

        def run():
            try:
                output.setPlainText(
                    hash_text(source.toPlainText(),
                              self.hash_algo.currentText().lower()))
            except Exception as exc:                  # noqa: BLE001
                output.setPlainText(f'错误: {exc}')

        layout.addLayout(self._buttons(self, output, [('计算', run)]))
        return page

    def _time_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        self.ts_edit = QLineEdit()
        self.ts_edit.setPlaceholderText('Unix 时间戳，如 1700000000')
        form.addRow('时间戳:', self.ts_edit)
        self.dt_edit = QLineEdit()
        self.dt_edit.setPlaceholderText('YYYY-MM-DD HH:MM:SS')
        form.addRow('日期时间:', self.dt_edit)
        layout.addLayout(form)
        self.time_output = QPlainTextEdit()
        self.time_output.setReadOnly(True)
        self.time_output.setPlaceholderText('结果')
        layout.addWidget(self.time_output, 1)
        layout.addLayout(self._buttons(self, self.time_output, [
            ('时间戳 → 日期', self._ts_to_dt),
            ('日期 → 时间戳', self._dt_to_ts),
            ('当前时间戳', self._current_ts),
        ]))
        return page

    def _ts_to_dt(self):
        try:
            self.time_output.setPlainText(
                timestamp_to_datetime(self.ts_edit.text()))
        except Exception as exc:                      # noqa: BLE001
            self.time_output.setPlainText(f'错误: {exc}')

    def _dt_to_ts(self):
        try:
            self.time_output.setPlainText(
                str(datetime_to_timestamp(self.dt_edit.text())))
        except Exception as exc:                      # noqa: BLE001
            self.time_output.setPlainText(f'错误: {exc}')

    def _current_ts(self):
        self.ts_edit.setText(str(int(time.time())))
        self._ts_to_dt()

    def _sql_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        source, output = self._text_pair()
        layout.addWidget(source, 1)
        layout.addWidget(output, 1)

        def run(kind):
            try:
                output.setPlainText(
                    escape_sql_string(source.toPlainText())
                    if kind == 'escape'
                    else unescape_sql_string(source.toPlainText()))
            except Exception as exc:                  # noqa: BLE001
                output.setPlainText(f'错误: {exc}')

        layout.addLayout(self._buttons(self, output, [
            ('转义', lambda: run('escape')),
            ('反转义', lambda: run('unescape')),
        ]))
        return page


def new_uuid():
    return str(uuid.uuid4())
