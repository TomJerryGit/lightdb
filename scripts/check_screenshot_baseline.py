"""英文 PNG 截图基线完整性检查（P1）。

不比较像素内容（offscreen 渲染随 Qt/字体版本变化），而是：
* 11 张关键界面必须存在；
* PNG 尺寸、字节数、SHA256 与 manifest 一致；
* 有人改图但忘记更新 manifest 时 CI 失败。

更新基线：
    python scripts/capture_english_screens.py
    python scripts/check_screenshot_baseline.py --update
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / 'docs' / 'screenshots' / 'english'
MANIFEST = SHOTS / 'manifest.json'
EXPECTED = (
    'main_window', 'connection', 'table_designer', 'settings', 'snapshot',
    'ai_sql', 'toolbox', 'query_builder', 'chart', 'audit', 'health',
)


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()[:24]
    if data[:8] != b'\x89PNG\r\n\x1a\n' or data[12:16] != b'IHDR':
        raise ValueError(f'not a PNG: {path}')
    return struct.unpack('>II', data[16:24])


def build_manifest(shots: Path = SHOTS) -> dict:
    files = {}
    for name in EXPECTED:
        p = shots / f'{name}.png'
        if not p.exists():
            raise FileNotFoundError(p)
        w, h = png_size(p)
        data = p.read_bytes()
        files[name] = {
            'sha256': hashlib.sha256(data).hexdigest(),
            'width': w,
            'height': h,
            'bytes': len(data),
        }
    return {'schema': 'lightdb-en-screenshots/1', 'files': files}


def verify(shots: Path = SHOTS, manifest_path: Path = MANIFEST) -> dict:
    errors = []
    if not manifest_path.exists():
        return {'ok': False, 'errors': [f'missing {manifest_path}']}
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    files = manifest.get('files') or {}
    expected_names = set(EXPECTED)
    for name in EXPECTED:
        p = shots / f'{name}.png'
        if not p.exists():
            errors.append(f'missing {p.name}')
            continue
        item = files.get(name)
        if not item:
            errors.append(f'{name}: not in manifest')
            continue
        w, h = png_size(p)
        data = p.read_bytes()
        if (w, h) != (item.get('width'), item.get('height')):
            errors.append(f'{name}: size {w}x{h} != '
                          f"{item.get('width')}x{item.get('height')}")
        if hashlib.sha256(data).hexdigest() != item.get('sha256'):
            errors.append(f'{name}: sha256 changed')
    extra = set(files) - expected_names
    if extra:
        errors.append('manifest has unknown entries: '
                      + ', '.join(sorted(extra)))
    return {'ok': not errors, 'errors': errors}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--update', action='store_true')
    ap.add_argument('--shots', default=str(SHOTS))
    ap.add_argument('--manifest', default=str(MANIFEST))
    args = ap.parse_args(argv)
    shots = Path(args.shots)
    manifest = Path(args.manifest)
    if args.update:
        payload = build_manifest(shots)
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8')
        print(f'[screenshots] updated {manifest} ({len(payload["files"])})')
        return 0
    result = verify(shots, manifest)
    for err in result['errors']:
        print(f'[screenshots] ERROR: {err}', file=sys.stderr)
    if result['ok']:
        print(f'[screenshots] OK: {len(EXPECTED)} English baselines')
        return 0
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
