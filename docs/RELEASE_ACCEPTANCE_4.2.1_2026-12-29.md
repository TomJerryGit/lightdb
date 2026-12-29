# LightDB v4.2.1 验收记录（2026-12-29）

4.2.1 是元数据持久性可靠性补丁，不改变对象浏览器 GUI。它修复 4.2.0
全量回归中出现的非 GUI 偶发失败：`_meta.tmp → _meta.json` 的
`os.replace` 偶发 `WinError 5/32`。4.2.0 的 5 次全量中 2 次出现该波动
（主仓 1 个用例、并行 worktree 4 个用例）；所有受影响用例隔离复跑均通过。

## 1. 实现

- `lightdb/db/database.py`：
  - 新增可选 `_REPLACE` 覆盖（默认 `None`，动态调用 `os.replace`，兼容既有
    monkeypatch `database.os.replace` 的 ENOSPC 故障注入测试）；新增 `_META_REPLACE_DELAYS`
    `(0.01, 0.02, 0.05, 0.1, 0.2, 0.4, 0.8, 1.0)`（8 次退避，共约 2.58s；
    连同首次共 9 次尝试）。
  - `_is_transient_replace_error()`：`PermissionError`（含 WinError 5/32/33）
    以及 `errno` 的 `EACCES`/`EBUSY` 视为瞬时占用/扫描；其他错误（如
    ENOSPC）立即上抛，不等待不重试。
  - `_replace_meta_file()`：循环调用 `_REPLACE(tmp, p)`（或 `os.replace`）；耗尽后
    抛出最后一次异常。**不会改为非原子直写**——旧 `_meta.json` 始终保持
    完整，`save_meta` 的异常处理清理 `_meta.tmp` 并上抛，属于安全失败回退。
  - `save_meta()` 使用该 helper；原有 fsync 临时文件、目录 fsync、失败日志
    语义不变。
- 无 GUI 代码、无 schema、无新增用户配置或环境变量。

## 2. 自动化测试

- `tests/test_meta_durability.py` **8 passed**（0.76s），新增 3 项：
  - `test_save_meta_retries_transient_permission_errors`：前两次替换依次
    注入 WinError 5、WinError 32，第三次成功；断言调用 3 次、`_meta.json`
    可解析且无 `.tmp` 残留；
  - `test_save_meta_persistent_replace_failure_keeps_old_meta`：持续
    PermissionError，初始 + 2 次重试均失败；断言旧 `_meta.json` 字节不变、
    `.tmp` 已清理、异常上抛；
  - `test_save_meta_does_not_retry_non_transient_replace_error`：ENOSPC
    只尝试 1 次并清理 `.tmp`。
- 定向回归 13 passed：新增测试 + 4.2.0 中曾受 WinError 5 影响的
  `test_show_drop_and_metadata`、`test_add_auto_increment_invalid_explicit`、
  `test_composite_type_and_column_count_errors`、`test_view_through_protocol`、
  `test_protocol_matches_export_and_master`。
- 全量（三次有效顺序运行；RC commit `898844f` 的独立 worktree，均单进程，
  避免测试固定端口/共享状态互相污染）：
  - 第 1 次（`_analysis_tmp/full_pytest_v421_wt_4.log`，29:20）：
    **2342 passed, 51 skipped, 1 xfailed, 0 failed**。
  - 第 2 次（`_analysis_tmp/full_pytest_v421_wt_5.log`，27:37）：
    **2342 passed, 51 skipped, 1 xfailed, 0 failed**。
  - 第 3 次（`_analysis_tmp/full_pytest_v421_wt_6.log`，26:43）：
    **2342 passed, 51 skipped, 1 xfailed, 0 failed**。
  - 连续三次有效全量 0 failed，修复后不再出现 WinError 5/32 波动；
    worktree 比主仓多 1 个“8898 服务不可用”环境 skip，无 GUI 失败。
- 开发过程说明：主仓首轮（`full_pytest_v421_1.log`，27:21）有 2 个既有
  ENOSPC 故障测试失败（替换接缝绕过了 monkeypatch `database.os.replace`）；
  已修复为默认动态调用 `os.replace`，相关测试 10 passed；该轮不计入通过。
  两个 worktree 并发运行会因测试固定端口/共享状态互相污染出现连接重置/
  表已存在错误（`full_pytest_v421_wt_2.log`、`_wt_3.log`），亦不作为验证
  结果；以上三次均为单进程顺序有效全量。

## 3. 安装/升级（4.2.1）

真实安装器（非 `--smoke-payload`）完成 clean 安装与 4.2.0 → 4.2.1 覆盖升级，
测试副本仅恢复 Medium 完整性标签（SHA256 与发布件一致，内容未改）：

- 独立安装（`_analysis_tmp/installer_smoke_421_clean.json`，24.69s）：10 项
  全 PASS（安装、主程序、卸载器、开始菜单、HKCU 卸载项、
  DisplayVersion=4.2.1、`--smoke`、静默卸载、目录/注册表清理）。
- 覆盖升级（`_analysis_tmp/installer_smoke_421_upgrade.json`，29.71s）：
  4.2.0 → 4.2.1 共 11 项全 PASS，升级后 `DisplayVersion=4.2.1`。
- 载荷冒烟 `--smoke-payload`：silent_install/installed_exe/exe_smoke PASS。
- 事后复核：开始菜单 `LightDB Studio` 与 HKCU 卸载键均不存在；Medium
  临时目录已清理。
- 证据日志：`_analysis_tmp/installer_smoke_421_ise.log`、
  `installer_smoke_421_clean.json`、`installer_smoke_421_upgrade.json`。

## 4. 边界

- 瞬时重试窗口约 2.58s；若文件被独占超过该窗口，`save_meta` 仍会显式失败
  （保留旧元数据、清理 `.tmp`，不静默直写）。该场景由持续失败测试覆盖，
  不宣称可无限等待或解除 ACL/权限限制。
- 本次只覆盖 `_meta.json` 的路径；其他文件（如 BTree 统计、autoinc）没有
  改动。4.2.0 的 GUI 模型层重写与真实桌面 600 表验收继续有效（见
  [GUI_ACCEPTANCE_V4.2.0_2026-12-28](GUI_ACCEPTANCE_V4.2.0_2026-12-28.md)）。
- 安装包仍未签名（NotSigned）。
