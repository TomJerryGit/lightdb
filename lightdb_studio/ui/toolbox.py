"""开发者实用工具箱：JSON/Base64/URL/哈希/时间戳/SQL 转义。

纯函数便于单测；对话框只做输入输出与复制，不访问数据库。
"""
import base64
import hashlib
import json
import re
import secrets
import socket
import string
import time
import urllib.parse
import uuid
from datetime import datetime

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QApplication, QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QLabel,
    QPlainTextEdit, QPushButton, QTabWidget, QWidget, QComboBox,
    QFormLayout, QSpinBox, QDoubleSpinBox, QCheckBox,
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
    _TAB_KEYS = ('json', 'base64', 'url', 'hash', 'time', 'sql',
                 'password', 'regex', 'base', 'port', 'sql_params')

    def __init__(self, parent=None, tab=None):
        super().__init__(parent)
        self.setWindowTitle(i18n.t('toolbox.title'))
        self.resize(820, 620)
        self._port_thread = None
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        tabs = (
            ('JSON', self._json_tab, 'json'),
            ('Base64', self._base64_tab, 'base64'),
            ('URL', self._url_tab, 'url'),
            (i18n.t('toolbox.tab_hash'), self._hash_tab, 'hash'),
            (i18n.t('toolbox.tab_time'), self._time_tab, 'time'),
            (i18n.t('toolbox.tab_sql'), self._sql_tab, 'sql'),
            (i18n.t('toolbox.tab_password'), self._password_tab, 'password'),
            (i18n.t('toolbox.tab_regex'), self._regex_tab, 'regex'),
            (i18n.t('toolbox.tab_base'), self._base_tab, 'base'),
            (i18n.t('toolbox.tab_port'), self._port_tab, 'port'),
            (i18n.t('toolbox.tab_sql_params'), self._sql_param_tab,
             'sql_params'),
        )
        for label, factory, key in tabs:
            index = self.tabs.addTab(factory(), label)
            self.tabs.setTabToolTip(
                index, i18n.t('toolbox.tool_suffix').format(label=label))
        layout.addWidget(self.tabs, 1)
        close = QPushButton(i18n.t('toolbox.close'))
        close.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(close)
        layout.addLayout(row)
        if tab in self._TAB_KEYS:
            self.tabs.setCurrentIndex(self._TAB_KEYS.index(tab))

    def closeEvent(self, event):
        thread = self._port_thread
        if thread is not None and thread.isRunning():
            thread.wait(1500)
        super().closeEvent(event)

    @staticmethod
    def _text_pair():
        source = QPlainTextEdit()
        source.setPlaceholderText(i18n.t('toolbox.input'))
        output = QPlainTextEdit()
        output.setReadOnly(True)
        output.setPlaceholderText(i18n.t('toolbox.result'))
        return source, output

    @staticmethod
    def _buttons(dialog, output, actions):
        row = QHBoxLayout()
        for label, handler in actions:
            button = QPushButton(label)
            button.clicked.connect(handler)
            row.addWidget(button)
        copy = QPushButton(i18n.t('toolbox.copy_result'))
        copy.clicked.connect(
            lambda: dialog._copy(output.toPlainText()))
        row.addWidget(copy)
        row.addStretch()
        return row

    def _copy(self, text):
        if not text:
            return
        QApplication.clipboard().setText(text)
        show_toast(self, i18n.t('toolbox.copied'))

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
            (i18n.t('toolbox.btn_format'), lambda: run('format')),
            (i18n.t('toolbox.btn_minify'), lambda: run('minify')),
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
            (i18n.t('toolbox.btn_encode'), lambda: run('encode')),
            (i18n.t('toolbox.btn_decode'), lambda: run('decode')),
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
            (i18n.t('toolbox.btn_encode'), lambda: run('encode')),
            (i18n.t('toolbox.btn_decode'), lambda: run('decode')),
        ]))
        return page

    def _hash_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        source = QPlainTextEdit()
        source.setPlaceholderText(i18n.t('toolbox.text_input'))
        layout.addWidget(source, 1)
        self.hash_algo = QComboBox()
        self.hash_algo.addItems(['MD5', 'SHA1', 'SHA256', 'SHA512'])
        form = QFormLayout()
        form.addRow(i18n.t('toolbox.algorithm'), self.hash_algo)
        layout.addLayout(form)
        output = QPlainTextEdit()
        output.setReadOnly(True)
        output.setPlaceholderText(i18n.t('toolbox.hash_result'))
        layout.addWidget(output, 1)

        def run():
            try:
                output.setPlainText(
                    hash_text(source.toPlainText(),
                              self.hash_algo.currentText().lower()))
            except Exception as exc:                  # noqa: BLE001
                output.setPlainText(f'错误: {exc}')

        layout.addLayout(self._buttons(self, output, [(i18n.t('toolbox.btn_hash'), run)]))
        return page

    def _time_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        self.ts_edit = QLineEdit()
        self.ts_edit.setPlaceholderText(i18n.t('toolbox.ts_placeholder'))
        form.addRow(i18n.t('toolbox.timestamp'), self.ts_edit)
        self.dt_edit = QLineEdit()
        self.dt_edit.setPlaceholderText('YYYY-MM-DD HH:MM:SS')
        form.addRow(i18n.t('toolbox.datetime'), self.dt_edit)
        layout.addLayout(form)
        self.time_output = QPlainTextEdit()
        self.time_output.setReadOnly(True)
        self.time_output.setPlaceholderText(i18n.t('toolbox.result'))
        layout.addWidget(self.time_output, 1)
        layout.addLayout(self._buttons(self, self.time_output, [
            (i18n.t('toolbox.tab_time') + ' → Date', self._ts_to_dt),
            ('Date → ' + i18n.t('toolbox.tab_time'), self._dt_to_ts),
            ('Current ' + i18n.t('toolbox.tab_time'), self._current_ts),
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
            (i18n.t('toolbox.btn_escape'), lambda: run('escape')),
            (i18n.t('toolbox.btn_unescape'), lambda: run('unescape')),
        ]))
        return page

    def _password_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        self.pwd_length = QSpinBox()
        self.pwd_length.setRange(4, 128)
        self.pwd_length.setValue(16)
        form.addRow(i18n.t('toolbox.length'), self.pwd_length)
        self.pwd_count = QSpinBox()
        self.pwd_count.setRange(1, 50)
        self.pwd_count.setValue(1)
        form.addRow(i18n.t('toolbox.count'), self.pwd_count)
        layout.addLayout(form)
        self.pwd_upper = QCheckBox(i18n.t('toolbox.upper'))
        self.pwd_lower = QCheckBox(i18n.t('toolbox.lower'))
        self.pwd_digits = QCheckBox(i18n.t('toolbox.digits'))
        self.pwd_symbols = QCheckBox(i18n.t('toolbox.symbols'))
        for box in (self.pwd_upper, self.pwd_lower,
                    self.pwd_digits, self.pwd_symbols):
            box.setChecked(True)
            layout.addWidget(box)
        output = QPlainTextEdit()
        output.setReadOnly(True)
        output.setPlaceholderText(i18n.t('toolbox.generated'))
        layout.addWidget(output, 1)

        def run():
            try:
                output.setPlainText('\n'.join(
                    generate_password(
                        self.pwd_length.value(),
                        self.pwd_upper.isChecked(),
                        self.pwd_lower.isChecked(),
                        self.pwd_digits.isChecked(),
                        self.pwd_symbols.isChecked())
                    for _ in range(self.pwd_count.value())))
            except Exception as exc:                  # noqa: BLE001
                output.setPlainText(f'错误: {exc}')

        layout.addLayout(self._buttons(self, output, [(i18n.t('toolbox.btn_generate'), run)]))
        return page

    def _regex_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        self.regex_pattern = QLineEdit()
        self.regex_pattern.setPlaceholderText(
            i18n.t('toolbox.regex_placeholder'))
        layout.addWidget(self.regex_pattern)
        row = QHBoxLayout()
        self.regex_ignore_case = QCheckBox(i18n.t('toolbox.ignore_case'))
        self.regex_multiline = QCheckBox(i18n.t('toolbox.multiline'))
        row.addWidget(self.regex_ignore_case)
        row.addWidget(self.regex_multiline)
        row.addStretch()
        layout.addLayout(row)
        source = QPlainTextEdit()
        source.setPlaceholderText(i18n.t('toolbox.match_text'))
        layout.addWidget(source, 1)
        output = QPlainTextEdit()
        output.setReadOnly(True)
        output.setPlaceholderText(i18n.t('toolbox.match_result'))
        layout.addWidget(output, 1)

        def run():
            try:
                matches = regex_matches(
                    self.regex_pattern.text(), source.toPlainText(),
                    self.regex_ignore_case.isChecked(),
                    self.regex_multiline.isChecked())
                if not matches:
                    output.setPlainText(i18n.t('toolbox.no_match'))
                    return
                lines = []
                for value, start, end, groups in matches:
                    line = f'[{start}:{end}] {value}'
                    if groups:
                        line += f'  groups={groups}'
                    lines.append(line)
                output.setPlainText('\n'.join(lines))
            except Exception as exc:                  # noqa: BLE001
                output.setPlainText(f'错误: {exc}')

        layout.addLayout(self._buttons(self, output, [(i18n.t('toolbox.btn_regex_test'), run)]))
        return page

    def _base_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        self.base_input = QLineEdit()
        self.base_input.setPlaceholderText(
            i18n.t('toolbox.int_placeholder'))
        form.addRow(i18n.t('toolbox.value'), self.base_input)
        self.base_from = QComboBox()
        self.base_from.addItems(['10', '2', '8', '16'])
        form.addRow(i18n.t('toolbox.input_base'), self.base_from)
        layout.addLayout(form)
        output = QPlainTextEdit()
        output.setReadOnly(True)
        output.setPlaceholderText(i18n.t('toolbox.base_result'))
        layout.addWidget(output, 1)

        def run():
            try:
                values = convert_to_bases(
                    self.base_input.text(), self.base_from.currentText())
                output.setPlainText(
                    '\n'.join(i18n.t('toolbox.base_line').format(
                        base=base, value=value)
                        for base, value in values.items()))
            except Exception as exc:                  # noqa: BLE001
                output.setPlainText(f'错误: {exc}')

        layout.addLayout(self._buttons(self, output, [(i18n.t('toolbox.btn_convert'), run)]))
        return page

    def _port_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        self.port_host = QLineEdit('127.0.0.1')
        form.addRow(i18n.t('toolbox.host'), self.port_host)
        self.port_port = QSpinBox()
        self.port_port.setRange(1, 65535)
        self.port_port.setValue(8898)
        form.addRow(i18n.t('toolbox.port'), self.port_port)
        self.port_timeout = QDoubleSpinBox()
        self.port_timeout.setRange(0.2, 10.0)
        self.port_timeout.setValue(2.0)
        self.port_timeout.setSuffix(i18n.t('toolbox.seconds_suffix'))
        form.addRow(i18n.t('toolbox.timeout'), self.port_timeout)
        layout.addLayout(form)
        self.port_result = QLabel(i18n.t('toolbox.port_hint'))
        self.port_result.setWordWrap(True)
        layout.addWidget(self.port_result)
        self.port_btn = QPushButton(i18n.t('toolbox.test'))
        self.port_btn.clicked.connect(self._run_port_check)
        layout.addWidget(self.port_btn)
        layout.addStretch()
        return page

    def _run_port_check(self):
        if self._port_thread is not None and self._port_thread.isRunning():
            return
        self.port_btn.setEnabled(False)
        self.port_result.setText(i18n.t('toolbox.checking'))
        worker = _PortWorker(
            self.port_host.text().strip(),
            self.port_port.value(),
            self.port_timeout.value(), self)
        worker.done.connect(self._on_port_done)
        worker.finished.connect(worker.deleteLater)
        self._port_thread = worker
        worker.start()

    def _on_port_done(self, ok, message):
        self._port_thread = None
        self.port_btn.setEnabled(True)
        self.port_result.setText(('✓ ' if ok else '✗ ') + message)
        self.port_result.setStyleSheet(
            'color: %s;' % ('#2e7d32' if ok else '#c62828'))

    def _sql_param_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        label = QLabel(i18n.t('toolbox.sql_template'))
        layout.addWidget(label)
        self.param_sql = QPlainTextEdit()
        self.param_sql.setPlaceholderText(
            "SELECT * FROM users WHERE name = ? AND age > ?")
        layout.addWidget(self.param_sql, 1)
        label = QLabel(i18n.t('toolbox.params'))
        layout.addWidget(label)
        self.param_values = QPlainTextEdit()
        self.param_values.setPlaceholderText("Alice\n18")
        layout.addWidget(self.param_values, 1)
        output = QPlainTextEdit()
        output.setReadOnly(True)
        output.setPlaceholderText(i18n.t('toolbox.sql_output'))
        layout.addWidget(output, 1)

        def run():
            try:
                params = [parse_param_line(line) for line in
                          self.param_values.toPlainText().splitlines()
                          if line.strip()]
                literal = parameterize_sql(
                    self.param_sql.toPlainText(), params)
                output.setPlainText(
                    literal + '\n\n-- Python 参数\n' + python_params(params))
            except Exception as exc:                  # noqa: BLE001
                output.setPlainText(f'错误: {exc}')

        layout.addLayout(self._buttons(self, output, [(i18n.t('toolbox.btn_generate'), run)]))
        return page


