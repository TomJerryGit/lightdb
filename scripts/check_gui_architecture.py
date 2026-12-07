"""GUI 架构预算门禁（P1）。

约束：
* `main_window.py` 不得超过 4,500 行（拆分后当前约 4,232）；
* 任意单个 UI 文件不得超过 2,300 行（result_table 约 2,224）；
* 菜单/工具栏/状态栏构建不得重新塞回 MainWindow 本体。

这是"防止再长回去"的护栏，不评价代码质量。
"""
from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / 'lightdb_studio' / 'ui'
MAIN = UI / 'main_window.py'
MAIN_MAX_LINES = 4500
UI_FILE_MAX_LINES = 2300
DELEGATED = {'_build_menu', '_build_toolbar', '_build_statusbar'}
# 静态 UI 已完成 key 化；只允许状态栏/快捷键标签保留 translate_text 兜底。
FORBIDDEN_BRIDGE_CALLS = ('translate_widget_tree',)
BRIDGE_TEXT_MAX = 2


def _line_count(path: Path) -> int:
    return len(path.read_text(encoding='utf-8-sig', errors='replace')
               .splitlines())


def analyze(root: Path = ROOT) -> dict:
    ui = root / 'lightdb_studio' / 'ui'
    main = ui / 'main_window.py'
    errors = []
    if not main.exists():
        return {'ok': False, 'errors': [f'missing {main}'], 'files': []}
    main_lines = _line_count(main)
    if main_lines > MAIN_MAX_LINES:
        errors.append(
            f'main_window.py {main_lines} lines > {MAIN_MAX_LINES}')
    entry = {'path': 'lightdb_studio/ui/main_window.py',
             'lines': main_lines, 'budget': MAIN_MAX_LINES}
    files = [entry]
    for path in sorted(ui.glob('*.py')):
        if path.name == 'main_window.py':
            continue
        n = _line_count(path)
        files.append({'path': f'lightdb_studio/ui/{path.name}',
                      'lines': n, 'budget': UI_FILE_MAX_LINES})
        if n > UI_FILE_MAX_LINES:
            errors.append(f'{path.name} {n} lines > {UI_FILE_MAX_LINES}')
    # 拆分后的构建逻辑不得回流 MainWindow
    tree = ast.parse(main.read_text(encoding='utf-8-sig'))
    cls = next((n for n in tree.body
                if isinstance(n, ast.ClassDef) and n.name == 'MainWindow'),
               None)
    if cls is None:
        errors.append('MainWindow class not found')
    else:
        methods = {n.name for n in cls.body if isinstance(n, ast.FunctionDef)}
        duplicated = sorted(DELEGATED & methods)
        if duplicated:
            errors.append(
                'MainWindow redefines delegated builders: '
                + ', '.join(duplicated))
    # 静态控件不再整树扫描；只允许少量 translate_text 兜底
    bridge_text = 0
    for path in sorted(ui.glob('*.py')):
        text = path.read_text(encoding='utf-8-sig', errors='replace')
        for bad in FORBIDDEN_BRIDGE_CALLS:
            if bad in text:
                errors.append(f'{path.name}: forbidden runtime bridge {bad}')
        if 'translate_text' in text:
            bridge_text += 1
    if bridge_text > BRIDGE_TEXT_MAX:
        errors.append(f'translate_text used in {bridge_text} UI files '
                      f'> {BRIDGE_TEXT_MAX}')
    app = (root / 'lightdb_studio' / 'app.py').read_text(
        encoding='utf-8-sig', errors='replace')
    for bad in ('install_ui_translator', 'install_dynamic_translator'):
        if bad in app:
            errors.append(f'app.py: global translator {bad} must stay removed')
    return {'ok': not errors, 'errors': errors, 'files': files,
            'main_lines': main_lines, 'bridge_text_files': bridge_text}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=str(ROOT))
    args = ap.parse_args(argv)
    result = analyze(Path(args.root))
    for item in result['files']:
        print(f"{item['lines']:>5} / {item['budget']:<5} "
              f"{item['path']}")
    for err in result['errors']:
        print(f'[gui-arch] ERROR: {err}', file=sys.stderr)
    if result['ok']:
        print(f"[gui-arch] OK: main_window={result['main_lines']} lines "
              f"(budget {MAIN_MAX_LINES})")
        return 0
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
