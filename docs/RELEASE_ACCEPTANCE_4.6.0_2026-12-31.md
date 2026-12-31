# LightDB 4.6.0 发布验收记录（2026-12-31）

4.6.0 以“对象浏览器、结果区、上下文栏与命令面板收尾”为主题发布：对象浏览器
搜索范围 chip 与当前连接/活动数据库强调、结果区五态/来源/导出入口统一、
上下文栏数据库列表后台加载、命令面板最近使用持久化。实现与里程碑阶段复盘见
[GUI_ACCEPTANCE_V4.6.0_2026-12-31](GUI_ACCEPTANCE_V4.6.0_2026-12-31.md)，
用户发布说明见 [RELEASE_NOTES_4.6.0](RELEASE_NOTES_4.6.0.md)。

## 1. 版本与范围

- 里程碑代码提交 `77f5c75`（`feat: v4.6.0 对象浏览器、结果区、上下文栏与命令面板收尾`）
  实现四项功能，当时版本仍为 4.5.0；发布阶段提交将版本升至 4.6.0，并同步
  发布文档。
- 版本单一来源 `lightdb/__init__.py::__version__ = "4.6.0"`；
  `lightdb_studio/__init__.py` 与 `packaging/installer.iss` 默认值同步为 4.6.0。
- `README.md` 徽章、发布材料、当前状态、wheel 版本说明与 claim C-05 更新到
  4.6.0；`docs/claims.json` 的 C-05 指向 `docs/RELEASE_NOTES_4.6.0.md`。
- `docs/RELEASE_SIGNING.md` 更新为 4.6.0 未签名状态；新增
  `docs/RELEASE_NOTES_4.6.0.md`（及更新通道使用的
  `docs/release-notes-v4.6.0.md`）。
- `docs/DEPLOYMENT.md` 与 `docs/USER_GUIDE.md` 的适用版本/产物名同步到 4.6.0；
  历史版本发布说明、验收与 README 归档保留历史版本号。
- 本次发布不修改数据库引擎与安装器流程，不新增功能面板/快捷键。

## 2. 自动化验证

升版到 4.6.0 后在最终发布代码上连续运行 3 次单进程顺序全量（offscreen，
无 8898 服务；日志 `_analysis_tmp/full_pytest_v460_release_1..3.log`）：

| 轮次 | 结果 | pytest 用时 |
|---|---|---:|
| 1 | 2450 passed, 50 skipped, 1 xfailed, 0 failed | 36:17（2177.72s） |
| 2 | 2450 passed, 50 skipped, 1 xfailed, 0 failed | 37:02（2222.86s） |
| 3 | 2450 passed, 50 skipped, 1 xfailed, 0 failed | 35:24（2124.39s） |

三次均 EXIT=0（`_analysis_tmp/full_pytest_v460_release_summary.txt`），均只有
1 条既有 `test_mysql_connect` 返回非 None 的 pytest 警告；三次都基于同一最终
代码工作树（已升版 4.6.0；随后仅完成文档/截图与发布记录）。

里程碑阶段证据（升版前最终功能代码，提交 `77f5c75`）：

- 新增 6 个测试文件共 61 项：`test_object_tree_scope_4_6_0.py` 6、
  `test_object_tree_emphasis_4_6_0.py` 6、`test_result_states_4_6_0.py` 16、
  `test_result_context_integration_4_6_0.py` 5、
  `test_context_bar_async_4_6_0.py` 12、
  `test_command_recents_persist_4_6_0.py` 16（12 个函数含参数化）。
- 新增文件专项 5 个：**56 passed**（22.83s，`_analysis_tmp/v460_new1.log`）；
  结果区相关合跑：**58 passed**（34.25s，`_analysis_tmp/v460_result2.log`）；
  核心回归：**102 passed**（72.12s，`_analysis_tmp/v460_core1.log`）；
  GUI/对象树等广泛回归：**398 passed**（649.50s，`_analysis_tmp/v460_broad1.log`）。
