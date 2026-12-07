"""UI 中文文案 ratchet 门禁测试。"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_ui_i18n_ratchet_has_no_new_chinese():
    result = subprocess.run(
        [sys.executable, str(ROOT / 'scripts' / 'check_ui_i18n.py')],
        cwd=ROOT, capture_output=True, text=True, encoding='utf-8',
        errors='replace', timeout=120)
    assert result.returncode == 0, (
        result.stdout + '\n' + result.stderr)


def test_ui_i18n_baseline_exists():
    baseline = ROOT / 'scripts' / 'ui_i18n_baseline.json'
    assert baseline.exists()
    assert baseline.stat().st_size > 0
