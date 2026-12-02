"""嵌入式最小示例保持可运行（Track B 探针，2026-12-02）。

示例本身在 `examples/embedded/minimal.py`；这里用 importlib 直接加载并跑
真实建表/写入/查询，防止示例随核心 API 漂移而腐坏。
"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    'embedded_minimal', ROOT / 'examples' / 'embedded' / 'minimal.py')
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def test_embedded_roundtrip(tmp_path):
    rows = mod.run(str(tmp_path / 'data'))
    assert rows == [(1, 'hello')]


def test_main_with_explicit_dir(tmp_path, capsys):
    assert mod.main([str(tmp_path / 'data2')]) == 0
    out = capsys.readouterr().out
    assert 'hello' in out
