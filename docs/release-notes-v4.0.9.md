# LightDB 4.0.9 发布说明（2026-12-22）

**类型**：beta 补丁版（免费 / 单机 / 未签名）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

## 亮点：崩溃恢复从约 100 分钟降到 5.6 秒

- `BTree.bulk_load()`：按主键排序，顺序填满叶子并链接 next，再自底向上
  批量构建内部节点，替代 2.65M 次随机 insert。
- 纯 INSERT WAL 恢复快路径：
  - btstats hint 有效、WAL 全部为 INSERT、无 loser 时启用；
  - 跳过全堆 `_build_recovery_heap_index()`（原会保存约 5GB row bytes）；
  - BTree 全扫描计数与严格顺序校验通过后跳过整树重建；
  - 任一条件不满足或校验失败自动回退完整重建。
- 实测：
  - **2.65M 全规模崩溃恢复：6031.9s → 5.597s**；
    WAL committed 307、行数 2,651,589、clean reopen 0.084s、gate PASS；
  - 200k 纯 INSERT 恢复：15–18s → **0.745s**；
  - 200k 未提交事务 undo：22.321s → **6.457s**，50 个 loser ops
    全部回滚。

## 本版本还包含 4.0.8 的修复

- LockManager `key_conds` 回收，修复 20min soak RSS 从 194.7MB 涨到
  445.4MB 的内存泄漏；BufferPool 安全 Page 复用、`readinto`、bytearray 直写。
- cold-open 首次 INSERT 全堆扫描修复：229s → 0.02s。
- 20min soak 9/9 PASS、1h soak 9/9 PASS（1h：写入 500,497、读取 73,782、
  0 错误；RSS 119.3→116.0MB；重启行数 2,650,912 匹配）。
- 4.0.7 正式安装包已在正常桌面会话通过安装/卸载、4.0.1→4.0.7 升级；
  4.0.8 通过 4.0.7→4.0.8 升级验收。

## 产物

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `dist/installer/LightDB-Studio-Setup-4.0.9.exe` | 63,325,509 B | `4986C9FE1D0AAA7F599E3662845BF96FB94A8B8BF806B9BB30B747DFF40705A8` |
| `dist/release/LightDB-Studio-4.0.9-win64.zip` | 88,141,569 B | `616355C7575B8C9F95FDD967D559135AF5708780EF4F697F718D48E0D8937EA6` |
| `dist/release/lightdb_studio-4.0.9-py3-none-any.whl` | 1,699,006 B | `AE3041FC5582E63C8F62DFADF1A9C347F5C8AD962B1E23F28FF43A930794379E` |

## 验证

```text
全量（恢复优化后）：2286 passed, 45 skipped, 1 xfailed
  另有 1 个已知 GUI 异步时序用例偶发失败；单文件/单用例运行通过
  全量复跑：2285 passed, 46 skipped, 1 xfailed，同一 GUI flake
2.65M crash recovery：5.597s，gate PASS
200k crash recovery：0.745s，gate PASS
200k uncommitted undo：6.457s，gate PASS
Studio 打包版 --smoke：PASS
4.0.9 --smoke-payload：silent_install / installed_exe / exe_smoke PASS
check_docs / check_claims：PASS
```

4.0.9 安装包仍为未签名 beta。4.0.8 的完整桌面安装/升级验收已通过；
4.0.9 已做安装载荷冒烟，完整桌面安装/升级复验本轮未重新执行。

## 已知限制

- **2.65M 混合 WAL（UPDATE/DELETE）与大尺度 loser/undo 恢复尚未验证**；
  快路径仅覆盖纯 INSERT，非纯 INSERT 仍走完整堆索引/重建路径。
- 2.65M 崩溃恢复 5.597s 是纯 INSERT 快路径；回退路径耗时未在 2.65M
  规模验证。
- 1h/20min soak 不等价于 24h soak；24h 尚未执行。
- 200k/2.65M 崩溃测试是进程强制终止，不是断电/掉缓存测试。
- 1M 无 btstats 首次打开仍需 480s；有侧车后 0.5s。
- 安装包未签名；无代码签名证书。
- 10M 未验证。
