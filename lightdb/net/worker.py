"""
Worker 进程

接线后的职责：
- 从 Master 的共享内存里打开统计中心（只读统计用，不持有存储）
- 通过「执行请求队列 + 本 Worker 专属的响应队列」调用 Master 执行 SQL
- 无 SO_REUSEPORT 的平台（Windows）：从自己的连接队列取出 Master 交接过来的
  连接（句柄用 socket.share / fromshare 跨进程传递），每个连接一个线程处理
- 有 SO_REUSEPORT 的平台：Worker 自行 bind 同一端口并 accept

重要：Worker **不直接打开数据库文件**。多进程各自打开同一份文件型存储会各自
持有 BufferPool 页缓存与 BTree root，交叉写回必然损坏数据。
"""
import os
import signal
import socket
import sys
import threading
import time
from queue import Empty as QueueEmpty
from typing import Optional

from .listener import create_listener, HAS_REUSEPORT
from ..logger import logger


def build_worker_ssl_context(config: dict):
    """多进程 worker 的 TLS 上下文（2026-12-02）。

    多进程下 TLS 由各 worker 自行 wrap；自动生成的证书路径不会回写配置，
    因此**必须显式配置** `ssl_cert`/`ssl_key`。证书不可用返回 None（由
    主进程启动告警提示），不在 worker 内静默生成/猜测证书。
    """
    cfg = dict(config or {})
    if not cfg.get('ssl_enabled'):
        return None
    cert = str(cfg.get('ssl_cert') or '')
    key = str(cfg.get('ssl_key') or '')
    if not cert or not key or not os.path.exists(cert) or not os.path.exists(key):
        return None
    try:
        import ssl
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(certfile=cert, keyfile=key)
        return ctx
    except (OSError, ValueError) as exc:
        logger.warn(f'worker TLS 证书加载失败（多进程不会协商 TLS）: {exc}')
        return None

IS_WINDOWS = sys.platform == 'win32'


# ==================== RPC 客户端 ====================

class RPCError(RuntimeError):
    pass


class _RPCClient:
    """Worker 侧的请求/响应客户端。

    请求发到共享的 exec_queue，响应从 **本 Worker 专属** 的 resp_queue 回来，
    因此多线程并发调用不会串包；响应线程按 req_id 唤醒等待者。
    """

    def __init__(self, exec_queue, resp_queue, worker_id: int):
        self.exec_queue = exec_queue
        self.resp_queue = resp_queue
        self.worker_id = worker_id
        self._lock = threading.Lock()
        self._seq = 0
        self._pending = {}
        self._alive = True
        self._reader = threading.Thread(
            target=self._read_loop, daemon=True,
            name=f'worker-{worker_id}-rpc')
        self._reader.start()

    def call(self, kind: str, payload=None, timeout: float = 60.0):
        with self._lock:
            self._seq += 1
            req_id = self._seq
            slot = {'event': threading.Event(), 'value': None}
            self._pending[req_id] = slot

        try:
            self.exec_queue.put(
                (req_id, self.worker_id, kind, payload))
        except Exception as e:
            self._pending.pop(req_id, None)
            raise RPCError(f'发送请求失败: {e}')

        if not slot['event'].wait(timeout):
            self._pending.pop(req_id, None)
            raise RPCError(
                f'等待 Master 响应超时({timeout:.0f}s): {kind}')

        self._pending.pop(req_id, None)
        return slot['value']

    def _read_loop(self):
        while self._alive:
            try:
                item = self.resp_queue.get(timeout=0.5)
            except QueueEmpty:
                continue
            except (EOFError, OSError, ValueError):
                # Master 退出、响应队列关闭
                self._alive = False
                break
            except Exception:
                continue
            try:
                req_id, ok, value = item
            except Exception:
                continue
            slot = self._pending.get(req_id)
            if slot is None:
                # 已超时放弃的请求，忽略
                continue
            slot['value'] = (ok, value)
            slot['event'].set()

    def close(self):
        self._alive = False


# ==================== 代理对象 ====================