- 里程碑单次全量：**2448 passed, 50 skipped, 1 xfailed, 2 failed**
  （2924.44s / 48:44，`_analysis_tmp/full_pytest_v460_1.log`）。2 个失败均为
  既有冷启动子进程耗时阈值测试：`test_app_smoke_subprocess_exit_zero`
  （`--smoke` 54.0s > 30s，退出码 0）与 `test_startup_timing_marks`
  （首事件 102.06s > 30s；MainWindow 构造段 4.552s < 5s）。立即单独复跑
  2 项：**2 passed**（32.39s，`_analysis_tmp/v460_fail_rerun1.log`）；
  新增 61 项在里程碑全量中全部通过，未修改或放宽这两个既有测试。

升版后静态门禁（本地，日志 `_analysis_tmp/release_gates_460.log`）：

```text
[docs] root=D:\lightdb_project version=4.6.0，版本/链接/发布说明一致，门禁通过
[claims] total=26 errors=0
[gui-arch] OK: main_window=4475 lines (budget 4500)
[ui-i18n] OK: 0 条硬编码 UI 中文 (baseline 0)
check_theme_hardcodes：未发现深色样式字面量
[screenshots] OK: 11 English baselines
[shell-baseline] OK: 6 shell baselines
[packaging] PASS（引擎包 + Studio/Web + 三个入口 + 版本单一来源 4.6.0）
[workflows] 2 个文件通过
[compileall] rc=0（PYTHONPYCACHEPREFIX=_analysis_tmp/pycache_compile_460）
```

## 3. 构建与产物

构建由 `scripts/release.py --version 4.6.0 --channel beta --base-url
https://github.com/TomJerryGit/lightdb/releases/download/v4.6.0
--no-require-tag --allow-dirty` 串联：`build_studio.py`（PyInstaller onedir +
`--smoke`）→ 便携 zip → `build_installer.py`（Inno Setup 6）→
`make_release_manifest.py` → `verify_release.py --write-sums`。构建在版本升到
4.6.0、但发布文档尚未提交时执行，因此传入 `--allow-dirty`；产物基于最终
4.6.0 功能代码，随后提交、打 tag 并在最终代码上完成发布候选全量。
4.5.0 的发布目录文件（zip/wheel/manifest/SHA256SUMS）已移入
`dist/archive_4.5.0/`，4.5.0 安装包保留用于升级验证。

构建产物（2026-12-31）：

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `LightDB-Studio-Setup-4.6.0.exe` | 63,472,148 B | `41086F90C3686964FB956AA856D1932EC8A63A90B16B2DAB51463FBACFF0EFB5` |
| `LightDB-Studio-4.6.0-win64.zip` | 88,295,444 B | `5CE7EB7288ABF5CDCADC59E4CCAFA5168A4380E736EF8735732C0E8B3F9F6CA0` |
| `lightdb_studio-4.6.0-py3-none-any.whl` | 1,740,884 B | `A6E84AAC058081AA74A50E1DF6AFE2639139F195379867332BD4BFB1AF41CA5A` |

- `dist/studio/LightDB-Studio/LightDB-Studio.exe`：16,611,808 B（SHA256
  `7898B59DFEBE3E5E918D92872ED56CF137561CD1A1D6A42A0BC1419EBA923C06`）；
  构建脚本 `--smoke` 真实启动通过；Inno Setup 6 构建成功
  （`dist/installer/build_report.json` 指向正式安装包，version=4.6.0，
  `artifact_sha256=41086f90…efb5`，未签名）。
- `dist/release/release_manifest.json`：schema=1、channel=beta、version=4.6.0、
  日期 2026-12-31、artifact 为便携 zip 及其 GitHub Release URL/SHA256/大小；
  `SHA256SUMS` 写入 zip 哈希。
- `scripts/verify_release.py --release-dir dist\release --version 4.6.0
  --no-authenticode --write-sums`（release.py 内调用）：**PASS=14 FAIL=0
  WARN=1 SKIP=2 -> PASS**；唯一 WARN 为未签名证书，两个 SKIP 为未查询签名与
  无证书（`_analysis_tmp/release_460.log`）。
- 发布目录另存复核（不带 `--write-sums`，含 wheel）：**PASS=13 FAIL=0
  WARN=1 SKIP=2 -> PASS**（`_analysis_tmp/verify_release_460.log`）。
