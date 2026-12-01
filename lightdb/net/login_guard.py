"""登录失败锁定（2026-12-01 P2 加固）。

按 `(user, ip)` 记录失败次数：窗口内达到阈值 → 锁定一段时间，期间即使口令
正确也拒绝（防在线爆破）；成功登录清零。阈值为 0 时关闭（仅测试/排障）。

配置（环境变量，服务器启动时读取）：

* `LIGHTDB_LOGIN_MAX_FAILURES`：窗口内允许的失败次数（默认 5，0=关闭）；
* `LIGHTDB_LOGIN_LOCKOUT_SECONDS`：锁定时长（默认 60）；
* `LIGHTDB_LOGIN_FAILURE_WINDOW`：失败计数窗口（默认 300）。

注意：多进程模式下每个 worker 各有一份计数（无共享内存），阈值近似生效；
单进程/连接池模式下是精确的。这一点写在 SECURITY_BASELINE 的缓解列里。
"""
import threading
import time


def _env_int(name: str, default: int) -> int:
    raw = str(__import__('os').environ.get(name, '') or '').strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = str(__import__('os').environ.get(name, '') or '').strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


class LoginGuard:
    """线程安全的失败计数/锁定器（进程内共享）。"""

    def __init__(self, max_failures: int = 5, lockout_seconds: float = 60.0,
                 window_seconds: float = 300.0):
        self.max_failures = max(0, int(max_failures))
        self.lockout_seconds = max(0.0, float(lockout_seconds))
        self.window_seconds = max(0.0, float(window_seconds))
        self._lock = threading.Lock()
        self._failures = {}
        self._locked = {}

    @classmethod
    def from_env(cls) -> 'LoginGuard':
        return cls(_env_int('LIGHTDB_LOGIN_MAX_FAILURES', 5),
                   _env_float('LIGHTDB_LOGIN_LOCKOUT_SECONDS', 60.0),
                   _env_float('LIGHTDB_LOGIN_FAILURE_WINDOW', 300.0))

    def check(self, key) -> float:
        """返回剩余锁定秒数（0 = 允许尝试）。"""
        if self.max_failures <= 0:
            return 0.0
        now = time.time()
        with self._lock:
            until = self._locked.get(key)
            if until is None:
                return 0.0
            if until > now:
                return until - now
            self._locked.pop(key, None)
            return 0.0

    def failure(self, key) -> None:
        if self.max_failures <= 0:
            return
        now = time.time()
        with self._lock:
            attempts = [t for t in self._failures.get(key, ())
                        if now - t <= self.window_seconds]
            attempts.append(now)
            self._failures[key] = attempts
            if len(attempts) >= self.max_failures:
                self._locked[key] = now + self.lockout_seconds
                self._failures.pop(key, None)

    def success(self, key) -> None:
        with self._lock:
            self._failures.pop(key, None)
            self._locked.pop(key, None)
