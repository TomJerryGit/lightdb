# LightDB 4.4.0 发布验收记录（2026-12-30）

4.4.0 以 v4.4.0 里程碑一当前状态发布：设计 token 与基础组件、隐藏传统菜单栏
并保留 Ribbon/F10 备用菜单、状态栏与查询标签语义化、`Ctrl+K` 命令面板重做、
6 张 Shell 截图基线与 11 张英文基线重拍。实现与真实桌面复盘见
[GUI_ACCEPTANCE_V4.4.0_M1_2026-12-30](GUI_ACCEPTANCE_V4.4.0_M1_2026-12-30.md)，
用户发布说明见 [RELEASE_NOTES_4.4.0](RELEASE_NOTES_4.4.0.md)。

## 1. 版本与范围

- 版本单一来源 `lightdb/__init__.py::__version__ = "4.4.0"`；
  `lightdb_studio/__init__.py` 与 `packaging/installer.iss` 同步为 4.4.0。
- `README.md` 徽章、发布材料、当前状态与 claim C-05 更新到 4.4.0；
  `docs/claims.json` 的 C-05 指向 `docs/RELEASE_NOTES_4.4.0.md`。
- `docs/RELEASE_SIGNING.md` 更新为 4.4.0 未签名状态；新增
  `docs/RELEASE_NOTES_4.4.0.md`（及上游更新通道使用的
  `docs/release-notes-v4.4.0.md`）。
- 本次发布不包含 4.5.0 范围（上下文栏、标签关闭保护、命令面板首屏排序、
  英文旧菜单动作 i18n）；4.5.0 范围已由用户确认，随后实施。

## 2. 自动化验证

升版到 4.4.0 后在最终发布代码上连续运行 3 次单进程顺序全量（offscreen，
无 8898 服务；日志 `_analysis_tmp/full_pytest_v440_release_1..3.log`）：

| 轮次 | 结果 | pytest 用时 |
|---|---|---:|
| 1 | 2365 passed, 50 skipped, 1 xfailed, 0 failed | 28:18（1698.33s） |
| 2 | 2365 passed, 50 skipped, 1 xfailed, 0 failed | 27:32（1652.01s） |
| 3 | 2365 passed, 50 skipped, 1 xfailed, 0 failed | 26:37（1597.02s） |

三次均 EXIT=0，均只有 1 条既有 `test_mysql_connect` 返回非 None 的 pytest
警告；三次都基于同一最终代码工作树（升版 4.4.0；随后仅提交文档/版本记录）。

里程碑阶段的回归与门禁（升版前代码）：

- GUI/对象树相关 26 个文件回归：**313 passed**（393.88s，
  `_analysis_tmp/ui_shell_broad2.log`）。
- 定向组合（shell、对象树状态、schema、编辑器树）：**57 passed**（15.23s，
  `_analysis_tmp/ui_shell_t6.log`）。
- 新增测试 15 项（`test_ui_shell_4_4_0.py` 11、`test_shell_baseline.py` 3、
  `test_object_tree_state.py` +1）。

升版后静态门禁（本地）：

```text
[docs] root=D:\lightdb_project version=4.4.0，版本/链接/发布说明一致，门禁通过
[claims] total=26 errors=0
[gui-arch] OK: main_window=4425 lines (budget 4500)
[ui-i18n] OK: 0 条硬编码 UI 中文 (baseline 0)
check_theme_hardcodes：未发现深色样式字面量
[screenshots] OK: 11 English baselines
[shell-baseline] OK: 6 shell baselines
compileall（PYTHONPYCACHEPREFIX 指向可写目录）：rc=0
```

说明：工作区带 Low Mandatory Level，默认 `compileall` 写已有
`__pycache__` 时会 PermissionError（环境 ACL 限制，不是代码错误）；把
`PYTHONPYCACHEPREFIX` 指到 `_analysis_tmp/pycache_compile_440` 后编译检查
通过（日志 `_analysis_tmp/compileall_440.log`）。

## 3. 构建与产物

