"""多进程 worker 鉴权（2026-12-01 审计 P1-1.2）。

旧实现有两处 fail-open：
  * `_access_error_packet`：执行器没有 `check_access` 时 return None（放行）；
  * `_session_is_admin`：执行器没有 `is_admin_session` 时 return True（管理员）。
多进程 worker 的 RemoteExecutor 两者都没有，于是内置命令（SHOW
PROCESSLIST / KILL / SHOW TABLES / DESC / COM_FIELD_LIST）完全无鉴权。

修复后：RemoteExecutor 通过 RPC 把检查转发给 Master 执行器；仍然缺失时
fail-closed。
"""
from lightdb.net.server import MySQLHandler
from lightdb.net.worker import RemoteExecutor, RPCError


class _NoPermExecutor:
    """没有权限模型的执行器（模拟修复前的 RemoteExecutor）。"""


def _handler(executor):
    h = MySQLHandler.__new__(MySQLHandler)
    h.executor = executor
    h.session = {'user': 'limited', 'host': '%', 'database': 'default'}
    return h


def test_access_error_packet_fail_closed_without_check_access():
    h = _handler(_NoPermExecutor())
    packet = h._access_error_packet('SELECT')
    assert packet is not None, '缺少权限模型时不能再放行内置命令'
    assert isinstance(packet, (bytes, bytearray))


def test_session_is_admin_fail_closed_without_is_admin():
    h = _handler(_NoPermExecutor())
    assert h._session_is_admin() is False


# ==================== RemoteExecutor 转发 ====================

class FakeRPC:
    def __init__(self, value):
        self.value = value
        self.calls = []

    def call(self, kind, payload=None, timeout=None):
        self.calls.append((kind, payload))
        return self.value


class DownRPC:
    def call(self, *args, **kwargs):
        raise RPCError('master down')


def test_remote_check_access_forwards_to_master():
    rpc = FakeRPC((True, None))
    ex = RemoteExecutor(rpc)
    session = {'user': 'u', 'host': '%', 'database': 'd'}
    assert ex.check_access(session, 'SELECT', table='t') is None
    kind, payload = rpc.calls[0]
    assert kind == 'check_access'
    assert payload[0] == session
    assert payload[1] == 'SELECT'
    assert payload[3] == 't'


def test_remote_check_access_propagates_deny():
    deny = {'code': 1142, 'sqlstate': '42000', 'message': 'denied'}
    ex = RemoteExecutor(FakeRPC((True, deny)))
    assert ex.check_access({'user': 'u'}, 'SELECT', table='t') == deny


def test_remote_check_access_denies_when_master_down():
    ex = RemoteExecutor(DownRPC())
    err = ex.check_access({'user': 'u'}, 'SELECT')
    assert err is not None and err['code'] == 1044


def test_remote_is_admin_forwards():
    rpc = FakeRPC((True, True))
    ex = RemoteExecutor(rpc)
    assert ex.is_admin_session({'user': 'root'}) is True
    assert rpc.calls[0][0] == 'is_admin'


def test_remote_is_admin_denies_when_master_down():
    ex = RemoteExecutor(DownRPC())
    assert ex.is_admin_session({'user': 'root'}) is False


def test_session_scalars_drops_unpicklable_state():
    ex = RemoteExecutor(FakeRPC((True, None)))
    session = {'user': 'u', 'host': '%', 'database': 'd',
               'txn': object()}
    assert ex._session_scalars(session) == {
        'user': 'u', 'host': '%', 'database': 'd'}


# ==================== Master 侧 handler ====================

def test_master_handles_check_access_and_is_admin():
    from lightdb.net.master import MasterServer

    class Ex:
        def check_access(self, session, priv, database=None, table=None):
            return None

        def is_admin_session(self, session):
            return True

    master = MasterServer.__new__(MasterServer)
    master.executor = Ex()
    assert master._handle_request(
        'check_access', ({'user': 'u'}, 'SELECT', None, None)) is None
    assert master._handle_request('is_admin', {'user': 'u'}) is True
