# 嵌入式最小示例（Track B 探针）

> 用**进程内**的 `Database + Executor` 执行真实 SQL；不启动服务端、不走 MySQL 协议。
> 这不是新 API——只是把现有公开入口用最小方式组合起来。

## 运行

从仓库根目录：

```powershell
python examples/embedded/minimal.py                 # 临时数据目录
python examples/embedded/minimal.py D:\tmp\ldb_demo # 指定数据目录
```

输出：

```
rows: [(1, 'hello')]
data_dir: ...
```

## 在 pytest 里用

```python
import pytest

from lightdb.db.database import Database
from lightdb.sql.executor import Executor


@pytest.fixture()
def db(tmp_path):
    database = Database(str(tmp_path / 'data'))
    executor = Executor(database)
    try:
        yield database, executor
    finally:
        database.shutdown()


def test_roundtrip(db):
    _database, executor = db
    executor.execute_sql('CREATE TABLE t (id INT PRIMARY KEY)', {})
    executor.execute_sql('INSERT INTO t VALUES (1)', {})
    rows = executor.execute_sql('SELECT id FROM t', {})['rows']
    assert rows == [(1,)]
```

## 边界（如实）

- **单进程**：同一数据目录只允许一个进程打开；跨进程/多客户端请用服务端
  （`python -m lightdb.main --host 127.0.0.1`）。
- **不是内存库**：会创建 WAL/binlog/页文件；临时目录请自行清理。
- **持久性档位**：autocommit 掉电可能丢尾部；需要掉电不丢请用显式事务
  （COMMIT 会 fsync），详见 [DURABILITY_MATRIX](../../docs/DURABILITY_MATRIX.md)。
- **认证/权限**：嵌入式调用不经过 MySQL 用户认证；不要把它当作多租户隔离边界。
- 每个进程请只创建一个 `Database` 实例并复用；不要并发打开同一目录。

## 为什么先做这个

D1 赛道决策缺少真实用户信号（用户明确不再收集）；按路线图预设规则先做
**小范围、可回退**的嵌入式/测试替身验证。这个示例只依赖现有公开 API，
不改变产品形态，失败也不会污染主路径。
