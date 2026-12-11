# -*- coding: utf-8 -*-
"""导入导出对话框（P1-4：分块 + 后台线程 + 进度 + 取消）

语义约定（**显式写清楚，避免误解**）：
- 导入按 `DEFAULT_BATCH_SIZE=500` 行/批执行；**取消后停止后续批次，已提交的
  批次不回滚**（每批由 `execute_many` 独立提交，autocommit 语义），结果里
  `cancelled=True` 并给出“已导入 N 行”。
- 批失败时逐行重试定位失败行，收集 `失败行号 / 错误 / 值`，可导出 CSV 报告。
- 导出（CSV / XLSX）在后台线程分块写文件；**取消或失败会删除不完整文件**。

worker 只做 DB/IO，不触碰 QWidget；进度/完成通过 Qt 信号回主线程。
"""
import csv
import json
import os
import threading
import time

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Qt, Signal
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QFileDialog, QMessageBox, QProgressDialog, QDialogButtonBox,
    QCheckBox, QTableWidget, QTableWidgetItem, QComboBox,
)
from ..utils.i18n import i18n
from .state_views import ErrorStateLabel
from .a11y import apply_form_accessible_names

DEFAULT_BATCH_SIZE = 500

__all__ = [
    'DEFAULT_BATCH_SIZE', 'ImportCSVDialog', 'ExportCSVDialog',
    'ImportWorker', 'ExportWorker', 'TransferSignals', 'load_import_file',
    'chunk_rows', 'normalize_import_params', 'execute_chunked_import',
    'write_failure_report', 'write_export_chunked', 'ExportCancelled',
]


