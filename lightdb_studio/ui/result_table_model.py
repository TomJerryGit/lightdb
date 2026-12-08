"""结果表格的数据模型与纯函数（从 result_table.py 拆出）。

包含：错误分类、类型化排序 key、列宽持久化、ResultTableModel。
不依赖 QWidget；便于单测与后续复用。
"""
import datetime as _dt
import json
import os
import re
from pathlib import Path

from PySide6.QtCore import Qt, QAbstractTableModel, QModelIndex
from PySide6.QtGui import QColor

from ..utils.i18n import i18n


_CODE_RE = re.compile(r'错误码\s*[:：]\s*(\d+)')
_STATE_RE = re.compile(r'SQLSTATE\s*[:：]\s*([0-9A-Za-z]{5})')
_NUM_RE = re.compile(r'^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$')
_DATE_RE = re.compile(
    r'^(\d{4})[-/](\d{1,2})[-/](\d{1,2})'
    r'(?:[ T](\d{1,2}):(\d{2})(?::(\d{2})(?:\.(\d{1,6}))?)?)?$')
NULL_SENTINEL = object()
ERROR_CATEGORIES = {
    'query': ('查询错误', '#f48771'),
    'connection': ('连接错误', '#d7ba7d'),
    'permission': ('权限错误', '#f14c4c'),
}
_PERMISSION_ERRNOS = {1044, 1045, 1142, 1143, 1227, 1370, 3118}
_CONNECTION_ERRNOS = {1040, 1129, 1130, 1203, 2002, 2003, 2005, 2006,
                      2013, 2026, 2055}

def parse_error_fields(text):
    """从错误文本里解析 (errno, sqlstate)；解析不到返回 None（不编造）。"""
    if not text:
        return None, None
    m = _CODE_RE.search(text)
    errno = int(m.group(1)) if m else None
    m2 = _STATE_RE.search(text)
    return errno, (m2.group(1) if m2 else None)

def classify_error(errno=None, sqlstate=None, text='') -> dict:
    """把查询/连接/权限错误粗分类（错误面板标签用）。

    返回 ``{'key', 'category', 'color'}``；无法判断时归为「查询错误」。
    仅用于 UI 提示与配色，不影响 SQL/错误码语义。
    """
    low = (text or '').lower()
    state = str(sqlstate or '').upper()
    if (errno in _PERMISSION_ERRNOS
            or 'access denied' in low or 'permission denied' in low
            or '权限' in (text or '') or 'denied' in low
            or state in ('42000', '28000') and 'denied' in low):
        key = 'permission'
    elif (errno in _CONNECTION_ERRNOS
          or state.startswith('08')
          or any(k in low for k in (
              'connect', 'refused', 'lost connection', 'timed out',
              'timeout', 'connection', 'server has gone away',
              'no route to host', 'unknown host'))
          or any(k in (text or '') for k in (
              '连接被拒绝', '连接失败', '连接超时', '无法连接', '断开'))):
        key = 'connection'
    else:
        key = 'query'
    label, color = ERROR_CATEGORIES[key]
    return {'key': key, 'category': label, 'color': color}

def _parse_datetime(text):
    """把日期/时间文本解析成 datetime；不是日期文本返回 None。"""
    if not text:
        return None
    m = _DATE_RE.match(text.strip())
    if not m:
        return None
    year, mon, day, hh, mm, ss, frac = m.groups()
    try:
        micro = int((frac or '0').ljust(6, '0')[:6])
        return _dt.datetime(int(year), int(mon), int(day),
                            int(hh or 0), int(mm or 0), int(ss or 0), micro)
    except ValueError:
        return None

def typed_sort_key(value, text=None):
    """返回可比较的排序 key：``(kind_rank, key)``。

    kind_rank：0=数值，1=日期时间，2=普通文本，3=未知/二进制。
    NULL 不在这里处理（由调用方固定排到最后）。
    """
    if isinstance(value, bool):
        return (0, float(value))
    if isinstance(value, (int, float)):
        return (0, float(value))
    if isinstance(value, _dt.datetime):
        return (1, value.timestamp())
    if isinstance(value, _dt.date):
        return (1, _dt.datetime(value.year, value.month,
                                value.day).timestamp())
    s = text if text is not None else ('' if value is None else str(value))
    dt = _parse_datetime(s)
    if dt is not None:
        return (1, dt.timestamp())
    s2 = s.strip()
    if _NUM_RE.match(s2):
        try:
            return (0, float(s2))
        except ValueError:
            pass
    return (2, s2.casefold())

