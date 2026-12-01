"""CI 测试门禁：以 JUnit XML 的事实为准判定失败。

历史（2026-10-22）：GitHub Actions 的 `Full test suite` 步骤出现
`1313 passed / 0 failed` 却 `Process completed with exit code 1` 的异常，
本脚本让 CI 以 **pytest 自己写出的 junit 结果**作为门禁依据。

2026-12-01 审计 P1（门禁可被 0 用例蒙混）：原实现只统计 failure/error，
不校验用例总数，也不限制 skip 比例 —— 0 条用例、收集期漏掉整个文件、
Qt 损坏导致 418 条 GUI 用例"整文件消失"时，门禁全部照样通过。
现在增加：

* ``--min-tests``：用例总数下限（默认 0 = 不检查，CI 传显式值）；
* ``--max-skip-ratio``：允许的 skip 比例上限（默认 1.0 = 不检查）；
* 文件缺失/解析失败一律 exit 1（保持原行为）。

用法：
    python scripts/check_junit.py pytest-results.xml
    python scripts/check_junit.py pytest-results.xml --min-tests 1900 --max-skip-ratio 0.08
"""
from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def _parse_args(argv):
    ap = argparse.ArgumentParser(description='JUnit 测试门禁')
    ap.add_argument('path', nargs='?', default='pytest-results.xml',
                    help='JUnit XML 路径（默认 pytest-results.xml）')
    ap.add_argument('--min-tests', type=int, default=0,
                    help='用例总数下限；低于该值判定失败（0 = 不检查）')
    ap.add_argument('--max-skip-ratio', type=float, default=1.0,
                    help='skip 比例上限（0.08 = 8%%）；超过判定失败')
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = _parse_args(argv if argv is not None else sys.argv[1:])
    path = Path(args.path)
    if not path.exists():
        print(f'[junit-gate] {path} 不存在：pytest 可能在收集/写盘阶段失败')
        return 1
    try:
        root = ET.parse(path).getroot()
    except Exception as exc:                      # noqa: BLE001
        print(f'[junit-gate] 解析 {path} 失败: {exc}')
        return 1

    total = failed = errors = skipped = 0
    failed_cases = []
    for case in root.iter('testcase'):
        total += 1
        if case.find('skipped') is not None:
            skipped += 1
        if case.find('failure') is not None:
            failed += 1
        if case.find('error') is not None:
            errors += 1
        if case.find('failure') is not None or case.find('error') is not None:
            cls = (case.get('classname') or '').strip()
            name = (case.get('name') or '').strip()
            failed_cases.append(f'{cls}::{name}' if cls else name)

    skip_ratio = (skipped / total) if total else 0.0
    print(f'[junit-gate] total={total} failed={failed} errors={errors} '
          f'skipped={skipped} skip_ratio={skip_ratio:.3f} '
          f'min_tests={args.min_tests} file={path}')

    if failed or errors:
        for name in failed_cases[:20]:
            print(f'::error::FAILED {name}')
        print(f'[junit-gate] 失败/错误 {failed + errors} 个，门禁失败')
        return 1

    # 用例数下限：防止"收集变少/整文件消失"被当成通过
    if total < args.min_tests:
        print(f'::error::[junit-gate] 用例数 {total} 低于下限 '
              f'{args.min_tests}（收集是否被跳过或截断？）')
        return 1

    # skip 比例：Qt 损坏等环境问题会整批 skip，必须显式失败而不是静默降覆盖
    if total and skip_ratio > args.max_skip_ratio:
        print(f'::error::[junit-gate] skip 比例 {skip_ratio:.1%} 超过上限 '
              f'{args.max_skip_ratio:.1%}（skipped={skipped}/{total}）')
        return 1

    print('[junit-gate] 0 failure / 0 error，用例数与 skip 比例在阈值内，门禁通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
