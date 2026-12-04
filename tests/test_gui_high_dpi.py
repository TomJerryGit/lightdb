"""高 DPI / 截图回归：用独立进程渲染 100%/125%/150% 主窗口。"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'gui_screenshot.py'


@pytest.mark.parametrize('scale', (1.0, 1.25, 1.5))
def test_gui_screenshot_at_scale(tmp_path, scale):
    out = tmp_path / f'shot_{scale}.png'
    env = os.environ.copy()
    env['QT_QPA_PLATFORM'] = 'offscreen'
    env['PYTHONUTF8'] = '1'
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), '--theme', 'navicat',
         '--scale', str(scale), '--out', str(out)],
        cwd=str(ROOT), env=env, capture_output=True, text=True,
        timeout=180)
    assert completed.returncode == 0, completed.stderr[-2000:]
    assert out.exists() and out.stat().st_size > 1000
    payload = json.loads(completed.stdout.strip().splitlines()[-1])
    assert payload['width'] >= 600
    assert payload['height'] >= 400
    assert payload['dpr'] >= 1.0
    assert abs(payload['dpr'] - scale) <= 0.02