def column_widths_path():
    return Path(os.environ.get('LIGHTDB_STUDIO_LAYOUT_DIR') or
                (Path.home() / '.lightdb_studio')) / 'result_column_widths.json'

def load_column_widths():
    try:
        p = column_widths_path()
        if not p.exists():
            return {}
        raw = json.loads(p.read_text(encoding='utf-8'))
        return {str(k): int(v) for k, v in raw.items()
                if isinstance(v, (int, float)) and 20 <= int(v) <= 1200}
    except Exception:
        return {}

def save_column_widths(mapping):
    try:
        p = column_widths_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix('.tmp')
        tmp.write_text(json.dumps(mapping, ensure_ascii=False, indent=2),
                       encoding='utf-8')
        tmp.replace(p)
        return True
    except Exception:
        return False

class ResultTableModel(QAbstractTableModel):
    """G3：承载全量结果（10 万行也不构建 QTableWidgetItem）。

    - 原始行只存 Python 值；视图只请求可见单元格（Qt 虚拟化）；
    - 排序（类型化 + NULL 最后）、文本过滤、列值筛选都在模型内部完成；
    - 列可见性由 QTableView.setColumnHidden 处理；
    - `append_rows` 只扩展 rows，不重排已有数据。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._columns = []
        self._rows = []
        self._visible = []
        self._sort_column = -1
        self._sort_order = Qt.AscendingOrder
        self._filter_text = ''
        self._filter_column = -1
        self._filter_case = False
        self._value_filters = {}

    # ---------- 数据 ----------

    def set_data(self, columns, rows):
        self.beginResetModel()
        self._columns = [str(c) for c in columns or []]
        self._rows = [list(r) for r in rows or []]
        self._sort_column = -1
        self._filter_text = ''
        self._filter_column = -1
        self._filter_case = False
        self._value_filters = {}
        self._visible = list(range(len(self._rows)))
        self.endResetModel()

    def append_rows(self, rows):
        rows = [list(r) for r in rows or []]
        if not rows:
            return 0
        start = len(self._rows)
        self.beginInsertRows(QModelIndex(), start, start + len(rows) - 1)
        self._rows.extend(rows)
        self.endInsertRows()
        self._recompute()
        return len(rows)

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0
        return len(self._visible)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._columns)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        raw_row = self._visible[index.row()]
        col = index.column()
        row = self._rows[raw_row]
        value = row[col] if col < len(row) else None
        if role == Qt.DisplayRole:
            if value is None:
                return 'NULL'
            if isinstance(value, bytes):
                return f'<binary {len(value)} bytes>'
            return str(value)
        if role == Qt.UserRole:
            return value
        if role == Qt.ForegroundRole:
            if value is None:
                return QColor('#808080')
            return None
        if role == Qt.TextAlignmentRole:
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return int(Qt.AlignRight | Qt.AlignVCenter)
            return int(Qt.AlignLeft | Qt.AlignVCenter)
        return None

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Horizontal:
            return self._columns[section] if 0 <= section < len(
                self._columns) else None
        return section + 1

    # ---------- 原始值/辅助 ----------

    def raw_value(self, view_row, col):
        if not (0 <= view_row < len(self._visible)):
            return None
        raw_row = self._visible[view_row]
        row = self._rows[raw_row]
        return row[col] if 0 <= col < len(row) else None

    def raw_row(self, view_row):
        if not (0 <= view_row < len(self._visible)):
            return []
        return self._rows[self._visible[view_row]]

    def column_name(self, col):
        return self._columns[col] if 0 <= col < len(self._columns) else ''

    def visible_count(self):
        return len(self._visible)

    # ---------- 排序 ----------

    def sort(self, column, order=Qt.AscendingOrder):
        if not (0 <= column < len(self._columns)) or len(self._rows) <= 1:
            return 0
        self._sort_column = column
        self._sort_order = order
        self._recompute()
        return self.visible_count()

    def clear_sort(self):
        self._sort_column = -1
        self._sort_order = Qt.AscendingOrder
        self._recompute()

    def _recompute(self):
        self.beginResetModel()
        indices = list(range(len(self._rows)))
        text = self._filter_text
        if text.strip():
            needle = text if self._filter_case else text.casefold()
            col = self._filter_column
            cols = [col] if col >= 0 else range(len(self._columns))
            keep = []
            for i in indices:
                row = self._rows[i]
                hit = False
                for c in cols:
                    if c >= len(row):
                        continue
                    cell = row[c]
                    s = '' if cell is None else str(cell)
                    if not self._filter_case:
                        s = s.casefold()
                    if needle in s:
                        hit = True
                        break
                if hit:
                    keep.append(i)
            indices = keep
        if self._value_filters:
            keep = []
            for i in indices:
                row = self._rows[i]
                ok = True
                for col, values in self._value_filters.items():
                    cell = row[col] if col < len(row) else None
                    text_cell = 'NULL' if cell is None else str(cell)
                    if text_cell not in values:
                        ok = False
                        break
                if ok:
                    keep.append(i)
            indices = keep
        if self._sort_column >= 0:
            col = self._sort_column
            nulls, valid = [], []
            for i in indices:
                row = self._rows[i]
                val = row[col] if col < len(row) else None
                (nulls if val is None else valid).append(i)

            def _key(i):
                row = self._rows[i]
                val = row[col] if col < len(row) else None
                return typed_sort_key(val, 'NULL' if val is None else str(val))

            reverse = (self._sort_order == Qt.DescendingOrder)
            try:
                valid.sort(key=_key, reverse=reverse)
            except TypeError:
                valid.sort(key=lambda i: str(
                    self._rows[i][col] if col < len(self._rows[i]) else '')
                    .casefold(), reverse=reverse)
            indices = valid + nulls
        self._visible = indices
        self.endResetModel()

    # ---------- 过滤 ----------

    def set_filter(self, text='', column=-1, case=False):
        self._filter_text = str(text or '')
        self._filter_column = int(column)
        self._filter_case = bool(case)
        self._recompute()
        return self.visible_count()

    def set_value_filters(self, filters):
        self._value_filters = {int(k): {str(x) for x in v}
                               for k, v in (filters or {}).items() if v}
        self._recompute()
        return self.visible_count()

    def distinct_values(self, col, limit=100):
        seen, out = set(), []
        for row in self._rows:
            value = row[col] if col < len(row) else None
            text = 'NULL' if value is None else str(value)
            if text not in seen:
                seen.add(text)
                out.append(text)
        out.sort(key=str.casefold)
        return out[:max(1, int(limit))]

    def statistics(self, col):
        values, nulls = [], 0
        for row in self._rows:
            raw = row[col] if col < len(row) else None
            if raw is None:
                nulls += 1
            else:
                values.append(raw)
        numeric = []
        for v in values:
            if isinstance(v, bool):
                numeric.append(int(v))
            elif isinstance(v, (int, float)):
                numeric.append(float(v))
            elif isinstance(v, str) and _NUM_RE.match(v.strip()):
                try:
                    numeric.append(float(v.strip()))
                except ValueError:
                    pass
        stats = {'column': self.column_name(col), 'count': len(self._rows),
                 'non_null': len(values), 'nulls': nulls,
                 'unique': len({self._raw_key(v) for v in values}),
                 'numeric_count': len(numeric), 'min': None, 'max': None,
                 'sum': None, 'avg': None,
                 'based_on': i18n.t('result.stats.based_on')}
        if numeric:
            stats['min'] = min(numeric)
            stats['max'] = max(numeric)
            stats['sum'] = sum(numeric)
            stats['avg'] = sum(numeric) / len(numeric)
        return stats

    @staticmethod
    def _raw_key(value):
        try:
            hash(value)
            return ('v', value)
        except TypeError:
            return ('r', repr(value))