class RemoteExecutor:
    """把 execute() 转发给 Master 的 Executor"""

    def __init__(self, rpc: _RPCClient):
        self.rpc = rpc
        self.stats = {}

    def execute(self, parsed, session):
        try:
            ok, result = self.rpc.call(
                'execute', (parsed, session), timeout=60.0)
        except RPCError as e:
            return {'type': 'error', 'code': 1105,
                    'message': str(e)[:200]}
        if not ok:
            if isinstance(result, dict):
                return result
            return {'type': 'error', 'code': 1105,
                    'message': str(result)[:200]}
        return result

    # ---------- 权限：转发给 Master 执行器（唯一真相源） ----------
    #
    # 2026-12-01 审计 P1-1.2：worker 此前没有 check_access / is_admin_session，
    # server 的 `_access_error_packet` 缺失时 return None（放行）、
    # `_session_is_admin` 缺失时 return True（管理员）——多进程下任意登录
    # 用户可 SHOW PROCESSLIST 看他人 SQL、KILL 他人连接、枚举全库元数据。
    # 这里把两项检查通过 RPC 交给 Master 的执行器，不复制权限逻辑。

    @staticmethod
    def _session_scalars(session):
        if not isinstance(session, dict):
            return {}
        return {key: session.get(key)
                for key in ('user', 'host', 'database')
                if key in session}

    def check_access(self, session, priv, database=None, table=None):
        payload = (self._session_scalars(session), priv, database, table)
        try:
            ok, err = self.rpc.call('check_access', payload, timeout=15.0)
        except RPCError as e:
            return {'code': 1044, 'sqlstate': '42000',
                    'message': f'Access denied (master unavailable: {e})'}
        if ok:
            return err
        return {'code': 1044, 'sqlstate': '42000', 'message': 'Access denied'}

    def is_admin_session(self, session) -> bool:
        try:
            ok, value = self.rpc.call(
                'is_admin', self._session_scalars(session), timeout=15.0)
        except RPCError:
            return False
        return bool(ok and value)


class RemoteTable:
    """表结构的最小投影（供 handler 读取 .cols）"""

    def __init__(self, name: str, cols: list):
        self.name = name
        self.cols = cols or []


class RemoteDB:
    """把只读元数据（用户表 / 表结构 / 库名）从 Master 同步过来的代理

    handler 会用到的接口：users / tables / autocommit，以及
    `database_names()` / `visible_table_names(db)`（P0-B：此前缺失，
    导致 Worker 上 `SHOW TABLES` 报 1049 "No database selected"）。
    """

    def __init__(self, rpc: _RPCClient, data_dir: str = ''):
        self.rpc = rpc
        self.data_dir = data_dir
        self.users = {}
        self.tables = {}
        self.autocommit = True
        self._db_names = []
        self._visible_tables = {}
        self._last_user_refresh = 0.0

    def refresh(self, timeout: float = 15.0) -> bool:
        ok, snap = self.rpc.call('snapshot', None, timeout=timeout)
        if not ok or not isinstance(snap, dict):
            return False
        self.users = snap.get('users') or {}
        self.tables = {
            name: RemoteTable(name, meta.get('cols', []))
            for name, meta in (snap.get('tables') or {}).items()
        }
        self.autocommit = bool(snap.get('autocommit', True))
        self._db_names = [str(n) for n in (snap.get('database_names') or [])]
        raw_visible = snap.get('visible_tables') or {}
        self._visible_tables = {
            str(db): [str(t) for t in names]
            for db, names in raw_visible.items()
        }
        return True

    def get_user(self, username: str):
        """取用户；未知用户时触发一次**节流**的元数据刷新。

        2026-12-03：多进程下 `CREATE USER` 后立即登录，worker 的 5s 周期
        快照可能还没同步到新用户，导致合法用户被判 1045。这里在"查不到"
        时主动刷新一次（≥1s 节流，避免被枚举打爆 RPC）。
        """
        user = self.users.get(username)
        if user is not None or not username:
            return user
        now = time.time()
        if now - self._last_user_refresh >= 1.0:
            self._last_user_refresh = now
            try:
                self.refresh(timeout=5.0)
            except Exception:                     # pragma: no cover - 防御
                pass
        return self.users.get(username)

    # ---- handler 元数据接口（与 Database 同名同语义） ----

    def database_names(self):
        """真实库名列表（Master 快照；未同步到之前按空列表，不编造）"""
        return list(self._db_names)

    def visible_table_names(self, db_name):
        """某库下可见表名（真实表 + information_schema 虚拟表，来自快照）"""
        names = self._visible_tables.get(str(db_name))
        if names is None:
            # 快照未覆盖该库时回退到真实表名（不把别的库的表混进来）
            return list(self.tables)
        return list(names)


