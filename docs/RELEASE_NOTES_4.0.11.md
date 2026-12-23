# LightDB 4.0.11 发布说明（2026-12-23）

**类型**：beta 补丁版（免费 / 单机 / **未签名**）  
**定位**：本地优先的 MySQL 兼容数据库 + LightDB Studio GUI；**不适合关键业务生产库**。

## 亮点 1：COUNT(*) 首次查询也走缓存

- 可见行计数改为增量维护：
  - 新建空表从 0 开始；
  - autocommit INSERT 成功 +n、DELETE 成功 −n；
  - UPDATE 可见行数不变，保留缓存；
  - 显式事务/ROLLBACK/SAVEPOINT 回滚使缓存失效；
  - 崩溃恢复快路径按 `hint_visible + committed INSERT − committed DELETE`
    重算；完整重建/失败时保持未知。
- `.btstats.visible_count` 持久化；clean reopen 读取。
- 2.65M clean reopen 首次 `COUNT(*)`：
  - 默认 OLAP：**0.186s**；
  - `LIGHTDB_OLAP_DISPATCH=0`：**0.001s**；
  - 结果 **2,651,589**（btstats.visible_count 已存在）。
- 2100 行新表测试中 monkeypatch `BTree.scan` 抛错，首次 COUNT 仍返回
  2100，证明增量缓存路径不依赖扫描。

## 亮点 2：修复 LIGHTDB_OLAP_DISPATCH=0 旧 COUNT 路径

- 旧并行 `TableColumnView` 按 BTree 索引项计数，会把 DELETE 墓碑计入，
  200k 返回 205,429（应 205,405）；
- 现统一调用 `Table.count_visible()`；200k 默认/关闭 OLAP 均返回
  205,405，有缓存时 0.146s；保留 `parallel_queries` 统计键兼容测试。

## 亮点 3：恢复快路径回退自动化测试

新增 `tests/test_recovery_fastpath_fallback.py`（4 passed）：

1. BTree 计数校验失败 → 回退 `_rebuild_index_after_recovery`；
2. UPDATE 目标不在 BTree（低层删除索引项）→ 回退全堆
   `_build_recovery_heap_index`，不走 BTree 索引；
3. 同事务 `BEGIN → INSERT → UPDATE → COMMIT` 后崩溃恢复正确；
4. 多表（t1 插入/删除、t2 更新）WAL 恢复正确。

`tests/test_count_visible_fast.py` 追加：

- 首次 COUNT 不触发 `BTree.scan`；
- 旧路径无缓存时也排除墓碑；
- 显式事务内可见自己未提交插入，ROLLBACK 后缓存失效并恢复。

相关文档：[COUNT_STAR_20261223](COUNT_STAR_20261223.md)、
[RECOVERY_FASTPATH_TESTS_20261223](RECOVERY_FASTPATH_TESTS_20261223.md)。

## 产物

| 产物 | 大小 | SHA256 |
|---|---:|---|
| `dist/installer/LightDB-Studio-Setup-4.0.11.exe` | 63,322,507 B | `0E70224FCE1B7323A08C4C0A4FA159ED04A25C9FC9E00A4BFB261801FC79A016` |
| `dist/release/LightDB-Studio-4.0.11-win64.zip` | 88,146,518 B | `A4135C783E62AFD30845D2BE1F80083E3DB5176201FC138E7C27D9C09137F140` |
| `dist/release/lightdb_studio-4.0.11-py3-none-any.whl` | 1,700,897 B | `61C6B68D6EF59FB78CFCD49517F0D9E2F0730905ECBC7BA7BC611D75CC0643BD` |

## 验证

```text
Studio 打包版 --smoke：PASS
4.0.11 --smoke-payload：silent_install / installed_exe / exe_smoke PASS
COUNT / 缓存 / 回退测试：10 passed
全量：2295 passed, 45 skipped, 1 xfailed, 2 failed
  （已知 GUI 异步时序用例 test_truncation_and_load_more /
   test_truncated_result_keeps_p0_sort_and_filter；单用例运行通过）
2.65M COUNT(*) 首次（clean reopen）：OLAP 0.186s；OLAP 关闭 0.001s
docs/claims：PASS
```

4.0.8 完整桌面安装/升级验收通过；4.0.11 只做安装载荷冒烟，未重新
完整桌面安装复验。安装包仍为**未签名 beta**。

## 已知限制

- **v4.0.11 之前创建且没有 `.btstats.visible_count` 的表**，首次 COUNT
  仍需要一次 `count_visible` 扫描；之后缓存。
- 显式写事务期间 COUNT 不走缓存（优先保证快照语义正确）。
- 2.65M 混合/纯 INSERT 恢复快路径分别约 5.6s；回退路径仍可能约 4.8 分钟。
- 2.65M 混合测试与回退测试是进程强制终止，不是断电测试。
- 1h/20min soak 不等价于 24h soak；24h 未执行。
- 10M 未验证；安装包未签名；无代码签名证书。