构建由 `scripts/release.py --version 4.4.0 --channel beta --base-url
https://github.com/TomJerryGit/lightdb/releases/download/v4.4.0
--no-require-tag --allow-dirty` 串联：`build_studio.py`（PyInstaller onedir +
`--smoke`）→ `build_installer.py`（Inno Setup 6）→ 便携 zip →
`make_release_manifest.py` → `verify_release.py --write-sums`。
工作区因未提交的升版/文档改动传入了 `--allow-dirty`；产物基于最终 4.4.0
源码，随后提交、打 tag 并在最终提交上完成全量回归。

构建产物（2026-12-30）：

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `LightDB-Studio-Setup-4.4.0.exe` | 63,414,480 B | `7E961869F4D4CF49422468721F7D76D82BCD2E218A7456FC7FF5380DA30AAB8A` |
| `LightDB-Studio-4.4.0-win64.zip` | 88,238,094 B | `9E676554369B560DED3CCBEAD74A79F67BC9DFF9181B6209839413D69F26AF78` |
| `lightdb_studio-4.4.0-py3-none-any.whl` | 1,741,161 B | `9DF9E780A8F24F1BEB4D9C22446200165BA3CC6621D5DF231B34306BC503BB02` |

- `dist/studio/LightDB-Studio/LightDB-Studio.exe`：16,553,632 B；构建脚本
  `--smoke` 真实启动失败即失败，本次通过；Inno Setup 6 构建成功
  （`dist/installer/build_report.json` 指向正式安装包，version=4.4.0，
  artifact_sha256 一致，未签名）。
- `release_manifest.json`：schema=1、channel=beta、version=4.4.0、日期
  2026-12-30、artifact 为便携 zip 及其 GitHub Release URL/SHA256/大小；
  `SHA256SUMS` 写入 zip 哈希。
- `scripts/verify_release.py --release-dir dist\release --version 4.4.0
  --no-authenticode --write-sums`（release.py 内调用）：**PASS=14 FAIL=0
  WARN=1 SKIP=2 -> PASS**；另存 JSON 报告复核（无 --write-sums）为
  PASS=13/FAIL=0。唯一 WARN 为未签名证书，两个 SKIP 为未查询签名与无证书。
- wheel 由 `setuptools.build_meta.build_wheel` 基于 4.4.0 源码构建并复制到
  `dist/release/`；`scripts/check_packaging.py` PASS（引擎包 + Studio/Web +
  三个入口 + 版本单一来源 4.4.0）；在带系统依赖的隔离 venv
  （`_analysis_tmp/release_venv_440`）安装 wheel 后，
  `lightdb-server --version` 输出 `LightDB 4.4.0`，
  `lightdb-studio-web --help` 输出用法。
- 4.3.0 的 zip/wheel/manifest/SHA 已归档到 `dist/archive_4.3.0/`，未与
  4.4.0 产物混放；4.3.0 安装包保留用于升级验证。

## 4. 安装/升级

使用 `_analysis_tmp/run_installer_smoke_ise_generic.py` 在 Medium 完整性
PowerShell ISE 会话中跑真实安装器（复制到 Medium 临时目录，icacls 恢复
Medium 标签前后 SHA256 一致；原发布物字节未修改）：

```text
clean 安装（4.4.0）：10 项全 PASS，20.0s
  silent_install / installed_exe / uninstaller / start_menu_shortcut /
  uninstall_registry / upgrade_version=4.4.0 / exe_smoke /
  silent_uninstall / cleanup_install_dir / cleanup_registry
4.3.0 → 4.4.0 升级：11 项全 PASS，30.08s
  upgrade_from_install + 上述 10 项，升级后 DisplayVersion=4.4.0
安装前/后检查：start_menu_dir_exists=False、uninstall_key_exists=False
ALL_DONE rc=0 results={'clean': 0, 'upgrade': 0}
```

日志/JSON：`_analysis_tmp/installer_smoke_440_ise.log`、
`installer_smoke_440_clean.json`、`installer_smoke_440_upgrade.json`。
本版本未单独重跑 `--smoke-payload` 载荷变体；真实安装器的 clean 与升级
路径均覆盖了安装、`--smoke`、卸载与清理。