# ==================== Worker 入口 ====================

def worker_main(worker_id: int, config: dict,
                shared_state: dict = None):
    """Worker 进程入口"""
    logger.info(
        f"[Worker-{worker_id}] 启动 PID={os.getpid()}")

    if shared_state is None:
        shared_state = {}

    host = config.get('host', '127.0.0.1')
    port = int(config.get('port', 8888))

    # 忽略 SIGINT（由 Master 统一管理）
    try:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
    except Exception:
        pass

    listener = None
    sock = None
    rpc = None
    stats_hub = None

    try:
        # ---------- 与 Master 建立 RPC ----------
        exec_queue = shared_state.get('exec_queue')
        resp_queues = shared_state.get('resp_queues') or []
        if exec_queue is None or worker_id >= len(resp_queues):
            logger.error(
                f"[Worker-{worker_id}] 缺少 RPC 队列，退出")
            return
        rpc = _RPCClient(exec_queue, resp_queues[worker_id], worker_id)

        # 等 Master 就绪（执行服务线程先于 Worker 启动，通常一次即通）
        for attempt in range(30):
            try:
                ok, _ = rpc.call('ping', None, timeout=5.0)
                if ok:
                    break
            except RPCError:
                pass
            time.sleep(0.5)
        else:
            logger.error(
                f"[Worker-{worker_id}] 无法连接 Master 执行服务")
            return

        # ---------- 元数据 / 统计 ----------
        data_dir = config.get('data_dir', 'data')
        remote_db = RemoteDB(rpc, data_dir)
        for attempt in range(3):
            try:
                if remote_db.refresh():
                    break
            except RPCError as e:
                logger.warn(
                    f"[Worker-{worker_id}] 元数据快照失败"
                    f"（第 {attempt + 1} 次）: {e}")
            time.sleep(0.5)
        else:
            logger.warn(
                f"[Worker-{worker_id}] 元数据快照获取失败，"
                f"登录校验可能失败")

        # 元数据快照只在启动时拉一次的话，别的 Worker 上执行的 DDL
        # 在本进程的 SHOW TABLES / SHOW COLUMNS 里看不到，因此定期刷新
        _start_snapshot_refresher(worker_id, remote_db)

        stats_hub = _open_stats_hub(shared_state)

        # 连接准入（多进程）：2026-12-01 审计 P1-1.1。闸门在 Worker 的
        # 每个连接线程里、握手之前执行；计数状态由 Master 创建并共享。
        try:
            from .admission import gate_from_shared_state
            admission = gate_from_shared_state(shared_state)
        except Exception as e:                    # pragma: no cover - 防御
            logger.warn(f"[Worker-{worker_id}] 构造准入闸门失败: {e}")
            admission = None

        ctx = {
            'config': config,
            'db': remote_db,
            'executor': RemoteExecutor(rpc),
            'stats_hub': stats_hub,
            'rpc': rpc,
            'data_dir': data_dir,
            'admission': admission,
        }

        # 上报就绪（Master 的 WorkerPool 依赖这个信号）
        ready_queue = shared_state.get('ready_queue')
        if ready_queue is not None:
            try:
                ready_queue.put(worker_id)
            except Exception:
                pass

        # ---------- 主循环 ----------
        if HAS_REUSEPORT:
            listener = create_listener(host, port, mode='reuseport')
            sock = listener.bind()
            _accept_loop(worker_id, sock, ctx, shared_state)
        else:
            _queue_loop(worker_id, ctx, shared_state)

    except KeyboardInterrupt:
        pass
    except Exception as e:
        logger.error(f"[Worker-{worker_id}] 异常: {e}")
        import traceback
        logger.error(traceback.format_exc())
    finally:
        if rpc is not None:
            rpc.close()
        if listener is not None:
            try:
                listener.close()
            except Exception:
                pass
        if stats_hub is not None:
            try:
                stats_hub.close()
            except Exception:
                pass
        logger.info(f"[Worker-{worker_id}] 退出")