def new_uuid():
    return str(uuid.uuid4())


def generate_password(length=16, upper=True, lower=True, digits=True,
                      symbols=True):
    pools = []
    if upper:
        pools.append(string.ascii_uppercase)
    if lower:
        pools.append(string.ascii_lowercase)
    if digits:
        pools.append(string.digits)
    if symbols:
        pools.append('!@#$%^&*()-_=+[]{};:,.?')
    if not pools:
        raise ValueError('至少选择一种字符集')
    length = max(int(length), len(pools))
    chars = [secrets.choice(pool) for pool in pools]
    all_chars = ''.join(pools)
    chars.extend(secrets.choice(all_chars)
                 for _ in range(length - len(chars)))
    secrets.SystemRandom().shuffle(chars)
    return ''.join(chars)


def regex_matches(pattern, text, ignore_case=False, multiline=False):
    flags = 0
    if ignore_case:
        flags |= re.IGNORECASE
    if multiline:
        flags |= re.MULTILINE
    compiled = re.compile(pattern, flags)
    return [(match.group(0), match.start(), match.end(), match.groups())
            for match in compiled.finditer(text)]


def convert_to_bases(text, from_base=10):
    value = int(str(text).strip(), int(from_base))
    return {
        '2': format(value, 'b'),
        '8': format(value, 'o'),
        '10': str(value),
        '16': format(value, 'X'),
    }


