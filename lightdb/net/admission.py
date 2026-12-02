"""多进程模式下的连接准入（IP 白名单 + 全局连接数 + 单 IP 连接数）。

2026-12-01 审计 P1-1.1：`--mode auto` 在多核机上默认走 multi，但准入逻辑
只写在单进程的 `MySQLServer.verify_request` 里，多进程的 accept 路径从不
调用 —— IP 白名单 / `max_connections` / `max_conn_per_ip` 在默认部署下
完全不生效（安全配置显示已启用，实际零生效）。

本模块提供一个**可跨进程共享**的准入闸门：
* 白名单是纯函数，每个 Worker 各持一份；
* 总连接数用 ``multiprocessing.Value('i')`` 在 Master 创建、Worker 共享；
* 单 IP 计数用 Manager dict（不可用时退化为进程内计数并告警，
  即"每 Worker 各自限额"，至少不会完全放开）；
* Worker 在**握手之前**调用 :meth:`AdmissionGate.try_admit`，连接结束
  调用 :meth:`AdmissionGate.release`（必须成对）。
"""
import threading
from typing import Optional, Tuple

from ..logger import logger
from ..security.ip_whitelist import IPWhitelist

#: 拒绝时返回的 (errno, sqlstate, message)
Reject = Tuple[int, str, str]


class AdmissionGate:
    """连接准入闸门。

    Parameters
    ----------
    config:
        配置 dict（含 ``max_connections`` / ``max_conn_per_ip`` /
        ``ip_whitelist_enabled`` / ``ip_whitelist``）。
    total_counter:
        跨进程共享的总连接数（``multiprocessing.Value('i', 0)``）；None 时
        退化为进程内计数（单进程/测试）。
    per_ip_map:
        跨进程共享的单 IP 计数（Manager dict）；None 时退化为进程内计数。
    shared_lock:
        与 ``per_ip_map`` 配套的跨进程锁（read-modify-write 需要）。
    """

    def __init__(self, config, total_counter=None, per_ip_map=None,
                 shared_lock=None):
        cfg = dict(config or {})
        self.max_connections = int(cfg.get('max_connections') or 100)
        self.max_conn_per_ip = int(cfg.get('max_conn_per_ip') or 20)
        try:
            self.ip_whitelist = IPWhitelist(
                enabled=bool(cfg.get('ip_whitelist_enabled')),
                entries=list(cfg.get('ip_whitelist') or []))
        except Exception as e:                    # pragma: no cover - 防御
            logger.warn(f'初始化 IP 白名单失败（按全部拒绝处理）: {e}')
            self.ip_whitelist = None
        self._total = total_counter
        self._per_ip = per_ip_map
        self._shared_lock = shared_lock
        self._lock = threading.Lock()
        self._local_total = 0
        self._local_by_ip = {}
        self._admitted = {}                       # conn -> ip（本进程）

    # ==================== 准入 ====================

    @classmethod
    def deny_all(cls) -> 'AdmissionGate':
        """所有连接一律拒绝（准入基础设施不可用且白名单已启用时使用）。"""
        gate = cls.__new__(cls)
        gate._deny_all = True
        gate._admitted = {}
        gate._lock = threading.Lock()
        gate.max_connections = 0
        gate.max_conn_per_ip = 0
        gate.ip_whitelist = None
        gate._total = None
        gate._per_ip = None
        gate._shared_lock = None
        gate._local_total = 0
        gate._local_by_ip = {}
        return gate

    def try_admit(self, conn, addr) -> Optional[Reject]:
        """检查并登记一条连接；允许返回 None，拒绝返回 (code, sqlstate, msg)。"""
        if getattr(self, '_deny_all', False):
            return (1044, '42000',
                    'Access denied (admission state unavailable)')
        ip = ''
        try:
            ip = str((addr or ('',))[0] or '')
        except Exception:                         # pragma: no cover - 防御
            ip = ''

        # 1) IP 白名单（fail-closed：白名单对象异常也拒绝）
        if self.ip_whitelist is None or not self.ip_whitelist.allow(ip):
            logger.warn(f'拒绝连接 {ip}：不在 IP 白名单内')
            return (1130, 'HY000',
                    f"Host '{ip}' is not allowed to connect "
                    f"to this LightDB server")

        # 2) 计数（总量 + 单 IP）
        reason = self._reserve(ip)
        if reason is not None:
            logger.warn(f'拒绝连接 {ip}：{reason}')
            return (1040, '08004', reason)

        with self._lock:
            self._admitted[conn] = ip
        return None

    def release(self, conn) -> None:
        """连接结束：归还名额（必须与成功的 try_admit 成对）。"""
        with self._lock:
            ip = self._admitted.pop(conn, None)
        if ip is None:
            return
        self._unreserve(ip)

    # ==================== 计数 ====================

    def _reserve(self, ip) -> Optional[str]:
        if self._total is not None:
            return self._reserve_shared(ip)
        with self._lock:
            if self._local_total >= self.max_connections:
                return (f'Too many connections '
                        f'(max_connections={self.max_connections})')
            if self._local_by_ip.get(ip, 0) >= self.max_conn_per_ip:
                return (f'Too many connections from this IP '
                        f'(max_conn_per_ip={self.max_conn_per_ip})')
            self._local_total += 1
            self._local_by_ip[ip] = self._local_by_ip.get(ip, 0) + 1
        return None

    def _reserve_shared(self, ip) -> Optional[str]:
        # 总计数用 Value 自带的锁；单 IP 用共享锁保护 read-modify-write。
        with self._total.get_lock():
            total = self._total.value
            if total >= self.max_connections:
                return (f'Too many connections '
                        f'(max_connections={self.max_connections})')
            if self._per_ip is not None and self._shared_lock is not None:
                with self._shared_lock:
                    cur = int(self._per_ip.get(ip, 0))
                    if cur >= self.max_conn_per_ip:
                        return (f'Too many connections from this IP '
                                f'(max_conn_per_ip={self.max_conn_per_ip})')
                    self._per_ip[ip] = cur + 1
            self._total.value = total + 1
        return None

    def _unreserve(self, ip) -> None:
        if self._total is not None:
            with self._total.get_lock():
                self._total.value = max(0, self._total.value - 1)
            if self._per_ip is not None and self._shared_lock is not None:
                with self._shared_lock:
                    left = int(self._per_ip.get(ip, 0)) - 1
                    if left > 0:
                        self._per_ip[ip] = left
                    else:
                        try:
                            del self._per_ip[ip]
                        except KeyError:
                            pass
            return
        with self._lock:
            self._local_total = max(0, self._local_total - 1)
            left = self._local_by_ip.get(ip, 0) - 1
            if left > 0:
                self._local_by_ip[ip] = left
            else:
                self._local_by_ip.pop(ip, None)

    # ==================== 观测 ====================

    def stats(self) -> dict:
        if self._total is not None:
            with self._total.get_lock():
                active = int(self._total.value)
        else:
            with self._lock:
                active = self._local_total
        return {
            'active_connections': active,
            'max_connections': self.max_connections,
            'max_conn_per_ip': self.max_conn_per_ip,
            'ip_whitelist_enabled': bool(
                getattr(self.ip_whitelist, 'enabled', False)),
        }


