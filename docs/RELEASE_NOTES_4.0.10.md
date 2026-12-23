# LightDB 4.0.10 发布说明（2026-12-22）

**类型**：beta 补丁版（免费 / 单机 / **未签名**）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

## 亮点 1：混合 WAL/undo 恢复从约 4.8 分钟降到 5.6 秒

- 新增 `crash_recovery_test.py --mode mixed`：已提交 + 未提交事务各做
  INSERT/UPDATE/DELETE，强杀后恢复并逐行校验。
- 混合 BTree 校验快路径：
  - btstats hint 有效、UPDATE/DELETE 目标都能在 BTree 中找到时，
    从 BTree 版本链构建本次 WAL 所需的堆索引，跳过 11GB 全堆扫描；
  - 恢复后校验 `BTree count = hint + committed INSERT 数` 且全扫描严格
    有序；通过则跳过整树重建，失败自动回退完整重建。
- 实测（2.65M 数据）：WAL committed 24 / loser 24，gate PASS；
  恢复 open **288.907s → 5.633s**；clean reopen 0.090s。
- 200k 混合对照：**8.721s → 0.870s**。

## 亮点 2：SELECT COUNT(*) 默认路径大幅提速

- 根因：OLAP 的 COUNT(*) 分派原先把首列所有行（含 JSON）加载出来，
  2.65M 上超过 10 分钟。
- 修复：纯 COUNT(*) 改为 `Table.count_visible()` 单遍 BTree 行头扫描，
  按 read_view 判可见性并排除 DELETE 墓碑，不解码 JSON；仍走 OLAP
  分派和列名语义。
- 2.65M：>10 分钟 → **首次 302.284s**；结果 2,651,589 正确。
- 新增 `.btstats.visible_count` 缓存：首次计数后写入，clean reopen
  再查 **0.059s**；任何写/回滚/TRUNCATE/VACUUM/恢复使缓存失效。
- 200k（含 24 个墓碑）：**22.57s → 3.334s**，结果 205,405。

## 上版（4.0.9）已有

- BTree 批量构建、纯 INSERT 恢复快路径；
- 2.65M 纯 INSERT 恢复 6031.9s→5.597s；200k 0.745s；
- LockManager/BufferPool 内存与 Page 复用修复；20min/1h soak 9/9 PASS。

## 产物

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `dist/installer/LightDB-Studio-Setup-4.0.10.exe` | 63,323,424 B | `A45E49D009F7EAC7D01E86C09D8A46C4AB216627F147B8BF1660CABBC0D13D80` |
| `dist/release/LightDB-Studio-4.0.10-win64.zip` | 88,147,702 B | `00EACB3A3ED76FDBFB0F4512E73112CADECC521252CA6236CDD3F8921EF73E40` |
| `dist/release/lightdb_studio-4.0.10-py3-none-any.whl` | 1,700,484 B | `E76A43DB5260173DAE4FA1DAD8CFA0DFD96DB6F59A4C516050DF07EC97921D19` |

## 验证

```text
全量：2289 passed, 45 skipped, 1 xfailed
Studio 打包版 --smoke：PASS
4.0.10 --smoke-payload：silent_install / installed_exe / exe_smoke PASS
2.65M mixed crash recovery：5.633s，gate PASS
200k mixed crash recovery：0.870s，gate PASS
2.65M COUNT(*)：首次 302.284s；缓存后 clean reopen 0.059s
docs/claims：PASS
```

全量/恢复相关回归结果见仓库测试日志；安装包仍为未签名 beta。4.0.8
完整桌面安装/升级验收通过；4.0.10 已做安装载荷冒烟，未重新完整桌面
安装复验。

## 已知限制

- COUNT(*) 首次查询仍需单遍 BTree+堆页扫描（2.65M 约 5 分钟）；
  缓存只保证后续查询/clean reopen 快。根因是首次扫描 11.6GB 堆页。
- 显式设置 `LIGHTDB_OLAP_DISPATCH=0` 时旧并行 COUNT 路径未修复
  （可能计入 DELETE 墓碑项）。
- 混合恢复快路径依赖 BTree 计数/顺序校验；校验失败/目标不在树中
  回退完整堆扫描（2.65M 约 4.8 分钟，功能仍正确）。
- 2.65M 混合测试是进程强制终止，不是断电测试。
- 1h/20min soak 不等价于 24h soak；24h 未执行。
- 10M 未验证；安装包未签名；无代码签名证书。