def load_import_file(path, skip_header=True):
    """读取 CSV / XLSX / JSON 为 {'headers','rows','kind'}。

    格式错误、空文件、空表都抛 ValueError（调用方显式提示，不静默假成功）。
    XLSX 用 openpyxl 只读；JSON 支持数组对象与数组数组。
    """
    from pathlib import Path
    p = Path(path)
    if not p.exists():
        raise ValueError(f'文件不存在: {path}')
    ext = p.suffix.lower()
    if ext == '.csv':
        try:
            try:
                with open(p, 'r', encoding='utf-8-sig', newline='') as f:
                    all_rows = list(csv.reader(f))
            except UnicodeDecodeError:
                with open(p, 'r', encoding='gbk', newline='') as f:
                    all_rows = list(csv.reader(f))
        except Exception as exc:                      # noqa: BLE001
            raise ValueError(f'CSV 读取失败: {exc}') from exc
        if not all_rows:
            raise ValueError('CSV 为空（没有数据行）')
        if skip_header:
            headers, rows = all_rows[0], all_rows[1:]
        else:
            headers = [f'col{i+1}' for i in range(len(all_rows[0]))]
            rows = all_rows
        kind = 'csv'
    elif ext == '.xlsx':
        try:
            import openpyxl
            wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
            try:
                ws = wb.active
                values = [list(r) for r in ws.iter_rows(values_only=True)]
            finally:
                wb.close()
        except Exception as exc:                      # noqa: BLE001
            raise ValueError(f'XLSX 读取失败: {exc}') from exc
        values = [[('' if v is None else v) for v in row] for row in values]
        while values and not any(str(v).strip() for v in values[-1]):
            values.pop()
        if not values:
            raise ValueError('XLSX 为空（没有数据行）')
        if skip_header:
            headers = [str(v) for v in values[0]]
            rows = [list(r) for r in values[1:]]
        else:
            headers = [f'col{i+1}' for i in range(len(values[0]))]
            rows = values
        kind = 'xlsx'
    elif ext == '.json':
        try:
            with open(p, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as exc:                      # noqa: BLE001
            raise ValueError(f'JSON 解析失败: {exc}') from exc
        if isinstance(data, dict) and isinstance(data.get('data'), list):
            data = data['data']
        if not isinstance(data, list):
            raise ValueError('JSON 必须是数组（对象数组或数组的数组）')
        if not data:
            raise ValueError('JSON 为空（没有数据行）')
        if all(isinstance(item, dict) for item in data):
            headers = []
            for item in data:
                for key in item:
                    if key not in headers:
                        headers.append(key)
            rows = [[item.get(h, '') for h in headers] for item in data]
        elif all(isinstance(item, list) for item in data):
            if skip_header:
                headers = [str(v) for v in data[0]]
                rows = [list(r) for r in data[1:]]
            else:
                headers = [f'col{i+1}' for i in range(len(data[0]))]
                rows = [list(r) for r in data]
        else:
            raise ValueError('JSON 数组元素必须全部是对象或全部是数组')
        kind = 'json'
    else:
        raise ValueError(f'不支持的文件格式: {ext or "(无扩展名)"}（支持 .csv/.xlsx/.json）')
    if not rows:
        raise ValueError(f'{kind.upper()} 只有表头，没有数据行')
    return {'headers': headers, 'rows': rows, 'kind': kind}


# ==================== 纯逻辑（可在 worker/单测直接调用） ====================

def chunk_rows(rows, batch_size=DEFAULT_BATCH_SIZE):
    """把行序列按批切片（生成器）。"""
    size = max(1, int(batch_size or DEFAULT_BATCH_SIZE))
    rows = list(rows)
    for i in range(0, len(rows), size):
        yield rows[i:i + size]


def normalize_import_params(rows, n_cols):
    """CSV 行 → 参数元组：空字符串视作 NULL，列数不足补 None，多余列忽略。"""
    params = []
    for row in rows:
        vals = []
        for i in range(n_cols):
            v = row[i] if i < len(row) else None
            vals.append(None if v == '' else v)
        params.append(tuple(vals))
    return params


def execute_chunked_import(conn, sql, params_list, batch_size=DEFAULT_BATCH_SIZE,
                           progress_cb=None, cancel_cb=None) -> dict:
    """分块执行 INSERT（核心逻辑；worker 线程调用，单测可直接调用）。

    返回 dict:
      success  已成功行数
      failures [{'row': 行号(1-based), 'error': 错误文本, 'values': [...]}]
      processed 已处理行数（含失败）
      cancelled 是否被取消
      total     总行数
    """
    params_list = list(params_list)
    total = len(params_list)
    success = 0
    processed = 0
    failures = []
    cancelled = False

    for start, batch in zip(range(0, total, max(1, int(batch_size))),
                            chunk_rows(params_list, batch_size)):
        if cancel_cb is not None and cancel_cb():
            cancelled = True
            break
        err = None
        try:
            _n, err = conn.execute_many(sql, batch)
        except Exception as exc:                      # noqa: BLE001
            err = str(exc)
        if err:
            # 批失败：逐行重试，定位具体失败行（成功行照常计入）
            for off, params in enumerate(batch):
                if cancel_cb is not None and cancel_cb():
                    cancelled = True
                    break
                rerr = None
                try:
                    _n, rerr = conn.execute(sql, params)
                except Exception as exc:              # noqa: BLE001
                    rerr = str(exc)
                if rerr:
                    failures.append({'row': start + off + 1,
                                     'error': str(rerr),
                                     'values': list(params)})
                else:
                    success += 1
                processed += 1
                if progress_cb is not None:
                    progress_cb(min(processed, total), total)
            if cancelled:
                break
            continue
        success += len(batch)
        processed += len(batch)
        if progress_cb is not None:
            progress_cb(min(processed, total), total)

    if cancel_cb is not None and cancel_cb():
        cancelled = True
    return {'success': success, 'failures': failures,
            'processed': processed, 'cancelled': cancelled, 'total': total}


def write_failure_report(failures, filepath) -> int:
    """把失败行写成 CSV（含 行号 / 错误原因 / 值）；返回条数。"""
    failures = list(failures or [])
    with open(filepath, 'w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['行号', i18n.t('impexp.col_error'), '值'])
        for item in failures:
            values = item.get('values')
            try:
                values_text = json.dumps(values, ensure_ascii=False,
                                         default=str)
            except Exception:
                values_text = str(values)
            writer.writerow([item.get('row', ''), item.get('error', ''),
                             values_text])
    return len(failures)


class ExportCancelled(Exception):
    """导出被取消（内部用；文件已被删除）。"""


def _jsonable(value):
    """导出 JSON 的可序列化值：bytes→hex、日期→ISO、其它按原类型。"""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, bytes):
        return '0x' + value.hex()
    try:
        import datetime as _dt
        if isinstance(value, (_dt.datetime, _dt.date, _dt.time)):
            return value.isoformat()
    except Exception:
        pass
    return str(value)


def _sql_ident(name):
    return '`' + str(name).replace('`', '``') + '`'


def _sql_literal(value, null_as_empty=False):
    """SQL 字面量：NULL/数字/布尔/bytes/字符串（转义安全）。"""
    if value is None:
        return '' if null_as_empty else 'NULL'
    if isinstance(value, bool):
        return '1' if value else '0'
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, bytes):
        return "0x" + value.hex()
    text = str(value)
    escaped = (text.replace('\\', '\\\\')
               .replace("'", "\\'")
               .replace('\x00', ''))
    return "'" + escaped + "'"


