"""单实例 ACK 探测：只有真正的 LightDB 实例才阻止新进程启动。"""
import socket
import threading
import time

from lightdb_studio.singleton import ACK, probe_existing_instance


def _serve_once(reply: bytes, started: threading.Event):
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(('127.0.0.1', 0))
    srv.listen(1)
    port = srv.getsockname()[1]
    started.set()

    def run():
        try:
            conn, _ = srv.accept()
            with conn:
                conn.recv(128)
                if reply:
                    conn.sendall(reply)
        finally:
            srv.close()

    threading.Thread(target=run, daemon=True).start()
    return port


def test_probe_accepts_ack():
    ev = threading.Event()
    port = _serve_once(ACK, ev)
    ev.wait(2)
    assert probe_existing_instance(port, timeout=1.0) is True


def test_probe_rejects_silent_or_unrelated_listener():
    ev = threading.Event()
    port = _serve_once(b'', ev)
    ev.wait(2)
    assert probe_existing_instance(port, timeout=0.4) is False


def test_probe_rejects_unrelated_response():
    ev = threading.Event()
    port = _serve_once(b'HTTP/1.1 400 Bad Request\r\n', ev)
    ev.wait(2)
    assert probe_existing_instance(port, timeout=0.4) is False


def test_probe_closed_port_is_false():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    assert probe_existing_instance(port, timeout=0.2) is False