- wheel 由 `setuptools.build_meta.build_wheel('dist/release')` 基于 4.6.0 源码
  构建（`_analysis_tmp/build_wheel_460.log`）；`scripts/check_packaging.py`
  PASS（引擎包 + Studio/Web + 三个入口 + 版本单一来源 4.6.0；输出见
  `_analysis_tmp/check_packaging_460.log`）。在隔离 venv
  （`_analysis_tmp/release_venv_460`）安装 wheel：pip 日志报告
  `Successfully installed lightdb-studio-4.6.0`（进程在成功输出后仍驻留，已终止；
  `exit=-1` 来自终止），随后
  `lightdb-server --version` 输出 `LightDB 4.6.0`，
  `lightdb-studio-web --help` 输出用法，metadata 版本为 4.6.0
  （`_analysis_tmp/wheel_install_460.log`、`wheel_server_version_460.txt`、
  `wheel_web_help_460.txt`）。
- 5 个资产复制到 `dist/release_assets/v4.6.0/`（安装包、便携 zip、wheel、
  `release_manifest.json`、`SHA256SUMS`）。

## 4. 安装/升级

使用 `_analysis_tmp/run_installer_smoke_ise_generic.py` 在 Medium 完整性
PowerShell ISE 会话中跑真实安装器（复制到 Medium 临时目录，icacls 恢复
Medium 标签前后 SHA256 一致；原发布物字节未修改）：

```text
clean 安装（4.6.0）：10 项全 PASS，44.56s
  silent_install / installed_exe / uninstaller / start_menu_shortcut /
  uninstall_registry / upgrade_version=4.6.0 / exe_smoke /
  silent_uninstall / cleanup_install_dir / cleanup_registry
4.5.0 → 4.6.0 升级：11 项全 PASS，34.29s
  upgrade_from_install + 上述 10 项，升级后 DisplayVersion=4.6.0
安装前/后检查：start_menu_dir_exists=False、uninstall_key_exists=False
ALL_DONE rc=0 results={'clean': 0, 'upgrade': 0}
```

日志/JSON：`_analysis_tmp/installer_smoke_460_ise.log`、
`installer_smoke_460_clean.json`、`installer_smoke_460_upgrade.json`、
`installer_smoke_460_wrapper_exit.txt`（`EXIT=0`）。本版本未单独重跑
`--smoke-payload` 载荷变体；真实安装器的 clean 与升级路径均覆盖了安装、
`--smoke`、卸载与清理。

## 5. 真实桌面（打包版 4.6.0）

使用 Medium 完整性 ISE 会话（`_analysis_tmp/run_gui_460_stage.ps1`）把
`dist/studio/LightDB-Studio` 复制到 `%LOCALAPPDATA%\Temp\LightDB_Studio_460_gui`，
使用独立 profile（由 `_analysis_tmp/gui_profile_460` 复制，连接 8898 演示库
副本；原始 `data_demo` 未改），运行 `gui_460_accept.py`。窗口实际标题为
`LightDB Studio v4.6.0 - 本地 Demo`（`win32gui.GetWindowText`），自动连接成功。

- 初始结果区显示 `就绪` 与空态占位，搜索范围 chip 为 `范围: 表名`；当前连接
  与活动数据库节点高亮可见。
- 执行 `SELECT id, name FROM demo_customers LIMIT 5`（UIA 设置编辑器文本后
  点击“执行”）：结果区显示 `结果来源：本地 Demo / default`、`返回 5 行`；
  “导出”按钮打开菜单，项为 `导出全部结果（CSV）…`、`（JSON）…`、`（SQL）…`。
  首次打包版运行中 UIA 捕获到加载态 `正在执行查询…` 与
  `正在执行查询…\n查询完成后，结果会显示在这里`；最终聚焦复跑未再命中该
  瞬时状态。
- 执行 `SELECT id FROM no_such_table`：UIA 可见错误文本
  `错误 [错误码: 1146    SQLSTATE: 42S02] 错误码  : 1146` 与
  `查询错误  （错误码 1146，SQLSTATE 42S02）`，错误详情含
  `表 no_such_table 不存在`；结果来源仍为 `本地 Demo / default`，错误态
  导出按钮 `is_enabled()=False`。
- 搜索范围菜单可见 `搜索列名（较慢）`、`仅搜索当前连接`；切换到
  `范围: 列名` 并输入 `amount` 后对象树仅显示 `demo_orders`（UIA 树项
  `filter_tree_items=['demo_orders']`）。脚本未从 UIA Text 抓到
  `匹配 1 张表`，该状态由截图可见。
