# LightDB 4.0.8 发布说明（2026-12-18）

**类型**：beta 补丁版（免费 / 单机 / 未签名）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

## 亮点

### 20 分钟 1M soak：9/9 门禁 PASS

- 10 writers / 2 readers，1200s（含 300s 预热），每 15s 采样；
- 写入 **299,182** 行、读取 50,925 次、**0 错误**；
- checkpoint 653 次；WAL 峰值 **1,013,064 B**；
- binlog 131→153 文件，4.40→5.14GB；
- slowlog 17 条（有界）；
- RSS **118.84→119.54MB**，private 335.18→334.55MB；
- BufferPool 16,384 页，驱逐 403,138，复用 403,137；
- `LockManager.key_conds=0`；
- 重启 0.094s，行数 **2,150,415** 完全匹配；
- 点查 P50/P99/max 20.064 / 208.395 / 1,085.659ms。

根因与修复：

- `LockManager.key_conds` 为每个出现过的行键保留 `Condition`
  且从不回收；autocommit 新主键使对象持续累积，20min 曾让 RSS 从
  194.7MB 涨到 445.4MB。现在无锁且无等待者时回收；`acquire` 持锁
  创建 Condition，避免与回收竞态。
- BufferPool 安全 Page 缓冲复用（`sys.getrefcount` 保护），
  `readinto(page.data)` 读取，bytearray 直接写盘，去掉 4KB 临时拷贝；
  修复前完整 20min soak 的 RSS 门禁 FAIL，v5 通过。
- 完整证据：[SOAK_2026-12-17](SOAK_2026-12-17.md)、
  `benchmarks/soak_1m_20min_20261217.json`。

### cold-open 首次 INSERT 不再全堆扫描

- 重启后 `_last_heap_pid` 元数据丢失，首次 INSERT 会从第 1 页扫描整个
  堆文件；1M 上实测单条 INSERT **229.377s**，期间阻塞读写；
- `.btstats` 持久化 `last_heap_pid`，缺失时从文件尾反向找堆页；
- 修复后 1M 首次 INSERT **0.02s**，open 0.09s。

### 其它修复

- 多线程共享 Executor 时 `_exec_depth` 改为线程局部，修复
  `SlowQueryLog.total=0`。
- binlog 字节采样改为 stat `binlog.*` 文件；新增 20 分钟 soak 脚本
  `scripts/soak_test.py`（指标采样、保护阈值、重启校验、JSON 报告）。
- 沿用 4.0.7：`.btstats` BTree 侧车、binlog 状态文件、安装包
  SmokeBuild / 覆盖升级验收。

## 安装包

- 4.0.7 已在正常桌面会话完成：静默安装、开始菜单快捷方式、HKCU 卸载
  项、`--smoke`、静默卸载、目录/注册表清理、4.0.1→4.0.7 覆盖升级。
- 4.0.8 已在正常桌面会话完成完整验收（4.0.7→4.0.8 覆盖升级）：
  静默安装、主程序/卸载器、开始菜单快捷方式、HKCU 卸载项、
  `DisplayVersion=4.0.8`、`--smoke`、静默卸载、目录/注册表清理全部 PASS；
  记录见 [INSTALLER_ACCEPTANCE_2026-12-18](INSTALLER_ACCEPTANCE_2026-12-18.md)。
- `--smoke-payload`（安装载荷 + exe `--smoke`）PASS。
- 安装包未签名；没有代码签名证书，SmartScreen 可能告警。

## 产物

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `dist/installer/LightDB-Studio-Setup-4.0.8.exe` | 63,321,898 B | `F938A3F090FB6B77A352CCB7833514F68544DD2198ACBE9F7C7DA461A672014E` |
| `dist/release/LightDB-Studio-4.0.8-win64.zip` | 88,140,886 B | `4877745DDA13A1FC6B03625A5451E51DEB478E352F19AE4B74EEB807EF2A2DF4` |
| `dist/release/lightdb_studio-4.0.8-py3-none-any.whl` | 1,697,723 B | `6A7731ABD2114923872234DB5E7756C8D1865BA04303255A1C9341839D3730B1` |

## 验证

```text
全量：2285 passed, 45 skipped, 1 xfailed
Studio 打包版 --smoke：PASS
4.0.8 --smoke-payload：silent_install / installed_exe / exe_smoke PASS
20min soak：9/9 gate PASS
1h soak：9/9 gate PASS（500,497 写入 / 73,782 读取 / 0 错误）
200k crash recovery：2/2 PASS（两次 TerminateProcess，恢复后行数/连续 ID 正确）
200k uncommitted undo：1/1 PASS（50 个 loser ops 全部回滚）
2.65M full crash recovery：优化后恢复 open 5.597s（优化前 6031.9s）
check_docs / check_claims / repo hygiene：PASS
```

全量首轮曾出现 1 次 `test_truncated_result_keeps_p0_sort_and_filter`
偶发失败；该文件连续 5 次与全量复跑均通过，未复现。

## 已知限制

- 1h/20 分钟 soak 是快速稳定性测试，**不等价于 24h soak**；24h 尚未执行。
- v5 数据目录在 1h soak 后已达到 2,650,912 行；不再是 1M 数据；
  后续 1M 基准应使用独立目录。
- 200k crash recovery 是进程强制终止测试，不是断电/掉缓存测试；
  恢复 open 约 18s（WAL 使 btstats 失效后的回退扫描），clean reopen 约 0.09s。
  详见 [SOAK_1H_20261218](SOAK_1H_20261218.md) 与
  [CRASH_RECOVERY_20261218](CRASH_RECOVERY_20261218.md)。
- 2.65M 全规模崩溃恢复已优化：`BTree.bulk_load()` 排序批量构建 +
  纯 INSERT 的 BTree 校验快路径；恢复 open **6031.9s→5.597s**，
  clean reopen 0.084s。200k 纯 INSERT 0.745s；未提交 undo 6.457s。
  详见 [CRASH_RECOVERY_FULL_20261221](CRASH_RECOVERY_FULL_20261221.md)。
- 1M 无 btstats 首次打开仍需 480s（单次 BTree 扫描）；有侧车后 0.5s。
- 安装包未签名；无代码签名证书。
- 10M 未验证。
