"""英文截图基线完整性测试。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.check_screenshot_baseline import (  # noqa: E402
    EXPECTED, build_manifest, png_size, verify)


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