def write_export_chunked(filepath, columns, rows, fmt='csv',
                         with_header=True, null_as_empty=True,
                         batch_size=DEFAULT_BATCH_SIZE,
                         progress_cb=None, cancel_cb=None,
                         chunk_delay=0.0, table_name='query_result'):
    """分块写导出文件（CSV / XLSX / JSON / SQL INSERT）。

    - JSON：对象数组（键=列名），值经 `_jsonable` 处理；
    - SQL INSERT：`INSERT INTO <表> (<列>) VALUES (...)`，NULL/字符串转义安全；
    - 分块、进度回调、取消删除不完整文件语义与 CSV/XLSX 一致。
    返回写入行数。
    """
    columns = list(columns or [])
    rows = list(rows or [])
    total = len(rows)
    fmt = (fmt or 'csv').lower()
    if fmt in ('sql', 'insert', 'sql_insert'):
        fmt = 'sql_insert'
    written = 0
    if fmt == 'json':
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write('[\n')
                first = True
                for batch in chunk_rows(rows, batch_size):
                    if cancel_cb is not None and cancel_cb():
                        raise ExportCancelled('cancelled')
                    for row in batch:
                        obj = {str(col): _jsonable(row[i] if i < len(row)
                                                   else None)
                               for i, col in enumerate(columns)}
                        if not first:
                            f.write(',\n')
                        f.write(json.dumps(obj, ensure_ascii=False))
                        first = False
                        written += 1
                    if progress_cb is not None:
                        progress_cb(written, total)
                    if chunk_delay:
                        time.sleep(chunk_delay)
                f.write('\n]\n')
            return written
        except ExportCancelled:
            _safe_remove(filepath)
            raise
        except Exception:
            _safe_remove(filepath)
            raise

    if fmt == 'sql_insert':
        table = _sql_ident(table_name or 'query_result')
        col_sql = ', '.join(_sql_ident(c) for c in columns)
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write('-- LightDB Studio SQL INSERT export\n')
                f.write(f'-- rows: {total}\n')
                for batch in chunk_rows(rows, batch_size):
                    if cancel_cb is not None and cancel_cb():
                        raise ExportCancelled('cancelled')
                    for row in batch:
                        values = ', '.join(
                            _sql_literal(v, null_as_empty=False)
                            for v in row)
                        f.write(f'INSERT INTO {table} ({col_sql}) '
                                f'VALUES ({values});\n')
                        written += 1
                    if progress_cb is not None:
                        progress_cb(written, total)
                    if chunk_delay:
                        time.sleep(chunk_delay)
            return written
        except ExportCancelled:
            _safe_remove(filepath)
            raise
        except Exception:
            _safe_remove(filepath)
            raise

    if fmt == 'xlsx':
        # 注：调用方已经持有 rows 列表；这里用普通 Workbook 按批 append，
        # 取消时**不 save**，因此不会产生不完整文件（也无法留下半截 xlsx）。
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.title = 'Sheet1'
        if with_header:
            ws.append([str(c) for c in columns])
        null_as = '' if null_as_empty else 'NULL'
        try:
            for batch in chunk_rows(rows, batch_size):
                if cancel_cb is not None and cancel_cb():
                    raise ExportCancelled('cancelled')
                for row in batch:
                    ws.append([null_as if v is None else v for v in row])
                written += len(batch)
                if progress_cb is not None:
                    progress_cb(written, total)
                if chunk_delay:
                    time.sleep(chunk_delay)
            wb.save(filepath)
            return written
        except ExportCancelled:
            _safe_remove(filepath)
            raise
        except Exception:
            _safe_remove(filepath)
            raise
        finally:
            try:
                wb.close()
            except Exception:
                pass

    null_as = '' if null_as_empty else 'NULL'
    try:
        with open(filepath, 'w', encoding='utf-8-sig', newline='') as f:
            writer = csv.writer(f)
            if with_header:
                writer.writerow(columns)
            for batch in chunk_rows(rows, batch_size):
                if cancel_cb is not None and cancel_cb():
                    raise ExportCancelled('cancelled')
                for row in batch:
                    writer.writerow([null_as if v is None else v for v in row])
                written += len(batch)
                if progress_cb is not None:
                    progress_cb(written, total)
                if chunk_delay:
                    time.sleep(chunk_delay)
        return written
    except ExportCancelled:
        _safe_remove(filepath)
        raise
    except Exception:
        _safe_remove(filepath)
        raise