## 5. 真实桌面（打包版 4.4.0）

使用 `dist/studio/LightDB-Studio` 构建产物复制到 Medium 临时目录、独立
profile（`gui_440_launch_prepare.ps1` 复制 `gui_profile_440`），连接 8898
演示库副本（`_analysis_tmp/ui_review_data`，3 张表；原始 `data_demo` 未改）。

- 实际窗口标题：`LightDB Studio v4.4.0 - 本地 Demo`（`win32gui.GetWindowText`）；
  自动连接成功，树节点为 `本地 Demo`、`default`、`information_schema`。
- `Ctrl+K` 打开命令面板，输入 `settings` 后可见文本 `1 项`，Enter 出现“确定”
  按钮的设置对话框，Esc 关闭。
- F10 打开 8 个顶级菜单：文件/编辑/视图/查询/表/工具/窗口/帮助。
- 点击 Ribbon“表”分类后标签为 `['查询', '表']`，表清单显示
  `3 张表 · 双击打开数据`。
- 证据日志：`_analysis_tmp/gui_440_probe.txt`、`gui_440_review.txt`；
  截图见 §5.1。升版前源码复盘与修复后复验见
  [GUI_ACCEPTANCE_V4.4.0_M1_2026-12-30](GUI_ACCEPTANCE_V4.4.0_M1_2026-12-30.md) §6.4。

### 5.1 打包版桌面截图

全屏抓图按 Studio 窗口裁剪（去掉桌面/任务栏）；命令面板截图右下角被系统
输入法浮条遮挡的 218×31px 状态栏区域，用同一会话主窗口抓图回填，对话框
区域未改动。原始全屏抓图保留在 `_analysis_tmp/`。

![打包版 4.4.0 主窗口](screenshots/gui_acceptance/v4.4.0_pkg_main.png)

![打包版 4.4.0 命令面板](screenshots/gui_acceptance/v4.4.0_pkg_command_palette.png)

![打包版 4.4.0 搜索 settings](screenshots/gui_acceptance/v4.4.0_pkg_command_palette_search.png)

![打包版 4.4.0 设置对话框](screenshots/gui_acceptance/v4.4.0_pkg_settings.png)

![打包版 4.4.0 表清单](screenshots/gui_acceptance/v4.4.0_pkg_table_list.png)

## 6. 发布与资产

发布动作由 DSH `artifact_release_publish` 按 `release.config.json` 执行：

- 推送 `main` 分支与 `v4.4.0` tag（annotated tag `LightDB Studio v4.4.0`）；
- GitHub Release：<https://github.com/TomJerryGit/lightdb/releases/tag/v4.4.0>
  （`prerelease=true`，标题 `lightdb 4.4.0`）；
- 5 个资产：`LightDB-Studio-Setup-4.4.0.exe`、`LightDB-Studio-4.4.0-win64.zip`、
  `lightdb_studio-4.4.0-py3-none-any.whl`、`release_manifest.json`、
  `SHA256SUMS`；
- 发布说明使用 `docs/RELEASE_NOTES_4.4.0.md` 的 Release 版本（截图链接改为
  GitHub 绝对地址）；发布后按 GitHub API 的资产名称/大小与本地重算 SHA256 核对。

## 7. 边界与备注

- 本次 4.4.0 是 beta、未签名（Authenticode: NotSigned）；SmartScreen 可能
  提示，用户应核对发布说明/SHA256SUMS 中的哈希。
- 4.4.0 以里程碑一状态发布，复盘发现的上下文入口、标签关闭保护、命令面板
  首屏排序与英文旧菜单动作 i18n 留到 4.5.0。
- README 中 4.3.0 及更早版本说明保留为历史记录；`docs/GUI_ACCEPTANCE_V4.4.0_M1`
  与路线图 §19 保留升版前的源码桌面截图/复盘，并在文首注明发布日期与最终
  打包版证据位置。
- 未签名、无自动更新签名验证；未发布 onefile；未改变数据库引擎或安装器流程。