def check_port(host, port, timeout=2.0):
    """TCP 连通性诊断；成功/失败都返回可读结论。"""
    try:
        with socket.create_connection((str(host), int(port)),
                                      timeout=float(timeout)):
            return True, f'{host}:{port} 可连接'
    except Exception as exc:                          # noqa: BLE001
        return False, f'{host}:{port} 连接失败: {type(exc).__name__}: {exc}'


def sql_literal(value):
    if value is None:
        return 'NULL'
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    text = str(value)
    return "'" + text.replace('\\', '\\\\').replace("'", "\\'") + "'"


def parse_param_line(line):
    text = str(line or '').strip()
    if text.upper() == 'NULL':
        return None
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return text


def parameterize_sql(template, params):
    parts = str(template).split('?')
    if len(parts) != len(params) + 1:
        raise ValueError(
            f'占位符数量不匹配：SQL 有 {len(parts) - 1} 个 ?，'
            f'参数有 {len(params)} 个')
    output = parts[0]
    for value, tail in zip(params, parts[1:]):
        output += sql_literal(value) + tail
    return output


def python_params(params):
    return '(' + ', '.join(repr(value) for value in params) + ')'


class _PortWorker(QThread):
    done = Signal(bool, str)

    def __init__(self, host, port, timeout, parent=None):
        super().__init__(parent)
        self.host = host
        self.port = port
        self.timeout = timeout

    def run(self):
        ok, message = check_port(self.host, self.port, self.timeout)
        self.done.emit(ok, message)