def _safe_remove(path):
    try:
        if path and os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


# ==================== 后台 worker ====================

class TransferSignals(QObject):
    progress = Signal(int, int)      # done, total
    finished = Signal(object)        # result dict
    failed = Signal(str)


class ImportWorker(QRunnable):
    """后台分块导入 worker。"""

    def __init__(self, conn, sql, params_list, batch_size=DEFAULT_BATCH_SIZE):
        super().__init__()
        self.setAutoDelete(False)
        self.conn = conn
        self.sql = sql
        self.params_list = list(params_list)
        self.batch_size = int(batch_size or DEFAULT_BATCH_SIZE)
        self.signals = TransferSignals()
        self._cancel_event = threading.Event()

    def cancel(self):
        self._cancel_event.set()

    @property
    def cancel_requested(self) -> bool:
        return self._cancel_event.is_set()

    def run(self):
        try:
            result = execute_chunked_import(
                self.conn, self.sql, self.params_list,
                batch_size=self.batch_size,
                progress_cb=lambda done, total:
                    self.signals.progress.emit(int(done), int(total)),
                cancel_cb=lambda: self._cancel_event.is_set())
            self.signals.finished.emit(result)
        except BaseException as exc:                  # noqa: BLE001
            self.signals.failed.emit(str(exc))


class ExportWorker(QRunnable):
    """后台分块导出 worker（CSV/XLSX/JSON/SQL INSERT；取消删除不完整文件）。"""

    def __init__(self, filepath, columns, rows, fmt='csv',
                 with_header=True, null_as_empty=True,
                 batch_size=DEFAULT_BATCH_SIZE, chunk_delay=0.0,
                 table_name='query_result'):
        super().__init__()
        self.setAutoDelete(False)
        self.filepath = filepath
        self.columns = list(columns or [])
        self.rows = list(rows or [])
        self.fmt = fmt
        self.with_header = bool(with_header)
        self.null_as_empty = bool(null_as_empty)
        self.batch_size = int(batch_size or DEFAULT_BATCH_SIZE)
        self.chunk_delay = float(chunk_delay or 0.0)
        self.table_name = table_name or 'query_result'
        self.signals = TransferSignals()
        self._cancel_event = threading.Event()

    def cancel(self):
        self._cancel_event.set()

    @property
    def cancel_requested(self) -> bool:
        return self._cancel_event.is_set()

    def run(self):
        try:
            written = write_export_chunked(
                self.filepath, self.columns, self.rows, fmt=self.fmt,
                with_header=self.with_header,
                null_as_empty=self.null_as_empty,
                batch_size=self.batch_size,
                progress_cb=lambda done, total:
                    self.signals.progress.emit(int(done), int(total)),
                cancel_cb=lambda: self._cancel_event.is_set(),
                chunk_delay=self.chunk_delay,
                table_name=self.table_name)
            self.signals.finished.emit({
                'ok': True, 'cancelled': False, 'written': written,
                'path': self.filepath, 'file_deleted': False})
        except ExportCancelled:
            self.signals.finished.emit({
                'ok': False, 'cancelled': True, 'written': 0,
                'path': self.filepath, 'file_deleted': True})
        except BaseException as exc:                  # noqa: BLE001
            _safe_remove(self.filepath)
            self.signals.failed.emit(str(exc))