def _start_snapshot_refresher(worker_id: int, remote_db: 'RemoteDB',
                              interval: float = 5.0):
    """后台定期刷新元数据快照（用户表 / 表结构）

    只捕获异常、不写日志：避免守护线程在解释器关闭阶段去写 stdout。
    """
    def loop():
        while True:
            time.sleep(interval)
            try:
                remote_db.refresh(timeout=10)
            except Exception:
                pass

    threading.Thread(
        target=loop, daemon=True,
        name=f'worker-{worker_id}-meta').start()


def _open_stats_hub(shared_state: dict):
    """打开 Master 创建的统计中心（只读打开，不重置计数）"""
    name = shared_state.get('stats_name')
    if not name:
        return None
    try:
        from ..cluster.stats_hub import StatsHub
        return StatsHub(
            name=name,
            worker_count=shared_state.get('worker_count', 1),
            create=False,
            shm_dir=shared_state.get('shm_dir'))
    except Exception as e:
        logger.warn(f"打开统计中心失败: {e}")
        return None


# ==================== 接受循环 ====================

def _accept_loop(worker_id: int, sock, ctx: dict, shared_state: dict):
    """SO_REUSEPORT 模式：Worker 自行 accept"""
    sock.settimeout(1.0)
    stats_hub = ctx.get('stats_hub')

    last_check = time.time()
    while True:
        if time.time() - last_check > 3.0:
            last_check = time.time()
            if _master_gone(shared_state):
                logger.warn(
                    f"[Worker-{worker_id}] Master 已退出，Worker 随之退出")
                break
        try:
            conn, addr = sock.accept()
        except socket.timeout:
            continue
        except OSError:
            break
        except Exception as e:
            logger.warn(f"[Worker-{worker_id}] accept 异常: {e}")
            time.sleep(0.1)
            continue

        _count_connection(stats_hub, worker_id)
        threading.Thread(
            target=_handle_connection,
            args=(worker_id, conn, addr, ctx),
            daemon=True).start()


def _queue_loop(worker_id: int, ctx: dict, shared_state: dict):
    """Master 交接模式：从自己的连接队列取连接"""
    conn_queues = shared_state.get('conn_queues') or []
    if worker_id >= len(conn_queues):
        logger.warn(
            f"[Worker-{worker_id}] 无 conn_queue，退出")
        return
    conn_queue = conn_queues[worker_id]
    stats_hub = ctx.get('stats_hub')

    logger.info(f"[Worker-{worker_id}] 等待 Master 分发连接")

    last_check = time.time()
    while True:
        # 定期确认 Master 还在（避免父进程被强杀后变成孤儿进程）
        if time.time() - last_check > 3.0:
            last_check = time.time()
            if _master_gone(shared_state):
                logger.warn(
                    f"[Worker-{worker_id}] Master 已退出，Worker 随之退出")
                break

        try:
            item = conn_queue.get(timeout=1.0)
        except QueueEmpty:
            continue
        except (EOFError, OSError, ValueError) as e:
            # Master 进程已退出，队列被关闭：直接退出，避免空转成孤儿进程
            logger.warn(
                f"[Worker-{worker_id}] 连接队列已关闭 ({e})，退出")
            break
        except Exception:
            continue

        if item is None:
            break

        try:
            payload, addr = item
        except Exception:
            continue

        try:
            conn = _materialize(payload)
        except Exception as e:
            logger.warn(f"[Worker-{worker_id}] 连接重建失败: {e}")
            continue

        _count_connection(stats_hub, worker_id)
        threading.Thread(
            target=_handle_connection,
            args=(worker_id, conn, addr, ctx),
            daemon=True).start()


def _materialize(payload):
    """把队列里的连接句柄还原成 socket

    Windows 下传递的是 socket.share() 的字节，POSIX 下直接是 socket 对象。
    """
    if isinstance(payload, (bytes, bytearray, memoryview)):
        return socket.fromshare(bytes(payload))
    return payload


