# LightDB 4.5.0 发布验收记录（2026-12-30）

4.5.0 以“查询工作区上下文与入口收口”为主题发布：查询上下文栏与执行组、
查询标签未保存/运行中标记与关闭保护、命令面板常用/最近/分区、英文 i18n
收口。实现与里程碑阶段复盘见
[GUI_ACCEPTANCE_V4.5.0_2026-12-30](GUI_ACCEPTANCE_V4.5.0_2026-12-30.md)，
用户发布说明见 [RELEASE_NOTES_4.5.0](RELEASE_NOTES_4.5.0.md)。

## 1. 版本与范围

- 里程代码提交 `e670b65`（`feat: v4.5.0 查询上下文、标签保护、命令面板与英文收口`）
  实现四项功能，当时版本仍为 4.4.0；发布阶段提交将版本升至 4.5.0，并同步
  发布文档。
- 版本单一来源 `lightdb/__init__.py::__version__ = "4.5.0"`；
  `lightdb_studio/__init__.py` 与 `packaging/installer.iss` 默认值同步为 4.5.0。
- `README.md` 徽章、发布材料、当前状态、wheel 版本说明与 claim C-05 更新到
  4.5.0；`docs/claims.json` 的 C-05 指向 `docs/RELEASE_NOTES_4.5.0.md`。
- `docs/RELEASE_SIGNING.md` 更新为 4.5.0 未签名状态；新增
  `docs/RELEASE_NOTES_4.5.0.md`（及更新通道使用的
  `docs/release-notes-v4.5.0.md`）。
- 本次发布不包含 4.6.0 计划中的对象浏览器搜索范围 chip/强调、结果区状态统一、
  上下文栏数据库后台加载与最近使用持久化。

## 2. 自动化验证

升版到 4.5.0 后在最终发布代码上连续运行 3 次单进程顺序全量（offscreen，
无 8898 服务；日志 `_analysis_tmp/full_pytest_v450_release_1..3.log`）：

| 轮次 | 结果 | pytest 用时 |
|---|---|---:|
| 1 | 2389 passed, 50 skipped, 1 xfailed, 0 failed | 32:02（1922.25s） |
| 2 | 2389 passed, 50 skipped, 1 xfailed, 0 failed | 31:43（1903.83s） |
| 3 | 2389 passed, 50 skipped, 1 xfailed, 0 failed | 30:37（1837.86s） |

三次均 EXIT=0，均只有 1 条既有 `test_mysql_connect` 返回非 None 的 pytest
警告；三次都基于同一最终代码工作树（升版 4.5.0；随后仅提交文档/版本记录）。

里程碑阶段的回归与门禁（升版前代码，提交 `e670b65`）：

- 新增 4 个测试文件共 24 项：`test_command_palette_4_5_0.py` 11、
  `test_query_tabs_4_5_0.py` 7、`test_query_context_bar_4_5_0.py` 3、
  `test_i18n_cleanup_4_5_0.py` 3。
- 专项合跑（新增 4 文件 + 既有 `test_ui_shell_4_4_0.py`/`test_shell_baseline.py`）：
  **38 passed**（31.16s，`_analysis_tmp/v450_new_all2.log`）。
- GUI/对象树 26 文件 + 4 个新测试文件回归：**336 passed**（420.21s，
  `_analysis_tmp/v450_broad2.log`）。
- 全量：**2389 passed, 50 skipped, 1 xfailed, 0 failed**（1953.95s / 32:33，
  1 条既有 `test_mysql_connect` 返回非 None 警告；
  `_analysis_tmp/full_pytest_v450_1.log`）。

升版后静态门禁（本地）：

```text
[docs] root=D:\lightdb_project version=4.5.0，版本/链接/发布说明一致，门禁通过
[claims] total=26 errors=0
[gui-arch] OK: main_window=4438 lines (budget 4500)
[ui-i18n] OK: 0 条硬编码 UI 中文 (baseline 0)
check_theme_hardcodes：未发现深色样式字面量
[screenshots] OK: 11 English baselines
[shell-baseline] OK: 6 shell baselines
compileall（PYTHONPYCACHEPREFIX 指向可写目录）：rc=0
```

说明：工作区带 Low Mandatory Level，默认 `compileall` 写已有 `__pycache__`
可能受 ACL 限制；把 `PYTHONPYCACHEPREFIX` 指到 `_analysis_tmp/pycache_compile_450`
后编译检查通过（日志 `_analysis_tmp/compileall_450.log`）。

## 3. 构建与产物

