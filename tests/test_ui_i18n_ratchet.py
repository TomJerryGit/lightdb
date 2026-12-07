"""UI 中文文案 ratchet 门禁测试。"""
import importlib.util
import json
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


def _load_gate():
    spec = importlib.util.spec_from_file_location(
        'check_ui_i18n', ROOT / 'scripts' / 'check_ui_i18n.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_ratchet_detects_new_chinese(tmp_path, monkeypatch):
    gate = _load_gate()
    ui_dir = tmp_path / 'lightdb_studio' / 'ui'
    ui_dir.mkdir(parents=True)
    (ui_dir / 'new_panel.py').write_text(
        'from PySide6.QtWidgets import QLabel\n'
        'label = QLabel("新增中文")\n',
        encoding='utf-8')
    baseline = tmp_path / 'baseline.json'
    baseline.write_text(json.dumps({
        'version': 1, 'total': 0, 'files': {}}), encoding='utf-8')
    monkeypatch.setattr(gate, 'ROOT', tmp_path)
    monkeypatch.setattr(gate, 'UI_DIR', ui_dir)
    monkeypatch.setattr(gate, 'BASELINE', baseline)
    monkeypatch.setattr(sys, 'argv', ['check_ui_i18n.py'])
    assert gate.main() == 1