def _process_alive(pid) -> bool:
    """Master 是否还活着

    子进程自己也持有队列的写端，所以父进程被强杀时管道不会 EOF，
    必须主动检查父进程存活，否则 Worker 会变成孤儿进程空转。
    无法判断时返回 True（宁可多跑也不误杀）。
    """
    if not pid:
        return True
    try:
        import psutil
        return psutil.pid_exists(int(pid))
    except Exception:
        return True


def _master_gone(shared_state: dict) -> bool:
    return not _process_alive(shared_state.get('master_pid'))


def _count_connection(stats_hub, worker_id: int):
    if stats_hub is None:
        return
    try:
        stats_hub.report(worker_id, 'connections')
    except Exception:
        pass


# ==================== 连接处理 ====================

def _handle_connection(worker_id: int, conn, addr, ctx: dict):
    """处理单个连接（先过准入闸门，再握手）"""
    from .server import MySQLHandler

    gate = ctx.get('admission')
    if gate is not None:
        reject = gate.try_admit(conn, addr)
        if reject is not None:
            _send_admission_reject(conn, reject)
            try:
                conn.close()
            except Exception:
                pass
            return

    class _FakeRequest:
        """模拟 socketserver 的 request 接口"""
        def __init__(self, sock):
            self._sock = sock

        def recv(self, n):
            return self._sock.recv(n)

        def sendall(self, data):
            return self._sock.sendall(data)

        def close(self):
            try:
                self._sock.close()
            except Exception:
                pass

        def __getattr__(self, name):
            return getattr(self._sock, name)

    class _FakeServer:
        """模拟 socketserver 的 server 接口"""
        def __init__(self, c):
            self.db = c.get('db')
            self.executor = c.get('executor')
            self.config = _ConfigAdapter(c.get('config') or {})
            self.start_time = time.time()
            # MySQLHandler 可能引用的可选字段
            self.query_cache = None
            self.pool = None
            self.ssl_mgr = None
            # 2026-12-01 审计 P1-1.1：此前硬编码 False，多进程下
            # ssl_enabled=True 的配置被静默忽略（TLS 永不协商）。
            self.ssl_enabled = bool(
                (c.get('config') or {}).get('ssl_enabled'))
            self.ssl_context = build_worker_ssl_context(
                c.get('config') or {})
            # 2026-12-01 P2：worker 进程内也要有强制 TLS / 登录锁定状态
            self.require_secure_transport = bool(
                (c.get('config') or {}).get('require_secure_transport'))
            from .login_guard import LoginGuard
            self.login_guard = LoginGuard.from_env()

    class _ConfigAdapter:
        """把 dict 适配为带属性的 Config 对象"""
        def __init__(self, cfg: dict):
            self._cfg = cfg
            self.host = cfg.get('host', '127.0.0.1')
            self.port = int(cfg.get('port', 8888))

        def __getattr__(self, name):
            return self._cfg.get(name)

    try:
        handler = MySQLHandler.__new__(MySQLHandler)
        handler.request = _FakeRequest(conn)
        handler.client_address = addr
        handler.server = _FakeServer(ctx)
        handler.setup()
        try:
            handler.handle()
        finally:
            try:
                handler.finish()
            except Exception:
                pass

    except Exception as e:
        logger.warn(
            f"[Worker-{worker_id}] 连接处理失败 ({addr}): {e}")
        stats_hub = ctx.get('stats_hub')
        if stats_hub is not None:
            try:
                stats_hub.report(worker_id, 'errors')
            except Exception:
                pass

    finally:
        if gate is not None:
            try:
                gate.release(conn)
            except Exception:                     # pragma: no cover - 防御
                pass
        try:
            conn.close()
        except Exception:
            pass


def _send_admission_reject(conn, reject):
    """握手前回 MySQL ERR 包并关闭（与服务端首包可以是 ERR 一致）。"""
    try:
        code, sqlstate, message = reject
    except Exception:                             # pragma: no cover - 防御
        code, sqlstate, message = 1040, '08004', 'Too many connections'
    try:
        from . import mysql_protocol as mp
        conn.sendall(mp.build_packet(
            mp.make_err_packet(code, sqlstate, str(message)), 0))
    except Exception:                             # pragma: no cover - 对端已断
        pass
