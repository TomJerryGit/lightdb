"""v4.4.0 shell screenshot baseline manifest and DPI coverage."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.check_screenshot_baseline import (  # noqa: E402
    build_manifest, verify,
)
from scripts.check_shell_baseline import (  # noqa: E402
    SHELL_DIR, SHELL_EXPECTED, SHELL_MANIFEST,
)


def test_shell_manifest_and_png_files_are_valid():
    result = verify(SHELL_DIR, SHELL_MANIFEST, SHELL_EXPECTED)
    assert result['ok'], result['errors']


def test_shell_manifest_matches_current_png_bytes():
    built = build_manifest(
        SHELL_DIR, SHELL_EXPECTED, schema='lightdb-shell-screenshots/1')
    payload = __import__('json').loads(
        SHELL_MANIFEST.read_text(encoding='utf-8'))
    assert payload['schema'] == 'lightdb-shell-screenshots/1'
    assert set(payload['files']) == set(SHELL_EXPECTED)
    for name in SHELL_EXPECTED:
        assert payload['files'][name]['sha256'] == \
            built['files'][name]['sha256']


def test_shell_baseline_covers_light_dark_and_three_scales():
    from PySide6.QtGui import QImage
    manifest = __import__('json').loads(
        SHELL_MANIFEST.read_text(encoding='utf-8'))['files']
    assert (manifest['main_window_light_100']['width'],
            manifest['main_window_light_100']['height']) == (1440, 900)
    assert (manifest['main_window_light_125']['width'],
            manifest['main_window_light_125']['height']) == (1800, 1125)
    assert (manifest['main_window_light_150']['width'],
            manifest['main_window_light_150']['height']) == (2160, 1350)
    light = QImage(str(SHELL_DIR / 'main_window_light_100.png'))
    dark = QImage(str(SHELL_DIR / 'main_window_dark_100.png'))
    assert not light.isNull() and not dark.isNull()
    lc = light.pixelColor(10, 10)
    dc = dark.pixelColor(10, 10)
    assert lc.red() + lc.green() + lc.blue() > dc.red() + dc.green() + dc.blue()
