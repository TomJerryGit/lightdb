"""动态 QMessageBox 中文正文 ratchet 测试。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.check_dynamic_messages import (  # noqa: E402
    BASELINE, compare, scan)


def test_dynamic_message_count_does_not_increase():
    current = scan(ROOT)
    baseline = json.loads(BASELINE.read_text(encoding='utf-8'))
    assert not compare(current, baseline), compare(current, baseline)


def test_baseline_total_matches_files():
    baseline = json.loads(BASELINE.read_text(encoding='utf-8'))
    assert baseline['total'] == sum(baseline['files'].values())
