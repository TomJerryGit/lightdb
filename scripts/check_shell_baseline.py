"""Verify the v4.4.0 shell screenshot baseline manifest and PNG bytes."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.check_screenshot_baseline import (  # noqa: E402
    build_manifest, pixel_compare, verify,
)

SHELL_DIR = ROOT / 'docs' / 'screenshots' / 'shell'
SHELL_MANIFEST = SHELL_DIR / 'manifest.json'
SHELL_EXPECTED = (
    'main_window_light_100', 'main_window_light_125',
    'main_window_light_150', 'main_window_dark_100',
    'command_palette_light_100', 'command_palette_dark_100',
)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--update', action='store_true')
    ap.add_argument('--pixel', action='store_true')
    ap.add_argument('--shots', default=str(SHELL_DIR))
    ap.add_argument('--manifest', default=str(SHELL_MANIFEST))
    ap.add_argument('--max-diff-ratio', type=float, default=0.005)
    args = ap.parse_args(argv)
    shots = Path(args.shots)
    manifest = Path(args.manifest)
    if args.update:
        payload = build_manifest(
            shots, SHELL_EXPECTED, schema='lightdb-shell-screenshots/1')
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8')
        print(f'[shell-baseline] updated {manifest} '
              f'({len(payload["files"])})')
        return 0
    if args.pixel:
        result = pixel_compare(
            baseline=SHELL_DIR, shots=shots,
            max_diff_ratio=args.max_diff_ratio,
            expected=SHELL_EXPECTED)
    else:
        result = verify(shots, manifest, SHELL_EXPECTED)
    for err in result['errors']:
        print(f'[shell-baseline] ERROR: {err}', file=sys.stderr)
    if result['ok']:
        print(f'[shell-baseline] OK: {len(SHELL_EXPECTED)} shell baselines')
        return 0
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