def build_shared_state(config, mp_module=None) -> dict:
    """在 Master 进程创建共享准入状态（供 Worker 构造自己的闸门）。

    返回的 dict 只含可 pickle 的基本对象，可安全放进 ``shared_state`` 通过
    spawn 传给 Worker；Manager 由调用方持有并负责关闭。
    """
    import multiprocessing as _mp
    mp = mp_module or _mp
    state = {'config': dict(config or {}), 'total': None,
             'per_ip': None, 'lock': None, 'manager': None}
    try:
        state['total'] = mp.Value('i', 0)
        state['lock'] = mp.Lock()
    except Exception as e:                        # pragma: no cover - 防御
        logger.warn(f'创建共享连接计数失败（退回进程内计数）: {e}')
        return state
    try:
        manager = mp.Manager()
        state['per_ip'] = manager.dict()
        state['manager'] = manager
    except Exception as e:                        # pragma: no cover - 环境相关
        logger.warn(f'创建共享单 IP 计数失败（退回每进程计数）: {e}')
        state['per_ip'] = None
    return state


def detach_manager(shared_state) -> tuple:
    """把 Manager 从共享状态里剥离，返回 `(可 pickle 的状态, manager)`。

    2026-12-02：`multiprocessing.Manager` 对象含 weakref，**不能**随
    `shared_state` 被 spawn pickle 给 worker（否则报
    `cannot pickle 'weakref.ReferenceType' object`）。Manager 由 Master
    持有以维持 proxy 存活，worker 只需要 dict 里的 proxy（本身可 pickle）。
    """
    cleaned = dict(shared_state or {})
    manager = cleaned.pop('manager', None)
    return cleaned, manager


def gate_from_shared_state(shared_state) -> Optional[AdmissionGate]:
    """Worker 侧：从 shared_state 的准入状态构造闸门。

    失败方向：
    * 准入状态整体缺失/构造失败，但配置启用了 IP 白名单 → **拒绝全部连接**
      （安全控制已显式配置，不能因为基础设施不可用就静默放开）；
    * 未启用白名单 → 返回 None（不做准入，保持旧行为），只记告警。
    """
    base = dict(shared_state or {})
    config = dict(base.get('config') or {})
    whitelist_enabled = bool(config.get('ip_whitelist_enabled'))
    raw = base.get('admission')
    if not raw:
        if whitelist_enabled:
            logger.error('准入状态缺失但 IP 白名单已启用：拒绝全部连接')
            return AdmissionGate.deny_all()
        return None
    try:
        return AdmissionGate(
            raw.get('config') or config,
            total_counter=raw.get('total'),
            per_ip_map=raw.get('per_ip'),
            shared_lock=raw.get('lock'))
    except Exception as e:                        # pragma: no cover - 防御
        logger.error(f'Worker 构造准入闸门失败: {e}')
        if whitelist_enabled:
            return AdmissionGate.deny_all()
        return None
