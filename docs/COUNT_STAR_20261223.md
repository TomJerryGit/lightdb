# COUNT(*) 首次查询缓存与旧并行路径修复（2026-12-23）

## v4.0.10 基线

- 默认 OLAP 的纯 `COUNT(*)` 已改为 `Table.count_visible()` 单遍 BTree
  行头可见性扫描；200k 22.57s→3.334s。
- 2.65M >10 分钟 → 首次 302.284s；写入 `.btstats.visible_count` 后
  clean reopen 0.059s。
- 但首次（无缓存）仍慢；且 `LIGHTDB_OLAP_DISPATCH=0` 的旧并行路径
  仍会计入 DELETE 墓碑（200k 返回 205,429，应为 205,405）。

## v4.0.11 修改

### 1. 可见计数增量维护

- 新建空表 `visible_count = 0`；clean open 从 `.btstats.visible_count` 读取。
- autocommit INSERT 成功：+n；autocommit DELETE 成功：−n；
  autocommit UPDATE：可见行数不变，保留缓存。
- 显式事务 / ROLLBACK / SAVEPOINT 回滚：缓存失效（避免用旧快照计数）。
- 崩溃恢复快路径成功：按
  `hint_visible + committed INSERT − committed DELETE` 重算缓存；
  完整重建或失败时保持未知（下次 COUNT 单遍计算）。
- TRUNCATE 后置 0；VACUUM 不改可见行数，保留缓存。
- `.btstats` 继续持久化 `visible_count`；任意写路径后缓存不再持久化旧值。

### 2. 旧并行 COUNT 路径修复

`_parallel_count()`（仅 OLAP dispatch 关闭/阈值回退时走）不再用
`TableColumnView` 按索引项（含墓碑）计数；改为调用 `count_visible()`。
保留 `parallel_queries` 统计键以兼容既有测试。

## 当前实测

### 2.65M（clean reopen，已有 visible_count）

- open：0.265s
- **首次 `COUNT(*)`（OLAP）：0.186s**，结果 **2,651,589**
- `LIGHTDB_OLAP_DISPATCH=0`：**0.001s**，结果 2,651,589
- `.btstats.visible_count=2651589`，`btree_count=2651613`

### 200k（含 24 个墓碑）

- 默认 OLAP 与 `LIGHTDB_OLAP_DISPATCH=0` 均返回 205,405；
- 旧路径有缓存时 0.146s；无缓存时 `count_visible` 单遍扫描（测试覆盖）。

### 新写入表

- 2100 行 autocommit 写入后 `_visible_count_cache=2100`；
- 测试中 monkeypatch `BTree.scan` 抛错，首次 `COUNT(*)` 仍返回 2100
  （证明增量缓存；OLAP 开/关两种路径均覆盖）。

## 回归测试

`tests/test_count_visible_fast.py` 新增/覆盖：

- DELETE/UPDATE 可见性排除墓碑；
- 缓存持久化 + clean reopen；
- DELETE/INSERT 后递增/递减；
- 首查不触发 `BTree.scan`；
- `LIGHTDB_OLAP_DISPATCH=0` 无缓存时也排除墓碑；
- 显式事务内 COUNT 可见自己未提交插入；ROLLBACK 后恢复。

## 剩余限制

- **v4.0.11 之前创建且没有 `.btstats.visible_count` 的表**，首次 COUNT
  仍需要一次 `count_visible` 扫描；之后会缓存。
- 带显式写事务时 COUNT 不走缓存（语义正确优先）；事务期间/之后缓存可能
  未知。
- 冷数据 2.65M 的单遍扫描约 5 分钟，根因是 11.6GB 堆页访问；删除/更新
  频繁的大表建议定期 VACUUM，但 VACUUM 不会创建 visible_count。
