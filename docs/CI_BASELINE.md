# CI 基线（2026-12-01）

## 门禁参数

| 项 | 值 | 位置 |
|---|---|---|
| 用例数下限 | `--min-tests 2000`（当前收集 **2100**） | `.github/workflows/ci.yml`、`scripts/ci.ps1` |
| skip 比例上限 | `--max-skip-ratio 0.08` | 同上 |
| 结果真相 | JUnit XML（失败/错误 + 用例数 + skip 比例） | `scripts/check_junit.py` |
| pytest 原始退出码 | 非 0 直接失败（不再降级为 warning） | `ci.yml` |
| 陈旧结果 | 运行前删除 `pytest-results.xml` | 同上 |
| Qt 不可用 | GUI 文件未被收集 → `pytest.exit(2)`，除非显式 `LIGHTDB_ALLOW_NO_QT=1` | `tests/conftest.py` |
| 多进程 e2e | 独立步骤：`test_multiproc_security_e2e.py` 必须真跑（`--max-skip-ratio 0.0`、`--min-tests 3`） | `ci.yml` |
| 工作流可解析 | `scripts/check_workflows.py`（step name 未加引号冒号会让整个 workflow 失效） | `ci.yml` 早期步骤 |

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

## 结果基线

| 阶段 | 结果 |
|---|---|
| 审计基线（未修复时） | `32 failed / 1791 passed / 47 skipped` |
| R0-01~R0-06 之后 | `30 failed / 1849 passed / 50 skipped`（失败均为环境性/非密闭） |
| **R1-02 之后（分块全量）** | **`0 failed / 1946 passed / 48 skipped / 1 xfailed`** |
| **2026-12-02 HEAD（分块全量，5 块 / 186 文件）** | **`0 failed / 2048 passed / 50 skipped / 1 xfailed`**（2099 例） |

R1-02 修复的三个根因：

| 根因 | 修复 |
|---|---|
| 测试/库代码写 `~/.lightdb_studio`（27 条 PermissionError） | `tests/conftest.py` 会话级重定向 `HOME`/`USERPROFILE` 到临时目录 |
| `lightdb/benchmark/report.py` 导入期 `mkdir` | 改为首次使用时惰性创建 |
| `test_release_installer` 读未跟踪的 `dist/` | 测试显式传 `installer_report`，CLI 用例加 `--installer-report` |

> 分块全量是 2026-12-01/02 在 4–5 个进程中执行的；2026-12-02 的最终一轮
> （`files=186`）覆盖 worker TLS 修复，结果为 0 failed。之后新增的
> `tests/test_embedded_example.py`（嵌入式示例 2 例）单独跑过，当前收集 2100。
>
> 说明：本机（受沙箱限制）单进程跑全量时，偶发进程被外部终止（exit `-1`，
> 无 JUnit、无崩溃转储、无系统错误事件）；改为按文件分 4–5 块执行（每块 5–6 分钟）
> 均正常完成。CI 运行在非沙箱 runner 上，不受此影响；门禁现在会在 JUnit
> 缺失时直接失败（运行前删除陈旧 XML）。
