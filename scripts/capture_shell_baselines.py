"""Capture the v4.4.0 shell screenshot baseline (light/dark, 100/125/150%).

Each capture runs in its own process so QT_SCALE_FACTOR is applied before
QApplication starts.  Output goes to docs/screenshots/shell by default.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'gui_screenshot.py'
OUT = ROOT / 'docs' / 'screenshots' / 'shell'

CASES = (
    ('main_window_light_100', ('--theme', 'navicat', '--workspace',
                               '--lang', 'zh_CN')),
    ('main_window_light_125', ('--theme', 'navicat', '--workspace',
                               '--lang', 'zh_CN', '--scale', '1.25')),
    ('main_window_light_150', ('--theme', 'navicat', '--workspace',
                               '--lang', 'zh_CN', '--scale', '1.5')),
    ('main_window_dark_100', ('--theme', 'dark', '--workspace',
                              '--lang', 'zh_CN')),
    ('command_palette_light_100', ('--theme', 'navicat', '--workspace',
                                   '--palette', '--lang', 'zh_CN')),
    ('command_palette_dark_100', ('--theme', 'dark', '--workspace',
                                  '--palette', '--lang', 'zh_CN')),
)


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=str(OUT))
    args = ap.parse_args(argv)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({
        'QT_QPA_PLATFORM': 'offscreen',
        'PYTHONUTF8': '1',
        'PYTHONDONTWRITEBYTECODE': '1',
    })
    results = []
    for name, extra in CASES:
        out = out_dir / f'{name}.png'
        cmd = [sys.executable, str(SCRIPT), *extra, '--out', str(out)]
        completed = subprocess.run(
            cmd, cwd=str(ROOT), env=env, capture_output=True, text=True,
            encoding='utf-8', errors='replace', timeout=180)
        if completed.returncode != 0:
            print(completed.stdout[-1000:], file=sys.stderr)
            print(completed.stderr[-2000:], file=sys.stderr)
            print(f'[shell-baseline] FAILED {name}', file=sys.stderr)
            return 1
        lines = [line for line in completed.stdout.splitlines()
                 if line.strip().startswith('{')]
        metrics = json.loads(lines[-1]) if lines else {}
        results.append({'name': name, 'out': str(out), **metrics})
        print(f'[shell-baseline] {name}: {out}')
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