# ==================== 导入对话框 ====================

class ImportCSVDialog(QDialog):
    """CSV 导入到表（P1-4：分块后台导入 + 进度 + 取消 + 失败报告）"""

    def __init__(self, conn, table_name, columns, parent=None):
        super().__init__(parent)
        self.conn = conn
        self.table_name = table_name
        self.columns = columns
        self.csv_path = ""
        self.headers = []
        self.rows = []
        self.file_kind = ''
        self.last_error = ''
        self.last_import_result = None
        self._worker = None
        self._signals = None
        self._progress = None
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        self.batch_size = DEFAULT_BATCH_SIZE   # 可被测试/调用方覆盖
        self.setWindowTitle(i18n.t('impexp.import_csv_title').format(
            table=table_name))
        self.resize(760, 560)
        self._build_ui()
        apply_form_accessible_names(self)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        self.error_hint = ErrorStateLabel('')
        self.error_hint.setVisible(False)
        layout.addWidget(self.error_hint)

        # 文件行
        file_row = QHBoxLayout()
        file_row.addWidget(QLabel(i18n.t('impexp.data_file')))
        self.file_edit = QLineEdit()
        self.file_edit.setReadOnly(True)
        file_row.addWidget(self.file_edit)
        browse_btn = QPushButton(i18n.t('impexp.browse'))
        browse_btn.clicked.connect(self._browse)
        file_row.addWidget(browse_btn)
        layout.addLayout(file_row)

        # 选项
        opt_row = QHBoxLayout()
        self.skip_header = QCheckBox(i18n.t('impexp.header'))
        self.skip_header.setChecked(True)
        self.skip_header.stateChanged.connect(self._reload_preview)
        opt_row.addWidget(self.skip_header)

        self.truncate = QCheckBox(i18n.t('impexp.truncate'))
        opt_row.addWidget(self.truncate)
        opt_row.addStretch()
        layout.addLayout(opt_row)

        # 列映射信息
        self.map_label = QLabel("")
        self.map_label.setStyleSheet("color: #969696;")
        layout.addWidget(self.map_label)

        # 预览
        layout.addWidget(QLabel(i18n.t('impexp.preview')))
        self.preview = QTableWidget()
        layout.addWidget(self.preview)

        # 失败报告按钮（导入后才可能启用）
        report_row = QHBoxLayout()
        self.failure_btn = QPushButton(i18n.t('impexp.export_failed'))
        self.failure_btn.setEnabled(False)
        self.failure_btn.clicked.connect(self._export_failures)
        report_row.addWidget(self.failure_btn)
        report_row.addStretch()
        layout.addLayout(report_row)

        # 按钮
        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText(
            i18n.t('impexp.start'))
        buttons.button(QDialogButtonBox.Cancel).setText(
            i18n.t('impexp.cancel'))
        buttons.accepted.connect(self._do_import)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择数据文件", "",
            "数据文件 (*.csv *.xlsx *.json);;CSV (*.csv);;"
            "XLSX (*.xlsx);;JSON (*.json);;所有文件 (*.*)")
        if not path:
            return
        self.load_file(path)
        self._reload_preview()

    def _show_error(self, text: str):
        self.error_hint.setText(str(text or ''))
        self.error_hint.setAccessibleName(
            str(text or '') or i18n.t('msg.unknown_error'))
        self.error_hint.setVisible(True)

    def _clear_error(self):
        self.error_hint.setVisible(False)

    def load_file(self, path):
        """载入 CSV/XLSX/JSON；格式错误/空数据显式返回 False 并记录错误。"""
        try:
            data = load_import_file(path, skip_header=self.skip_header.isChecked())
        except Exception as exc:                      # noqa: BLE001
            self.last_error = str(exc)
            self.headers, self.rows = [], []
            self._show_error(str(exc))
            return False
        self.last_error = ''
        self._clear_error()
        self.file_kind = data['kind']
        self.csv_path = path
        self.headers = data['headers']
        self.rows = data['rows']
        self.file_edit.setText(path)
        self.setWindowTitle(i18n.t('impexp.import_title').format(
            kind=data['kind'].upper(), table=self.table_name))
        return True

    def _load_csv(self):
        self.headers = []
        self.rows = []
        if not self.csv_path:
            return
        try:
            try:
                with open(self.csv_path, 'r', encoding='utf-8', newline='') as f:
                    all_rows = list(csv.reader(f))
            except UnicodeDecodeError:
                with open(self.csv_path, 'r', encoding='gbk', newline='') as f:
                    all_rows = list(csv.reader(f))

            if not all_rows:
                return

            if self.skip_header.isChecked():
                self.headers = all_rows[0]
                self.rows = all_rows[1:]
            else:
                self.headers = [f"col{i+1}" for i in range(len(all_rows[0]))]
                self.rows = all_rows
        except Exception as e:
            self._show_error(str(e))

    def _reload_preview(self):
        if not self.rows:
            self.preview.clear()
            self.map_label.setText("")
            return

        n = min(20, len(self.rows))
        cols = len(self.rows[0]) if self.rows else 0
        self.preview.setColumnCount(cols)
        self.preview.setHorizontalHeaderLabels(
            self.headers or [f"col{i+1}" for i in range(cols)])
        self.preview.setRowCount(n)
        for ri in range(n):
            for ci in range(cols):
                v = self.rows[ri][ci] if ci < len(self.rows[ri]) else ''
                self.preview.setItem(ri, ci, QTableWidgetItem(str(v)))
        self.preview.resizeColumnsToContents()

        self.map_label.setText(i18n.t('impexp.info').format(
            cols=len(self.rows[0]) if self.rows else 0,
            table_cols=len(self.columns), rows=len(self.rows)))

    def build_import_sql(self):
        n_cols = len(self.columns)
        cols_str = ', '.join(f"`{c}`" for c in self.columns)
        placeholders = ', '.join(['%s'] * n_cols)
        return (f"INSERT INTO `{self.table_name}` ({cols_str}) "
                f"VALUES ({placeholders})")

    def _do_import(self):
        if not self.rows:
            self._show_error(i18n.t('impexp.no_data'))
            return
        if self._worker is not None:
            return

        n_cols = len(self.columns)
        csv_cols = len(self.rows[0]) if self.rows else 0
        if csv_cols != n_cols:
            ret = QMessageBox.question(
                self, i18n.t('impexp.column_mismatch_title'),
                i18n.t('impexp.column_mismatch_body').format(
                    csv=csv_cols, table=n_cols))
            if ret != QMessageBox.Yes:
                return

        if self.truncate.isChecked():
            ret = QMessageBox.question(
                self, i18n.t('msg.title.confirm'), i18n.t('impexp.truncate_confirm').format(
                    table=self.table_name))
            if ret != QMessageBox.Yes:
                return
            _, err = self.conn.execute(f"TRUNCATE TABLE `{self.table_name}`")
            if err:
                QMessageBox.critical(self, i18n.t('msg.title.error'), err)
                return

        sql = self.build_import_sql()
        params_list = normalize_import_params(self.rows, n_cols)
        self.last_import_result = None
        self.failure_btn.setEnabled(False)
        self._progress = QProgressDialog("导入中...", "取消", 0,
                                         len(params_list), self)
        self._progress.setWindowModality(Qt.WindowModal)
        self._progress.setMinimumDuration(0)
        self._progress.setValue(0)

        worker = ImportWorker(self.conn, sql, params_list,
                              batch_size=self.batch_size)
        self._worker = worker
        self._signals = worker.signals
        worker.signals.progress.connect(self._on_import_progress)
        worker.signals.finished.connect(self._on_import_finished)
        worker.signals.failed.connect(self._on_import_failed)
        self._progress.canceled.connect(worker.cancel)
        self._pool.start(worker)

    def _on_import_progress(self, done, total):
        if self._progress is not None:
            self._progress.setMaximum(int(total) or 1)
            self._progress.setValue(int(done))

    def _on_import_finished(self, result):
        self.last_import_result = dict(result or {})
        self._close_progress()
        self._worker = None
        failures = self.last_import_result.get('failures') or []
        success = self.last_import_result.get('success', 0)
        cancelled = self.last_import_result.get('cancelled', False)
        self.failure_btn.setEnabled(bool(failures))
        msg = f"成功 {success} 行，失败 {len(failures)} 行"
        if cancelled:
            msg += (f"\n\n已取消：已导入 {success} 行（**已提交批次不回滚**），"
                    f"后续批次未执行。")
        if failures:
            msg += "\n\n失败行可通过「导出失败行 CSV...」保存（含行号/原因）。"
        if cancelled:
            QMessageBox.information(self, i18n.t('impexp.import_cancelled_title'), msg)
        else:
            QMessageBox.information(self, i18n.t('msg.title.success'), msg)
            if not failures:
                self.accept()

    def _on_import_failed(self, error):
        self._close_progress()
        self._worker = None
        self._show_error(str(error))

    def _close_progress(self):
        if self._progress is not None:
            try:
                self._progress.close()
            except Exception:
                pass
            self._progress = None

    def _export_failures(self, filepath=None):
        failures = (self.last_import_result or {}).get('failures') or []
        if not failures:
            QMessageBox.information(self, i18n.t('msg.title.info'), i18n.t('impexp.no_failed_rows'))
            return False
        if not filepath:
            filepath, _ = QFileDialog.getSaveFileName(
                self, "导出失败行", f"{self.table_name}_import_failures.csv",
                "CSV 文件 (*.csv)")
        if not filepath:
            return False
        count = write_failure_report(failures, filepath)
        QMessageBox.information(
            self, i18n.t('msg.title.success'), i18n.t('impexp.export_failed_rows_done').format(
                    n=count, path=filepath))
        return True


