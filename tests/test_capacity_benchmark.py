"""容量基准计划/百分位/小规模实测测试（不跑 20 GB）。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.capacity_benchmark import (  # noqa: E402
    build_plan, evaluate, percentile, render_markdown, run_capacity)


def test_limits_plan_is_explicit_and_disk_estimate():
    plan = build_plan('limits')
    assert plan['rows'] == 10_000_000
    assert plan['writers'] == 10
    assert plan['estimated_disk_gb'] > 20
    smoke = build_plan('smoke')
    assert smoke['rows'] < 100_000
    assert smoke['estimated_disk_gb'] < 1


def test_percentile_bounds():
    vals = list(range(1, 101))
    assert percentile(vals, 0.50) == 50
    assert percentile(vals, 0.99) == 99
    assert percentile([], 0.5) == 0.0


def test_small_capacity_run(tmp_path):
    plan = build_plan('smoke', rows=200, payload_bytes=64, writers=2,
                      seconds=0.2, batch_size=100)
    result = run_capacity(plan, tmp_path / 'data')
    assert result['rows_inserted'] == 200
    assert result['point_p99_ms'] >= 0
    assert result['write_errors'] == 0
    gate = evaluate(result)
    assert gate['ok'], gate['checks']
    md = render_markdown(result)
    assert '容量/并发验证报告' in md
    assert 'rows: **200**' in md


def test_index_v_plan_and_selective_metrics(tmp_path):
    plan = build_plan('smoke', rows=500, payload_bytes=128, writers=2,
                      seconds=0.1, batch_size=100, index_v=True)
    result = run_capacity(plan, tmp_path / 'data_idx')
    assert result['rows_inserted'] == 500
    assert result['index_v'] is True
    assert result['index_ok'] is True
    assert result['index_warm_seconds'] >= 0
    assert result['range_selective_n'] == 5
    assert result['range_selective_p99_ms'] >= 0
    md = render_markdown(result)
    assert 'index v: True' in md
    assert 'selective range' in md
