"""动态 QMessageBox 中文正文 ratchet。

静态控件已由 check_ui_i18n.py 归零；这里统计“运行时才会弹出的
QMessageBox.information/warning/critical/question 调用中仍含 CJK 的调用数”。
基线只允许下降，不能新增。

    python scripts/check_dynamic_messages.py
    python scripts/check_dynamic_messages.py --report
    python scripts/check_dynamic_messages.py --update
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / 'lightdb_studio' / 'ui'
BASELINE = ROOT / 'scripts' / 'dynamic_messages_baseline.json'
CJK = re.compile(r'[\u4e00-\u9fff]')
METHODS = {'information', 'warning', 'critical', 'question'}


def scan(root: Path = ROOT) -> dict:
    files = {}
    for path in sorted((root / 'lightdb_studio' / 'ui').glob('*.py')):
        src = path.read_text(encoding='utf-8-sig', errors='replace')
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        count = 0
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, 'attr', None)
            if name not in METHODS:
                continue
            segment = ast.get_source_segment(src, node) or ''
            # logging.getLogger(...).warning 不是 UI 弹窗
            if 'logging.' in segment or '.getLogger(' in segment:
                continue
            if CJK.search(segment):
                count += 1
        if count:
            files[path.name] = count
    return {'total': sum(files.values()), 'files': files}


def compare(current: dict, baseline: dict) -> list[str]:
    errors = []
    if current['total'] > baseline.get('total', 0):
        errors.append(
            f"dynamic Chinese messages increased: {current['total']} > "
            f"{baseline.get('total')}")
    for name, n in current['files'].items():
        allowed = (baseline.get('files') or {}).get(name, 0)
        if n > allowed:
            errors.append(f'{name}: {n} > baseline {allowed}')
    return errors


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--update', action='store_true')
    ap.add_argument('--report', action='store_true')
    args = ap.parse_args(argv)
    current = scan()
    if args.update:
        BASELINE.write_text(
            json.dumps(current, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8')
        print(f'[dynamic-msg] baseline updated: {current["total"]}')
        return 0
    if args.report:
        for name, n in sorted(current['files'].items(),
                              key=lambda kv: -kv[1]):
            print(f'{n:>4}  {name}')
    if not BASELINE.exists():
        print(f'[dynamic-msg] missing {BASELINE}', file=sys.stderr)
        return 2
    baseline = json.loads(BASELINE.read_text(encoding='utf-8'))
    errors = compare(current, baseline)
    for err in errors:
        print(f'[dynamic-msg] ERROR: {err}', file=sys.stderr)
    if errors:
        return 1
    print(f'[dynamic-msg] OK: {current["total"]} calls '
          f'(baseline {baseline.get("total")})')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
