# LightDB 4.0.7 发布说明（2026-12-16）

**类型**：beta 补丁版（免费 / 单机 / 未签名）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

## 亮点

### 1M 打开 profile 与 BTree 侧车

profile（冷盘、无 btstats）：

| 阶段 | 耗时 |
|---|---:|
| `_load` / Table init | 646 s |
| `bt.count()`（`_rebuild_index`） | 296.7 s |
| `_calc_next_pk()` | 348.8 s |
| WAL 恢复 | **0.16 s** |

修复：

- 合并为一次 BTree 扫描同时得到 count/max_pk；
- 干净 close/checkpoint 后写 `<table>.btstats`
  （count/next_pk/root/data_size）；仅 WAL 为空且 root、data-size 匹配时
  信任；pending DDL、WAL 非空、恢复重放会回退或删除侧车；
- 实测：无 btstats 首次打开 **480s**；之后 clean reopen **0.5s**。

### 安装包冒烟

- 生产安装包在当前沙箱静默安装仍失败：安装器无法创建开始菜单目录和
  HKCU 卸载项（Error 5）；**4.0.1 旧安装包同样复现**，属于环境限制。
- 新增 `--smoke-payload`：构建 `SmokeBuild` 变体
  （`Uninstallable=no`、无 Icons），跳过快捷方式/HKCU，验证安装载荷
  与 `--smoke`。4.0.7 结果：silent_install / installed_exe / exe_smoke
  全部 PASS。
- 正式安装包的快捷方式/卸载项仍需在正常桌面会话人工验收。

### 沿用 4.0.5/4.0.6

- 1M 热页点查 P99 1.254ms；index warm 后冷堆页 P50/P99/max
  35.845/116.721/3713.171ms；慢盘目标 P99≤150ms、max≤5s。
- binlog `.binlog_state.json`：1M 旧库首次建状态 18.4s，之后首次 DML/DDL
  初始化 15.5ms。

## 产物

| 产物 | 大小 | SHA256 | 状态 |
|---|---:|---|---|
| `dist/installer/LightDB-Studio-Setup-4.0.7.exe` | 63,311,797 B | `903211B46B435628F554A03EB8C73BCDC2B54683370C65A134C9E05589460C7A` | 已构建；未签名；沙箱静默安装受权限限制 |
| `dist/release/LightDB-Studio-4.0.7-win64.zip` | 88,138,151 B | `ABFA228F2DFD20F049A05FA855C68ECFDFBBFA16D573DCEAB6FE0115326E7053` | 打包版 `--smoke` PASS |
| `dist/release/lightdb_studio-4.0.7-py3-none-any.whl` | 1,696,415 B | `1B0C5802C48A7F80EEA7268533300822C4EF8D2B1CCBCD01813AC1E3218F84DB` | 数据库 + GUI + web |

## 验证

```text
pytest: 2276 passed, 50 skipped, 1 xfailed
打包版 --smoke: PASS
--smoke-payload: PASS（安装载荷/启动）
check_docs / check_claims / repo hygiene: PASS
```

## 已知限制

- 1M 无 btstats 首次打开仍需 480s（单次 BTree 扫描）；有侧车后 0.5s。
- 正式安装包快捷方式/卸载项在当前沙箱未验收；SmokeBuild 仅验证载荷。
- 1M 完整基准冷堆页 P99 116.7ms，原始 50ms 失败记录保留并修订到
  150ms 目标；10M 未验证。
- 安装包未签名。
