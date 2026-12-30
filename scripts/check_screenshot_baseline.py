"""英文 PNG 截图基线检查（P1）。

两层：
1. 完整性：11 张图存在，尺寸/字节数/SHA256 与 manifest 一致；
2. 可选像素 diff：`--pixel` 时把当前截图与 baseline 逐像素比较，
   支持通道容差与最大差异像素比例，可输出 diff 图。

更新基线：
    python scripts/capture_english_screens.py
    python scripts/check_screenshot_baseline.py --update

像素比较：
    python scripts/capture_english_screens.py --out _analysis_tmp/shots
    python scripts/check_screenshot_baseline.py --pixel `
      --baseline docs/screenshots/english --shots _analysis_tmp/shots `
      --max-diff-ratio 0.005 --diff-dir _analysis_tmp/shot_diff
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


def build_manifest(shots: Path = SHOTS, expected=EXPECTED,
                   schema='lightdb-en-screenshots/1') -> dict:
    files = {}
    for name in expected:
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
    return {'schema': schema, 'files': files}


def verify(shots: Path = SHOTS, manifest_path: Path = MANIFEST,
           expected=EXPECTED) -> dict:
    errors = []
    if not manifest_path.exists():
        return {'ok': False, 'errors': [f'missing {manifest_path}']}
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    files = manifest.get('files') or {}
    expected_names = set(expected)
    for name in expected:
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


def _load_rgb(path: Path):
    from PySide6.QtGui import QImage
    img = QImage(str(path))
    if img.isNull():
        raise ValueError(f'cannot load PNG: {path}')
    return img.convertToFormat(QImage.Format_RGB32)


def pixel_diff(a_path: Path, b_path: Path, tolerance: int = 0,
               diff_path: Path = None) -> dict:
    """逐像素比较两张 PNG。

    tolerance: 每个 RGB 通道允许的绝对差（0 = 完全一致）。
    返回 {'ratio','diff_pixels','width','height','bbox','ok'}。
    """
    a = _load_rgb(a_path)
    b = _load_rgb(b_path)
    w, h = a.width(), a.height()
    if (w, h) != (b.width(), b.height()):
        return {'ratio': 1.0, 'diff_pixels': w * h, 'width': w,
                'height': h, 'bbox': [0, 0, max(w, b.width()),
                                      max(h, b.height())],
                'ok': False, 'error': 'size mismatch'}
    stride = a.bytesPerLine() // 4
    pa = memoryview(a.constBits()).cast('I')
    pb = memoryview(b.constBits()).cast('I')
    tol = max(0, int(tolerance))
    diff = 0
    min_x, min_y, max_x, max_y = w, h, -1, -1
    out = None
    if diff_path is not None:
        from PySide6.QtGui import QColor, QImage
        out = QImage(w, h, QImage.Format_RGB32)
        out.fill(QColor('#ffffff'))
        red = QColor('#ff0000').rgb()
    for y in range(h):
        base = y * stride
        for x in range(w):
            va = pa[base + x]
            vb = pb[base + x]
            if va == vb:
                continue
            if tol:
                dr = abs((va & 0xff) - (vb & 0xff))
                dg = abs(((va >> 8) & 0xff) - ((vb >> 8) & 0xff))
                db = abs(((va >> 16) & 0xff) - ((vb >> 16) & 0xff))
                if max(dr, dg, db) <= tol:
                    continue
            diff += 1
            if x < min_x:
                min_x = x
            if y < min_y:
                min_y = y
            if x > max_x:
                max_x = x
            if y > max_y:
                max_y = y
            if out is not None:
                out.setPixel(x, y, red)
    ratio = diff / float(w * h) if w and h else 0.0
    if out is not None:
        diff_path.parent.mkdir(parents=True, exist_ok=True)
        out.save(str(diff_path))
    bbox = [min_x, min_y, max_x, max_y] if diff else None
    return {'ratio': ratio, 'diff_pixels': diff, 'width': w, 'height': h,
            'bbox': bbox, 'ok': True}


def pixel_compare(baseline: Path = SHOTS, shots: Path = SHOTS,
                  max_diff_ratio: float = 0.005, tolerance: int = 0,
                  diff_dir: Path = None, expected=EXPECTED) -> dict:
    results = {}
    errors = []
    for name in expected:
        base = baseline / f'{name}.png'
        cur = shots / f'{name}.png'
        if not base.exists():
            errors.append(f'missing baseline {base.name}')
            continue
        if not cur.exists():
            errors.append(f'missing current {cur.name}')
            continue
        diff_path = (diff_dir / f'{name}.png') if diff_dir else None
        try:
            r = pixel_diff(base, cur, tolerance=tolerance,
                           diff_path=diff_path)
        except Exception as exc:                       # noqa: BLE001
            errors.append(f'{name}: {exc}')
            continue
        results[name] = r
        if not r['ok']:
            errors.append(f'{name}: {r.get("error")}')
        elif r['ratio'] > max_diff_ratio:
            errors.append(
                f'{name}: diff ratio {r["ratio"]:.4%} > '
                f'{max_diff_ratio:.4%} (bbox={r["bbox"]})')
    return {'ok': not errors, 'errors': errors, 'results': results}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--update', action='store_true')
    ap.add_argument('--pixel', action='store_true')
    ap.add_argument('--baseline', default=str(SHOTS))
    ap.add_argument('--shots', default=str(SHOTS))
    ap.add_argument('--manifest', default=str(MANIFEST))
    ap.add_argument('--max-diff-ratio', type=float, default=0.005)
    ap.add_argument('--tolerance', type=int, default=0)
    ap.add_argument('--diff-dir', default='')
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
    if args.pixel:
        result = pixel_compare(
            baseline=Path(args.baseline), shots=shots,
            max_diff_ratio=args.max_diff_ratio,
            tolerance=args.tolerance,
            diff_dir=Path(args.diff_dir) if args.diff_dir else None)
        for name, item in result['results'].items():
            print(f"[screenshots] {name}: ratio={item['ratio']:.4%} "
                  f"bbox={item['bbox']} diff_px={item['diff_pixels']}")
        for err in result['errors']:
            print(f'[screenshots] ERROR: {err}', file=sys.stderr)
        if result['ok']:
            print(f'[screenshots] PIXEL OK: {len(result["results"])} '
                  f'images <= {args.max_diff_ratio:.2%}')
            return 0
        return 1
    result = verify(shots, manifest)
    for err in result['errors']:
        print(f'[screenshots] ERROR: {err}', file=sys.stderr)
    if result['ok']:
        print(f'[screenshots] OK: {len(EXPECTED)} English baselines')
        return 0
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
