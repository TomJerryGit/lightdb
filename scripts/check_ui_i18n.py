"""UI 中文文案 ratchet 门禁。

只统计 *用户可见控件参数* 里的中文字符串字面量（AST，不含注释/docstring），
与 `scripts/ui_i18n_baseline.json` 比较：某个文件的中文文案数只允许减少，
不允许增加。新增界面请使用 `i18n.t(...)`，不要让中文重新堆积。

用法：
  python scripts/check_ui_i18n.py            # CI / 本地检查
  python scripts/check_ui_i18n.py --update   # 明确降低基线时更新
  python scripts/check_ui_i18n.py --report   # 查看明细
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

CJK = re.compile(r'[\u4e00-\u9fff]')
ROOT = Path(__file__).resolve().parents[1]
UI_DIR = ROOT / 'lightdb_studio' / 'ui'
BASELINE = ROOT / 'scripts' / 'ui_i18n_baseline.json'

# 用户可见控件/方法的调用名
VISIBLE_CALLS = {
    'QAction', 'QPushButton', 'QLabel', 'QCheckBox', 'QGroupBox',
    'QRadioButton', 'QMessageBox', 'QTabWidget', 'QTableWidget',
    'QListWidget', 'QComboBox', 'QLineEdit', 'QSpinBox',
    'setText', 'setPlaceholderText', 'setWindowTitle', 'setToolTip',
    'setTitle', 'setSubTitle', 'setTabText', 'setHorizontalHeaderLabels',
    'setVerticalHeaderLabels', 'setSuffix', 'setPrefix', 'setLabelText',
    'setAccessibleName', 'addTab', 'addRow', 'addItem', 'addItems',
    'setStatusTip', 'setWhatsThis',
}

# setText 等控件方法；QMessageBox 的标题/正文都算
SKIP_FILES = {'ui_i18n.py'}


def _call_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ''


def _strings_in(node: ast.AST):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        if CJK.search(node.value):
            yield node.value
    elif isinstance(node, ast.JoinedStr):
        for value in node.values:
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                if CJK.search(value.value):
                    yield value.value
    elif isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        for elt in node.elts:
            yield from _strings_in(elt)


def count_file(path: Path) -> int:
    try:
        tree = ast.parse(path.read_text(encoding='utf-8'))
    except (OSError, SyntaxError):
        return 0
    count = 0
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = _call_name(node.func)
        if name not in VISIBLE_CALLS:
            continue
        # addRow(label, widget) 只统计标签；其它调用统计所有字符串参数
        args = node.args
        if name == 'addRow':
            args = args[:1]
        for arg in args:
            count += len(list(_strings_in(arg)))
        for kw in node.keywords:
            count += len(list(_strings_in(kw.value)))
    return count


def collect() -> dict:
    files, total = {}, 0
    for path in sorted(UI_DIR.rglob('*.py')):
        if path.name in SKIP_FILES:
            continue
        n = count_file(path)
        if n:
            rel = str(path.relative_to(ROOT)).replace('\\', '/')
            files[rel] = n
            total += n
    return {'version': 1, 'total': total, 'files': files}


def load_baseline() -> dict:
    if not BASELINE.exists():
        return {'version': 1, 'total': 0, 'files': {}}
    try:
        return json.loads(BASELINE.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return {'version': 1, 'total': 0, 'files': {}}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--update', action='store_true')
    parser.add_argument('--report', action='store_true')
    args = parser.parse_args()

    current = collect()
    baseline = load_baseline()

    if args.report:
        for rel, n in sorted(current['files'].items(),
                            key=lambda kv: (-kv[1], kv[0])):
            old = baseline.get('files', {}).get(rel)
            flag = 'NEW' if old is None else (f'{old}->{n}' if n != old else '')
            print(f'{n:4d}  {rel:48s} {flag}')
        print(f'total: {current["total"]} (baseline {baseline.get("total", 0)})')

    if args.update:
        payload = {
            'version': 1,
            'total': current['total'],
            'files': current['files'],
        }
        BASELINE.parent.mkdir(parents=True, exist_ok=True)
        BASELINE.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8')
        print(f'[ui-i18n] baseline updated: {current["total"]}')
        return 0

    failures = []
    for rel, n in current['files'].items():
        old = baseline.get('files', {}).get(rel, 0)
        if n > old:
            failures.append((rel, old, n))
    if current['total'] > baseline.get('total', 0):
        failures.append(('<total>', baseline.get('total', 0),
                         current['total']))

    if failures:
        print('[ui-i18n] 检测到新增硬编码中文 UI 文案：', file=sys.stderr)
        for rel, old, new in failures:
            print(f'  {rel}: {old} -> {new}', file=sys.stderr)
        print('[ui-i18n] 请改用 i18n.t(key)，或在明确降低基线后运行 '
              '--update。', file=sys.stderr)
        return 1

    print(f'[ui-i18n] OK: {current["total"]} 条硬编码 UI 中文 '
          f'(baseline {baseline.get("total", 0)})')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