# ==================== 导出对话框 ====================

class ExportCSVDialog(QDialog):
    """导出结果/表到 CSV 或 XLSX（P1-4：后台分块 + 进度 + 取消）"""

    def __init__(self, columns, rows, default_name="export.csv", parent=None):
        super().__init__(parent)
        self.columns = columns
        self.rows = rows
        self._worker = None
        self._signals = None
        self._progress = None
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        stem = os.path.splitext(str(default_name or 'export'))[0]
        import re as _re
        self.table_name = (_re.sub(r'[^A-Za-z0-9_$]', '_', stem)
                           or 'query_result')
        self.setWindowTitle(i18n.t('impexp.export_title'))
        self.resize(560, 340)

        layout = QVBoxLayout(self)
        self.error_hint = ErrorStateLabel('')
        self.error_hint.setVisible(False)
        layout.addWidget(self.error_hint)
        layout.addWidget(QLabel(i18n.t('impexp.total').format(
            rows=len(rows), cols=len(columns))))

        fmt_row = QHBoxLayout()
        fmt_row.addWidget(QLabel(i18n.t('impexp.format')))
        self.fmt_combo = QComboBox()
        self.fmt_combo.addItem("CSV", 'csv')
        self.fmt_combo.addItem("Excel (XLSX)", 'xlsx')
        self.fmt_combo.addItem(i18n.t('impexp.json_array'), 'json')
        self.fmt_combo.addItem("SQL INSERT", 'sql_insert')
        self.fmt_combo.currentIndexChanged.connect(self._on_format_changed)
        fmt_row.addWidget(self.fmt_combo)
        fmt_row.addStretch()
        layout.addLayout(fmt_row)

        row = QHBoxLayout()
        row.addWidget(QLabel(i18n.t('impexp.save_to')))
        self.path_edit = QLineEdit(default_name)
        row.addWidget(self.path_edit)
        browse_btn = QPushButton(i18n.t('impexp.browse'))
        browse_btn.clicked.connect(self._browse)
        row.addWidget(browse_btn)
        layout.addLayout(row)

        self.with_header = QCheckBox(i18n.t('impexp.include_header'))
        self.with_header.setChecked(True)
        layout.addWidget(self.with_header)

        self.null_as_empty = QCheckBox(i18n.t('impexp.null_empty'))
        self.null_as_empty.setChecked(True)
        layout.addWidget(self.null_as_empty)

        layout.addStretch()

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText(
            i18n.t('impexp.export'))
        buttons.button(QDialogButtonBox.Cancel).setText(
            i18n.t('impexp.cancel'))
        buttons.accepted.connect(self._do_export)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def export_format(self) -> str:
        return self.fmt_combo.currentData() or 'csv'

    def _on_format_changed(self, _index):
        fmt = self.export_format()
        path = self.path_edit.text().strip()
        ext = {'xlsx': '.xlsx', 'json': '.json',
               'sql_insert': '.sql'}.get(fmt, '.csv')
        if path:
            base = os.path.splitext(path)[0]
            self.path_edit.setText(base + ext)

    def _browse(self):
        fmt = self.export_format()
        filters = {
            'xlsx': ("保存 Excel", "Excel 文件 (*.xlsx)"),
            'json': ("保存 JSON", "JSON 文件 (*.json)"),
            'sql_insert': ("保存 SQL", "SQL 文件 (*.sql)"),
        }
        title, filt = filters.get(fmt, ("保存 CSV", "CSV 文件 (*.csv)"))
        path, _ = QFileDialog.getSaveFileName(
            self, title, self.path_edit.text(), filt)
        if path:
            self.path_edit.setText(path)

    def _do_export(self):
        path = self.path_edit.text().strip()
        if not path:
            self._show_error(i18n.t('impexp.need_save_path'))
            return
        if self._worker is not None:
            return
        fmt = self.export_format()
        want_ext = {'xlsx': '.xlsx', 'json': '.json',
                    'sql_insert': '.sql'}.get(fmt, '.csv')
        if not path.lower().endswith(want_ext):
            path += want_ext
            self.path_edit.setText(path)

        self._progress = QProgressDialog("导出中...", "取消", 0,
                                         max(1, len(self.rows)), self)
        self._progress.setWindowModality(Qt.WindowModal)
        self._progress.setMinimumDuration(0)
        self._progress.setValue(0)

        worker = ExportWorker(
            path, self.columns, self.rows, fmt=fmt,
            with_header=self.with_header.isChecked(),
            null_as_empty=self.null_as_empty.isChecked(),
            batch_size=DEFAULT_BATCH_SIZE,
            table_name=self.table_name)
        self._worker = worker
        self._signals = worker.signals
        worker.signals.progress.connect(self._on_export_progress)
        worker.signals.finished.connect(self._on_export_finished)
        worker.signals.failed.connect(self._on_export_failed)
        self._progress.canceled.connect(worker.cancel)
        self._pool.start(worker)

    def _show_error(self, text: str):
        self.error_hint.setText(str(text or ''))
        self.error_hint.setAccessibleName(
            str(text or '') or i18n.t('msg.unknown_error'))
        self.error_hint.setVisible(True)

    def _clear_error(self):
        self.error_hint.setVisible(False)

    def _on_export_progress(self, done, total):
        if self._progress is not None:
            self._progress.setMaximum(int(total) or 1)
            self._progress.setValue(int(done))

    def _on_export_finished(self, result):
        self._close_progress()
        self._worker = None
        result = dict(result or {})
        if result.get('cancelled'):
            QMessageBox.information(
                self, i18n.t('impexp.export_cancelled_title'),
                i18n.t('impexp.export_cancelled_body').format(
                    path=result.get('path')))
            return
        QMessageBox.information(
            self, i18n.t('msg.title.success'),
            i18n.t('impexp.export_rows_done').format(
                n=result.get('written', 0), path=result.get('path')))
        self.accept()

    def _on_export_failed(self, error):
        self._close_progress()
        self._worker = None
        self._show_error(
            i18n.t('impexp.export_failed_body').format(error=error))

    def _close_progress(self):
        if self._progress is not None:
            try:
                self._progress.close()
            except Exception:
                pass
            self._progress = None
