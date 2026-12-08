"""英文截图基线完整性 / 像素 diff 测试。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.check_screenshot_baseline import (  # noqa: E402
    EXPECTED, build_manifest, pixel_diff, png_size, verify)


def _make_png(path: Path, color='#112233', size=(8, 6)):
    from PySide6.QtGui import QColor, QImage
    img = QImage(size[0], size[1], QImage.Format_RGB32)
    img.fill(QColor(color))
    assert img.save(str(path))


def test_expected_screenshots_and_manifest_are_valid():
    result = verify()
    assert result['ok'], result['errors']


def test_manifest_matches_current_png_bytes():
    built = build_manifest()
    payload = __import__('json').loads(
        (ROOT / 'docs/screenshots/english/manifest.json')
        .read_text(encoding='utf-8'))
    assert set(payload['files']) == set(EXPECTED)
    for name in EXPECTED:
        assert payload['files'][name]['sha256'] == \
            built['files'][name]['sha256']


def test_png_size_reads_header():
    w, h = png_size(ROOT / 'docs/screenshots/english/connection.png')
    assert w > 300 and h > 200


def test_pixel_diff_detects_change_and_tolerance(tmp_path):
    a = tmp_path / 'a.png'
    b = tmp_path / 'b.png'
    _make_png(a, '#000000')
    _make_png(b, '#000000')
    assert pixel_diff(a, b)['ratio'] == 0.0
    _make_png(b, '#ffffff')
    r = pixel_diff(a, b)
    assert r['ratio'] == 1.0
    assert r['bbox'] == [0, 0, 7, 5]
    # 容差足够大时不再算差异
    assert pixel_diff(a, b, tolerance=255)['ratio'] == 0.0


def test_pixel_diff_size_mismatch_fails(tmp_path):
    a = tmp_path / 'a.png'
    b = tmp_path / 'b.png'
    _make_png(a, size=(8, 6))
    _make_png(b, size=(9, 6))
    assert pixel_diff(a, b)['ok'] is False
