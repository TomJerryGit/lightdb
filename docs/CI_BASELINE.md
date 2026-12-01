# CI 基线（2026-12-01）

## 门禁参数

| 项 | 值 | 位置 |
|---|---|---|
| 用例数下限 | `--min-tests 1900`（当前收集 **1921**） | `.github/workflows/ci.yml`、`scripts/ci.ps1` |
| skip 比例上限 | `--max-skip-ratio 0.08` | 同上 |
| 结果真相 | JUnit XML（失败/错误 + 用例数 + skip 比例） | `scripts/check_junit.py` |
| pytest 原始退出码 | 非 0 直接失败（不再降级为 warning） | `ci.yml` |
| 陈旧结果 | 运行前删除 `pytest-results.xml` | 同上 |
| Qt 不可用 | GUI 文件未被收集 → `pytest.exit(2)`，除非显式 `LIGHTDB_ALLOW_NO_QT=1` | `tests/conftest.py` |

## 为什么这样定

2026-12-01 审计 P1：旧门禁只统计 failure/error，**0 条用例也 exit 0**；
CI 又主动放行 pytest 原始非零退出码；Qt 损坏时 418 条 GUI 用例"整文件不收集"，
JUnit 里连 `skipped` 都不出现。三者叠加使"全绿"不能证明"全部跑过"。

## 更新基线

```powershell
python -m pytest tests --collect-only -q -p no:cacheprovider | Select-Object -Last 1
```

把 `ci.yml` / `ci.ps1` 的 `--min-tests` 调到"当前收集数 − 20"左右（留出少量
参数化/平台差异余量）；**不允许**为了让某个改动变绿而下调。

## 已知环境性失败（本地受限沙箱，非产品回归）

| 类别 | 数量 | 原因 | 计划 |
|---|---|---|---|
| `PermissionError [WinError 5]` | ~27 | 沙箱禁止写 `~/.lightdb_studio`（GUI/benchmark 导入期建目录） | R1-02 测试隔离 |
| `test_release_installer` 3 例 | 3 | 测试硬编码 4.0.0，却读取未跟踪的 `dist/installer/build_report.json` | R1-02 |
| 可重跑通过 | 1–2 | 顺序/资源竞争 | R1-02 |

审计基线（未修复时）：`32 failed / 1791 passed / 47 skipped`；
R0-01~R0-03 之后：`31 failed / 1796 passed / 46 skipped`（2026-12-01 14:xx）。
