"""LIMITS 报告生成器的纯函数测试（不跑性能测量）。"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.limits_report import (  # noqa: E402
    PROFILES, build_plan, render_markdown, summarize_payload)


def test_profiles_are_bounded_and_marked():
    assert set(PROFILES) == {'smoke', 'standard', 'full'}
    smoke = build_plan('smoke')
    assert smoke['suite'] == 'quick'
    assert smoke['scale'] < 1.0
    assert 'CI' in smoke['note']
    with pytest.raises(ValueError):
        build_plan('no-such-profile')


def test_summary_extracts_required_cases():
    payload = {
        'suite': 'quick', 'scale': 0.02, 'generated_at': 'x',
        'total_wall_s': 1.2, 'profile': 'smoke',
        'cases': {
            'insert_rowwise': {'median': 200.0, 'unit': 'rows/s', 'n': 10},
            'concurrency_errors': {'median': 0, 'unit': 'errors', 'n': 1},
        },
    }
    summary = summarize_payload(payload)
    assert summary['metrics']['insert_rowwise']['median'] == 200.0
    assert summary['metrics']['concurrency_errors']['median'] == 0
    md = render_markdown(summary)
    assert 'LIMITS 验证报告' in md
    assert 'insert_rowwise' in md
    assert '不伪造' in md
