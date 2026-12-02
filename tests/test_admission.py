"""多进程连接准入闸门（2026-12-01 审计 P1-1.1）。

覆盖：IP 白名单拒绝/放行、全局连接上限、单 IP 上限、release 归还名额、
跨进程共享计数（multiprocessing.Value + Manager dict）。
"""

from lightdb.net.admission import (
    AdmissionGate,
    build_shared_state,
    detach_manager,
    gate_from_shared_state,
)


class FakeSock:
    def __init__(self, name):
        self.name = name


def _cfg(**kw):
    base = {'max_connections': 100, 'max_conn_per_ip': 20}
    base.update(kw)
    return base


def test_whitelist_rejects_unknown_ip():
    gate = AdmissionGate(_cfg(ip_whitelist_enabled=True,
                             ip_whitelist=['10.0.0.1']))
    reject = gate.try_admit(FakeSock('a'), ('127.0.0.1', 1234))
    assert reject is not None
    assert reject[0] == 1130


def test_whitelist_allows_listed_ip():
    gate = AdmissionGate(_cfg(ip_whitelist_enabled=True,
                             ip_whitelist=['127.0.0.1']))
    assert gate.try_admit(FakeSock('a'), ('127.0.0.1', 1234)) is None


def test_max_connections_and_release():
    gate = AdmissionGate(_cfg(max_connections=2))
    s1, s2, s3 = FakeSock('1'), FakeSock('2'), FakeSock('3')
    assert gate.try_admit(s1, ('1.1.1.1', 1)) is None
    assert gate.try_admit(s2, ('1.1.1.2', 2)) is None
    reject = gate.try_admit(s3, ('1.1.1.3', 3))
    assert reject is not None and reject[0] == 1040
    # 归还一个名额后应能再进来
    gate.release(s1)
    assert gate.try_admit(s3, ('1.1.1.3', 3)) is None


def test_per_ip_limit():
    gate = AdmissionGate(_cfg(max_conn_per_ip=1))
    assert gate.try_admit(FakeSock('a'), ('2.2.2.2', 1)) is None
    reject = gate.try_admit(FakeSock('b'), ('2.2.2.2', 2))
    assert reject is not None and reject[0] == 1040
    assert 'this IP' in reject[2]


def test_release_unknown_is_noop():
    gate = AdmissionGate(_cfg())
    gate.release(FakeSock('never-admitted'))       # 不应抛异常


def test_stats_reports_active():
    gate = AdmissionGate(_cfg(max_connections=5))
    gate.try_admit(FakeSock('a'), ('4.4.4.4', 1))
    assert gate.stats()['active_connections'] == 1


def test_shared_state_is_shared_between_gates():
    state = build_shared_state({'max_connections': 1})
    try:
        kw = {'total_counter': state['total'],
              'per_ip_map': state['per_ip'],
              'shared_lock': state['lock']}
        gate_a = AdmissionGate({'max_connections': 1}, **kw)
        gate_b = AdmissionGate({'max_connections': 1}, **kw)
        s1, s2 = FakeSock('1'), FakeSock('2')
        assert gate_a.try_admit(s1, ('3.3.3.3', 1)) is None
        # 另一个"进程"看到同一个总计数，必须拒绝
        reject = gate_b.try_admit(s2, ('3.3.3.4', 2))
        assert reject is not None and reject[0] == 1040
        gate_a.release(s1)
        assert gate_b.try_admit(s2, ('3.3.3.4', 2)) is None
        gate_b.release(s2)
    finally:
        manager = state.get('manager')
        if manager is not None:
            manager.shutdown()


def test_gate_from_shared_state():
    state = build_shared_state({'max_connections': 7, 'max_conn_per_ip': 3})
    try:
        gate = gate_from_shared_state({'admission': state})
        assert gate is not None
        assert gate.max_connections == 7
        assert gate.max_conn_per_ip == 3
    finally:
        manager = state.get('manager')
        if manager is not None:
            manager.shutdown()


def test_gate_from_missing_state_is_none():
    assert gate_from_shared_state({}) is None
    assert gate_from_shared_state(None) is None


def test_gate_from_missing_state_fails_closed_when_whitelist_enabled():
    """白名单已显式启用但准入状态缺失 → 拒绝全部，而不是静默放开。"""
    state = {'config': {'ip_whitelist_enabled': True}}
    gate = gate_from_shared_state(state)
    assert gate is not None
    reject = gate.try_admit(FakeSock('a'), ('127.0.0.1', 1))
    assert reject is not None and reject[0] == 1044


def test_deny_all_gate_rejects_everything():
    gate = AdmissionGate.deny_all()
    reject = gate.try_admit(FakeSock('a'), ('1.2.3.4', 1))
    assert reject is not None and reject[0] == 1044
    gate.release(FakeSock('a'))                    # 不应抛异常
