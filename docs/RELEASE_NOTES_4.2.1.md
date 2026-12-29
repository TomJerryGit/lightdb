# LightDB 4.2.1 发布说明（2026-12-29）

**类型**：beta 可靠性补丁（免费 / 单机 / **未签名**）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

4.2.1 只修复一个非 GUI 的元数据保存可靠性问题：4.2.0 全量回归中，
`_meta.tmp → _meta.json` 的原子替换偶发 `WinError 5/32`。对象浏览器
模型层重写（4.2.0）及 GUI 行为不变。

## 修复：Windows 瞬时文件占用/扫描导致元数据保存失败

- 4.2.0 的 5 次全量中 2 次出现该非 GUI 波动（主仓 1 个用例、并行
  worktree 4 个用例），隔离复跑全部通过；所有 5 次全量均无 GUI 失败。
- `lightdb/db/database.py` 的 `save_meta()` 现在通过
  `_replace_meta_file()` 做原子替换的有界重试：
  - 对 `PermissionError`（WinError 5/32/33）及 `EACCES`/`EBUSY` 最多重试
    8 次，退避延迟为 `(0.01, 0.02, 0.05, 0.1, 0.2, 0.4, 0.8, 1.0)` 秒
    （连同首次共 9 次尝试，总等待约 2.58s）。
  - 对其他错误（例如 ENOSPC、只读文件系统）立即上抛，不延迟不重试。
  - **安全回退**：重试耗尽或遇到不可重试错误时不改为非原子直写；
    上一版 `_meta.json` 保持完整，`_meta.tmp` 被清理，异常继续上抛让
    调用方明确失败。
- 新增可选 `_REPLACE` 覆盖（默认 `None`，动态调用 `os.replace`；兼容既有
  ENOSPC 测试对 `database.os.replace` 的 monkeypatch），默认行为与原先一致。
- 无 schema 变更、无 GUI 代码改动、无新增用户配置/环境变量。

## 验证摘要

```text
tests/test_meta_durability.py：8 passed（新增 3 个故障注入用例）
定向回归（含 4.2.0 曾受 WinError 5 影响的 5 个用例）：13 passed
全量（3 次顺序，worktree）：每次均为 2342 passed, 51 skipped, 1 xfailed,
  0 failed（29:20、27:37、26:43）；三次连续 0 failed，无 GUI 失败，
  修复后未再出现 WinError 5/32 波动
载荷冒烟（--smoke-payload）：silent_install / installed_exe / exe_smoke PASS
完整安装（4.2.1 clean）：真实安装器 10 项全 PASS（24.69s）
完整升级（4.2.0 → 4.2.1）：真实安装器 11 项全 PASS（29.71s，
  升级后 DisplayVersion=4.2.1）
发布校验：PASS=14 FAIL=0 WARN=1 SKIP=2（未签名 WARN）
架构门禁：OK（main_window=4447/4500；object_tree 模块均 ≤1700 行）
i18n 门禁：0 条硬编码 UI 中文
英文截图基线：11 张（无视觉基线变化）
```

## 产物

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `dist/installer/LightDB-Studio-Setup-4.2.1.exe` | 63,389,167 B | `969AEC9B40E1772C05F087D102BA3FFB1FF7F4EA0700126D28285EB83B7DC12F` |
| `dist/release/LightDB-Studio-4.2.1-win64.zip` | 88,209,157 B | `5981FFC70AA1123E6884FA43D85936F2C251DC28F6B43C10E9F9468FAC7C5178` |
| `dist/release/lightdb_studio-4.2.1-py3-none-any.whl` | 1,729,131 B | `C2C84EB199C975CE74063AA93DCE8726691605FDA929CDE2372D205D6A97CB43` |

安装包仍为 **未签名 beta**；SHA256 以 `dist/release/SHA256SUMS` 与下载页为准。

## 安装/升级验收说明

4.2.1 使用真实安装器完成 clean 安装与 4.2.0 → 4.2.1 覆盖升级：静默安装、
安装后主程序、开始菜单快捷方式、HKCU 卸载项、`--smoke`、静默卸载、安装
目录与注册表清理全部 PASS。与 4.2.0 相同，工作区根目录带 Low Mandatory
Level，安装器测试副本仅复制到 Medium 临时目录并
`icacls /setintegritylevel M`（内容/SHA256 未变），在交互式 PowerShell ISE
中运行，子进程 TEMP/TMP 同置 Medium 目录。证据见
`_analysis_tmp/installer_smoke_421_*.json` 与 `installer_smoke_421_ise.log`。
产品安装器逻辑与发布二进制内容未修改。

## 已知边界

- 瞬时重试窗口约 2.58s；若 `_meta.json` 或 `.tmp` 被独占超过该窗口，
  `save_meta` 仍会显式失败并保留旧元数据（安全回退），不承诺无限等待或
  解除 ACL/权限限制。
- 本次只改动 `_meta.json` 的原子替换路径；其他文件（BTree 统计、autoinc 等）
  未改。
- 4.2.0 的对象浏览器模型层重写与真实桌面 600 表压力验收保持不变；详见
  [GUI_ACCEPTANCE_V4.2.0_2026-12-28](GUI_ACCEPTANCE_V4.2.0_2026-12-28.md)
  与 [RELEASE_NOTES_4.2.0](RELEASE_NOTES_4.2.0.md)。
- 安装包仍未签名（NotSigned）；代码签名需外部证书。
- 4.1.3 连续 3 次全量记录、4.2.0 3 次完整 0 failed 记录分别见对应验收文档。