构建由 `scripts/release.py --version 4.5.0 --channel beta --base-url
https://github.com/TomJerryGit/lightdb/releases/download/v4.5.0
--no-require-tag --allow-dirty` 串联：`build_studio.py`（PyInstaller onedir +
`--smoke`）→ `build_installer.py`（Inno Setup 6）→ 便携 zip →
`make_release_manifest.py` → `verify_release.py --write-sums`。工作区因未提交的
升版/文档改动传入 `--allow-dirty`；产物基于最终 4.5.0 源码，随后提交、打 tag
并在最终提交上完成全量回归。4.4.0 的发布目录文件（zip/wheel/manifest/SHA256SUMS）
已移入 `dist/archive_4.4.0/`，4.4.0 安装包保留用于升级验证。

构建产物（2026-12-30）：

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `LightDB-Studio-Setup-4.5.0.exe` | 63,444,483 B | `19670E76B7F954643C6E45C2B95768390644C4CB497B01F37548898EBD037973` |
| `LightDB-Studio-4.5.0-win64.zip` | 88,266,641 B | `6C57EE9206EA3E654C491687C51579FC9A7C0A2DE3FFC53BAAE20CC7973F60A3` |
| `lightdb_studio-4.5.0-py3-none-any.whl` | 1,752,594 B | `692F5DD180FF26B8633C51F1F314179D2ADFD3D188D2297FDC86D51CF2A64E12` |

- `dist/studio/LightDB-Studio/LightDB-Studio.exe`：16,583,038 B（SHA256
  `BE4AA4455603542BA5385E23B46318B3A5011AE3A143C14BAC726A0E827FE51A`）；
  构建脚本 `--smoke` 真实启动通过；Inno Setup 6 构建成功
  （`dist/installer/build_report.json` 指向正式安装包，version=4.5.0，
  `artifact_sha256=19670E76…3973`，未签名）。
- `dist/release/release_manifest.json`：schema=1、channel=beta、version=4.5.0、
  日期 2026-12-30、artifact 为便携 zip 及其 GitHub Release URL/SHA256/大小；
  `SHA256SUMS` 写入 zip 哈希。
- `scripts/verify_release.py --release-dir dist\release --version 4.5.0
  --no-authenticode --write-sums`（release.py 内调用）：**PASS=14 FAIL=0
  WARN=1 SKIP=2 -> PASS**；唯一 WARN 为未签名证书，两个 SKIP 为未查询签名与
  无证书（`_analysis_tmp/release_450.log`）。
- 发布目录另存复核（不带 `--write-sums`）：**PASS=13 FAIL=0 WARN=1 SKIP=2
  -> PASS**（`_analysis_tmp/verify_release_450.log`）。
- wheel 由 `setuptools.build_meta.build_wheel('dist/release')` 基于 4.5.0 源码
  构建（`_analysis_tmp/build_wheel_450.log`）；`scripts/check_packaging.py`
  PASS（引擎包 + Studio/Web + 三个入口 + 版本单一来源 4.5.0；输出见
  `_analysis_tmp/check_packaging_450.log`）。在隔离 venv
  （`_analysis_tmp/release_venv_450`）安装 wheel 后，
  `lightdb-server --version` 输出 `LightDB 4.5.0`，
  `lightdb-studio-web --help` 输出用法（`_analysis_tmp/wheel_install_450.log`、
  `srvver_out.txt`、`webhelp_out.txt`）。
- 5 个资产复制到 `dist/release_assets/v4.5.0/`（安装包、便携 zip、wheel、
  `release_manifest.json`、`SHA256SUMS`）。

## 4. 安装/升级

使用 `_analysis_tmp/run_installer_smoke_ise_generic.py` 在 Medium 完整性
PowerShell ISE 会话中跑真实安装器（复制到 Medium 临时目录，icacls 恢复
Medium 标签前后 SHA256 一致；原发布物字节未修改）：

```text
clean 安装（4.5.0）：10 项全 PASS，21.13s
  silent_install / installed_exe / uninstaller / start_menu_shortcut /
  uninstall_registry / upgrade_version=4.5.0 / exe_smoke /
  silent_uninstall / cleanup_install_dir / cleanup_registry
4.4.0 → 4.5.0 升级：11 项全 PASS，37.7s
  upgrade_from_install + 上述 10 项，升级后 DisplayVersion=4.5.0
安装前/后检查：start_menu_dir_exists=False、uninstall_key_exists=False
ALL_DONE rc=0 results={'clean': 0, 'upgrade': 0}
```

日志/JSON：`_analysis_tmp/installer_smoke_450_ise.log`、
`installer_smoke_450_clean.json`、`installer_smoke_450_upgrade.json`、
`installer_smoke_450_wrapper_exit.txt`（`EXIT=0`）。本版本未单独重跑
`--smoke-payload` 载荷变体；真实安装器的 clean 与升级路径均覆盖了安装、
`--smoke`、卸载与清理。

## 5. 真实桌面（打包版 4.5.0）

