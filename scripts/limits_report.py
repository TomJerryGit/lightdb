"""按 docs/LIMITS.md 的口径生成可复跑的性能/并发报告。

默认 smoke 档（约几秒）用于 CI/自检；standard/full 档才接近文档口径：

    python scripts/limits_report.py --profile smoke
    python scripts/limits_report.py --profile standard --out _analysis_tmp/limits.json
    python scripts/limits_report.py --profile full --out _analysis_tmp/limits_full.json

报告明确区分：
* 实测值（来自 benchmarks.competitive_harness）
* docs/LIMITS.md 的承诺上限/下限
* 未覆盖项（20 GB / 1000 万行 / 10 并发写需要单独长跑）
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PROFILES = {
    # profile: (suite, scale, note)
    'smoke': ('quick', 0.02, 'CI 自检；数据量远小于 LIMITS'),
    'standard': ('quick', 1.0, 'quick 全量；5,000 行级'),
    'full': ('full', 1.0, 'full 套件；接近文档口径，耗时较长'),
}

CASE_KEYS = (
    'insert_rowwise', 'insert_batch', 'point_inproc',
    'range_scan', 'aggregate', 'pagination',
    'concurrency_point_8', 'concurrency_errors',
)


def build_plan(profile: str) -> dict:
    if profile not in PROFILES:
        raise ValueError(f'unknown profile: {profile}')
    suite, scale, note = PROFILES[profile]
    return {
        'profile': profile,
        'suite': suite,
        'scale': scale,
        'note': note,
        'command': [sys.executable, '-m', 'benchmarks.competitive_harness',
                    '--suite', suite, '--scale', str(scale),
                    '--json-only'],
    }


def summarize_payload(payload: dict) -> dict:
    cases = payload.get('cases') or {}
    metrics = {}
    for name in CASE_KEYS:
        item = cases.get(name) or {}
        metrics[name] = {
            'median': item.get('median'),
            'unit': item.get('unit'),
            'n': item.get('n'),
        }
    return {
        'profile': payload.get('profile') or payload.get('suite'),
        'suite': payload.get('suite'),
        'scale': payload.get('scale'),
        'generated_at': payload.get('generated_at'),
        'git_rev': payload.get('git_rev'),
        'python_version': payload.get('python_version'),
        'lightdb_version': payload.get('lightdb_version'),
        'total_wall_s': payload.get('total_wall_s'),
        'gate': payload.get('gate'),
        'metrics': metrics,
    }


def render_markdown(summary: dict) -> str:
    lines = [
        '# LightDB LIMITS 验证报告',
        '',
        f"- profile: `{summary.get('profile')}`",
        f"- suite: `{summary.get('suite')}` / scale `{summary.get('scale')}`",
        f"- generated: `{summary.get('generated_at')}`",
        f"- git: `{summary.get('git_rev')}`",
        f"- wall: `{summary.get('total_wall_s')} s`",
        '',
        '| 指标 | median | 单位 |',
        '|---|---:|---|',
    ]
    for name, item in summary['metrics'].items():
        lines.append(f"| `{name}` | {item['median']} | {item['unit']} |")
    lines += [
        '',
        '## LIMITS 对照',
        '',
        f"- 本报告 profile = `{summary.get('profile')}`；"
        f"suite = `{summary.get('suite')}`，"
        '只覆盖当前数据规模，不自动外推。',
        '- 简单写入：文档口径 ≥200 行/秒；smoke 档仅证明路径可跑，',
        '  standard/full 才用于容量判断。',
        '- 并发写：文档口径 ≤10；`concurrency_errors` 必须为 0。',
        '- 20 GB / 1000 万行 / P99 需另跑长时容量测试，本报告不伪造。',
    ]
    gate = summary.get('gate')
    if gate:
        lines += ['', f"- gate passed: `{gate.get('passed')}`"]
    return '\n'.join(lines) + '\n'


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='LightDB LIMITS 报告')
    ap.add_argument('--profile', choices=sorted(PROFILES), default='smoke')
    ap.add_argument('--out', default='_analysis_tmp/limits_report.json')
    ap.add_argument('--md', default='')
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args(argv)
    plan = build_plan(args.profile)
    print(f"[limits] profile={args.profile} suite={plan['suite']} "
          f"scale={plan['scale']} ({plan['note']})", file=sys.stderr)
    if args.dry_run:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 0

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, 'PYTHONPATH': str(ROOT), 'PYTHONUTF8': '1',
           'PYTHONIOENCODING': 'utf-8'}
    cmd = list(plan['command']) + ['--out', str(out)]
    proc = subprocess.run(cmd, cwd=str(ROOT), env=env, text=True,
                          capture_output=True, encoding='utf-8',
                          errors='replace')
    if proc.returncode not in (0, 1):
        sys.stderr.write(proc.stderr[-4000:])
        return proc.returncode or 2
    if not out.exists():
        sys.stderr.write(proc.stderr[-4000:])
        return 2
    payload = json.loads(out.read_text(encoding='utf-8'))
    payload.setdefault('profile', args.profile)
    summary = summarize_payload(payload)
    if args.md:
        md = Path(args.md)
        md.parent.mkdir(parents=True, exist_ok=True)
        md.write_text(render_markdown(summary), encoding='utf-8')
        print(f'[limits] markdown: {md}', file=sys.stderr)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
