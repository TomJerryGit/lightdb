"""最小嵌入式示例：把 LightDB 当进程内数据库嵌入脚本/测试。

直接使用公开 API（``Database`` + ``Executor``），不启动服务端、不经过 MySQL
协议。适合“给一个脚本/测试一个真实 SQL 引擎”的场景。

注意：
* 嵌入式仍会创建真实数据目录（WAL/binlog/页文件），不是纯内存库；
* 同一数据目录**只允许一个进程**打开（跨进程请用 MySQL 协议服务端）；
* 退出前调用 ``db.shutdown()``，确保审计/元数据落盘。

运行：
    python examples/embedded/minimal.py            # 用临时目录
    python examples/embedded/minimal.py <data_dir>
"""
import sys
import tempfile

from lightdb.db.database import Database
from lightdb.sql.executor import Executor


def run(data_dir: str):
    """建表、写入、查询，返回结果行；异常向上抛，不吞错。"""
    db = Database(str(data_dir))
    executor = Executor(db)
    try:
        executor.execute_sql(
            'CREATE TABLE IF NOT EXISTS demo (id INT PRIMARY KEY, v VARCHAR(32))',
            {})
        executor.execute_sql("INSERT INTO demo VALUES (1, 'hello')", {})
        result = executor.execute_sql(
            'SELECT id, v FROM demo ORDER BY id', {})
        if result.get('type') != 'resultset':
            raise RuntimeError(f'查询失败: {result}')
        return result['rows']
    finally:
        db.shutdown()


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    data_dir = argv[0] if argv else tempfile.mkdtemp(
        prefix='lightdb_embedded_')
    print('rows:', run(data_dir))
    print('data_dir:', data_dir)
    return 0


if __name__ == '__main__':
    sys.exit(main())