使用 Medium 完整性 ISE 会话（`_analysis_tmp/run_gui_450_stage.ps1`）把
`dist/studio/LightDB-Studio` 复制到 `%LOCALAPPDATA%\Temp\LightDB_Studio_450_gui`，
使用独立 profile（由 `_analysis_tmp/gui_profile_440` 复制，连接 8898 演示库
副本；原始 `data_demo` 未改），运行 `gui_450_accept.py review`。窗口实际标题为
`LightDB Studio v4.5.0 - 本地 Demo`（`win32gui.GetWindowText`），自动连接成功。

- 上下文栏：可访问文本出现“连接/数据库/环境”；右侧 6 个执行按钮可见
  （执行、执行选中、执行当前语句、EXPLAIN、取消当前查询、格式化 SQL）；
  连接显示“本地 Demo”，数据库“请选择数据库…”，环境“开发环境”。
- Ctrl+K 命令面板：打开 720×520 面板，计数 `129 项`；首屏 UIA 可见项依次为
  新建查询、设置...、执行、打开表: demo_customers、打开表: demo_orders，
  随后进入“操作”分区；输入 `settings` 后为 `1 项`，Enter 打开设置对话框
  （“确定”可见），Esc 关闭成功。
- 查询标签：Ctrl+N 后标签 `['查询', '查询']`，输入 `SELECT 1` 后当前标签为
  `● 查询`；Ctrl+W 弹出对话框按钮 `['保存', '放弃', '取消']`，点“取消”后
  标签保持 `● 查询`，再次 Ctrl+W 点“放弃”后回到 `['查询']`。
- F10 备用菜单：文件(F)/编辑(E)/视图(V)/查询(Q)/表(T)/工具(O)/窗口(W)/帮助(H)。
- 点击 Ribbon“表”分类后标签 `['查询', '表']`，表清单显示
  `3 张表 · 双击打开数据`（demo_customers 20 行、demo_orders 60 行、
  demo_products 10 行）。
- 证据日志：`_analysis_tmp/gui_450_review.txt`（`EXIT=0`）。验收 worker 结束时
  打包版进程已退出；本次未额外做“关闭窗口耗时”计时或退出码采集。

### 5.1 打包版桌面截图

六张归档截图均按窗口裁剪为 1850×1018（排除任务栏与窗口外浮层）。命令面板、
搜索 settings 截图的右下角被系统搜狗输入法浮条遮挡的状态栏区域
（x=1635–1850、y=988–1018）用同一会话干净主窗口截图的对应区域回填；
其余区域未改动。原始全屏抓图保留在 `_analysis_tmp/gui_450_pkg_*_full.png`。

![打包版 4.5.0 主窗口](screenshots/gui_acceptance/v4.5.0_pkg_main.png)

![打包版 4.5.0 命令面板](screenshots/gui_acceptance/v4.5.0_pkg_command_palette.png)

![打包版 4.5.0 搜索 settings](screenshots/gui_acceptance/v4.5.0_pkg_palette_search.png)

![打包版 4.5.0 设置对话框](screenshots/gui_acceptance/v4.5.0_pkg_settings.png)

![打包版 4.5.0 未保存查询关闭保护](screenshots/gui_acceptance/v4.5.0_pkg_close_guard.png)

![打包版 4.5.0 表清单](screenshots/gui_acceptance/v4.5.0_pkg_table_list.png)

## 6. 发布与资产

发布动作由 DSH `artifact_release_publish` 按 `release.config.json` 执行：

- 推送 `main` 分支与 `v4.5.0` tag（annotated tag `LightDB Studio v4.5.0`）；
- GitHub Release：<https://github.com/TomJerryGit/lightdb/releases/tag/v4.5.0>
  （`prerelease=true`，标题 `lightdb 4.5.0`）；
- 5 个资产：`LightDB-Studio-Setup-4.5.0.exe`、`LightDB-Studio-4.5.0-win64.zip`、
  `lightdb_studio-4.5.0-py3-none-any.whl`、`release_manifest.json`、
  `SHA256SUMS`；
- 发布说明使用 `docs/RELEASE_NOTES_4.5.0.md` 的 Release 版本（截图链接改为
  GitHub 绝对地址）；发布后按 GitHub API 的资产名称/大小与本地重算 SHA256
  核对（结果记录在会话验收输出中）。

## 7. 边界与备注

- 本次 4.5.0 是 beta、未签名（Authenticode: NotSigned）；SmartScreen 可能
  提示，用户应核对发布说明/SHA256SUMS 中的哈希。
- 4.5.0 的四项功能来自已确认范围的里程碑；对象浏览器、结果区与持久化优化
  留到 4.6.0。
- README 中 4.4.0 及更早版本说明保留为历史记录；`docs/GUI_ACCEPTANCE_V4.5.0`
  与路线图 §20 保留源码桌面复盘，并在文首注明发布日期与最终打包版证据位置。
- 未签名、无自动更新签名验证；未发布 onefile；未改变数据库引擎或安装器流程。