- Ctrl+K 打开命令面板，搜索并执行 `格式化 SQL` 后 profile 的 `settings.json`
  写入 `recent_commands: ['action.format_sql']`；重开命令面板共 `131 项`，
  “最近”分区显示 `格式化 SQL`（`palette_after_recent_items` 亦含该项）。
- 证据日志：`_analysis_tmp/gui_460_review.txt`（`EXIT=0`）；worker 结束时
  打包版进程已退出（`_analysis_tmp/gui_460_cleanup.txt`，`remaining []`）。
  验收脚本对会阻塞 UIA 的菜单类控件改用 Ctrl+K / 鼠标点击 / 切换后关闭
  QMenu 再过滤；前两轮脚本受自动化交互影响，不作为验收证据。

### 5.1 打包版桌面截图

七张归档截图按窗口裁剪为 1850×1018（排除任务栏与窗口外区域）。导出菜单是
独立弹窗、向右超出 Studio 窗口，因此 `v4.6.0_pkg_export_menu.png` 保留
1920×1018，最右侧约 70px 为背景 WPS 侧栏。命令面板与列名搜索截图的右下角
被系统搜狗输入法浮条遮挡的状态栏区域（x=1630–1850、y=988–1018）用同一会话
干净主窗口截图的对应区域回填；其余区域未改动。原始全屏抓图保留在
`_analysis_tmp/gui_460_pkg_*_full.png`。

![打包版 4.6.0 主窗口](screenshots/gui_acceptance/v4.6.0_pkg_main.png)

![打包版 4.6.0 查询结果来源](screenshots/gui_acceptance/v4.6.0_pkg_result_context.png)

![打包版 4.6.0 导出菜单](screenshots/gui_acceptance/v4.6.0_pkg_export_menu.png)

![打包版 4.6.0 列名搜索](screenshots/gui_acceptance/v4.6.0_pkg_scope_columns.png)

![打包版 4.6.0 范围菜单](screenshots/gui_acceptance/v4.6.0_pkg_scope_menu.png)

![打包版 4.6.0 错误态](screenshots/gui_acceptance/v4.6.0_pkg_error_state.png)

![打包版 4.6.0 最近使用](screenshots/gui_acceptance/v4.6.0_pkg_recents.png)

## 6. 发布与资产

发布动作由 DSH `artifact_release_publish` 按
`_analysis_tmp/release_460.config.json` 执行：

- 推送 `main` 分支与 `v4.6.0` tag（annotated tag `LightDB Studio v4.6.0`）；
- GitHub Release：<https://github.com/TomJerryGit/lightdb/releases/tag/v4.6.0>
  （`prerelease=true`，标题 `lightdb 4.6.0`）；
- 5 个资产：`LightDB-Studio-Setup-4.6.0.exe`、`LightDB-Studio-4.6.0-win64.zip`、
  `lightdb_studio-4.6.0-py3-none-any.whl`、`release_manifest.json`、
  `SHA256SUMS`；
- 发布说明使用 `docs/RELEASE_NOTES_4.6.0.md` 的 Release 版本（截图链接改为
  GitHub 绝对地址）；发布后按 GitHub API 的资产名称/大小与本地重算 SHA256
  核对（结果记录在会话验收输出中）。

## 7. 边界与备注

- 本次 4.6.0 是 beta、未签名（Authenticode: NotSigned）；SmartScreen 可能
  提示，用户应核对发布说明/SHA256SUMS 中的哈希。
- 4.6.0 的四项功能来自已确认范围的里程碑；上下文栏数据库缓存不在重连时
  主动失效、`ObjectTree.add_connection` 仍同步读取数据库名、列名搜索自动
  展开时状态栏活动库可能改变，这些既有边界记录在里程碑验收 §6。
- README 中 4.5.0 及更早版本说明保留为历史记录；`docs/GUI_ACCEPTANCE_V4.6.0`
  与路线图 §21 保留源码桌面复盘，并在文首注明发布日期与最终打包版证据位置。
- 未签名、无自动更新签名验证；未发布 onefile；未改变数据库引擎或安装器流程。
