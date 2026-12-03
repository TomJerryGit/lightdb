"""AI 助手错误处理回归（2026-12-03）。

* Ollama 404（模型未安装）必须给可操作指引（已安装模型 / ollama pull），
  而不是只回原始报文；
* Ollama 连不上时提示 ollama serve；
* AI 面板报错后不能永远停在"思考中..."，且「插入到编辑器」要恢复可用。
"""
import json
import os
import urllib.error

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

from lightdb_studio.core import ai_integration as ai


class _FakeHTTPError(urllib.error.HTTPError):
    def __init__(self, code, body: bytes):
        super().__init__('http://localhost:11434/api/chat', code,
                         'Not Found', {}, None)
        self._body = body

    def read(self):
        return self._body


def _client(model='llama3'):
    return ai.AIClient(ai.AIConfig(provider='ollama', model=model,
                                   base_url='http://localhost:11434'))


def test_missing_model_lists_installed_models(monkeypatch):
    monkeypatch.setattr(ai, 'list_ollama_models',
                        lambda *a, **k: ['qwen2.5:1.5b', 'deepseek-coder'])
    monkeypatch.setattr(
        ai.urllib.request, 'urlopen',
        lambda *a, **k: (_ for _ in ()).throw(
            _FakeHTTPError(404, b'{"error":"model \'llama3\' not found"}')))
    with pytest.raises(RuntimeError) as exc:
        _client()._call_ollama([{'role': 'user', 'content': 'hi'}], None)
    message = str(exc.value)
    assert '未找到模型 llama3' in message
    assert 'qwen2.5:1.5b' in message
    assert 'ollama pull llama3' in message


def test_missing_model_with_no_models_suggests_pull(monkeypatch):
    monkeypatch.setattr(ai, 'list_ollama_models', lambda *a, **k: [])
    monkeypatch.setattr(
        ai.urllib.request, 'urlopen',
        lambda *a, **k: (_ for _ in ()).throw(
            _FakeHTTPError(404, b'{"error":"model \'llama3\' not found"}')))
    with pytest.raises(RuntimeError) as exc:
        _client()._call_ollama([{'role': 'user', 'content': 'hi'}], None)
    message = str(exc.value)
    assert '尚未安装任何模型' in message
    assert 'ollama pull llama3' in message
    assert 'qwen2.5:1.5b' in message


def test_ollama_unreachable_suggests_ollama_serve(monkeypatch):
    monkeypatch.setattr(
        ai.urllib.request, 'urlopen',
        lambda *a, **k: (_ for _ in ()).throw(
            urllib.error.URLError('connection refused')))
    with pytest.raises(RuntimeError) as exc:
        _client()._call_ollama([{'role': 'user', 'content': 'hi'}], None)
    message = str(exc.value)
    assert '无法连接 Ollama' in message
    assert 'ollama serve' in message


def test_list_ollama_models_parses_tags(monkeypatch):
    class _Resp:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({'models': [
                {'name': 'qwen2.5:1.5b'}, {'name': 'deepseek-coder'}]}).encode()

    monkeypatch.setattr(ai.urllib.request, 'urlopen',
                        lambda *a, **k: _Resp())
    assert ai.list_ollama_models() == ['qwen2.5:1.5b', 'deepseek-coder']


def test_list_ollama_models_returns_empty_on_failure(monkeypatch):
    monkeypatch.setattr(
        ai.urllib.request, 'urlopen',
        lambda *a, **k: (_ for _ in ()).throw(OSError('down')))
    assert ai.list_ollama_models() == []


_QT_APP = None


def test_ollama_payload_keeps_model_warm(monkeypatch):
    captured = {}

    class _Resp:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({'message': {'content': 'ok'}}).encode()

    def _fake_urlopen(req, timeout=None):
        captured['payload'] = json.loads(req.data.decode())
        return _Resp()

    monkeypatch.setattr(ai.urllib.request, 'urlopen', _fake_urlopen)
    text = _client()._call_ollama([{'role': 'user', 'content': 'hi'}], None)
    assert text == 'ok'
    payload = captured['payload']
    assert payload['keep_alive'] == '30m'
    assert payload['options']['num_ctx'] == 2048


def test_warmup_runs_in_background_thread(monkeypatch):
    client = _client()
    monkeypatch.setattr(client, '_call_ollama',
                        lambda *a, **k: 'ok')
    done = []
    thread = client.warmup(lambda ok: done.append(ok))
    thread.join(timeout=5)
    assert done == [True]


def test_ai_panel_renders_code_fences_and_copies_answer():
    global _QT_APP
    pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication

    from lightdb_studio.ui.ai_chat import AIChatPanel

    _QT_APP = QApplication.instance() or _QT_APP or QApplication([])
    panel = AIChatPanel()
    try:
        answer = '推荐索引：\n```sql\nCREATE INDEX idx ON demo_orders(amount);\n```\n以上。'
        panel._append_message('assistant', answer)
        text = panel.chat_view.toPlainText()
        assert '```' not in text
        assert 'CREATE INDEX idx ON demo_orders(amount);' in text
        panel.messages.append({'role': 'assistant', 'content': answer})
        panel._copy_last_answer()
        assert QApplication.clipboard().text() == answer
    finally:
        panel.close()


def test_ai_panel_removes_thinking_placeholder_on_error():
    global _QT_APP
    pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication

    from lightdb_studio.ui.ai_chat import AIChatPanel

    _QT_APP = QApplication.instance() or _QT_APP or QApplication([])

    class _StubClient:
        def is_enabled(self):
            return True

        def chat(self, messages, schema, on_done, on_error):
            on_error('boom')

    panel = AIChatPanel()
    try:
        panel.client = _StubClient()
        panel.input_edit.setPlainText('hi')
        panel._send()
        text = panel.chat_view.toPlainText()
        assert '思考中' not in text, text
        assert 'boom' in text
        assert panel.insert_btn.isEnabled()
    finally:
        panel.close()


def test_ai_panel_marshals_worker_thread_callbacks():
    """2026-12-03：AIClient.chat 在工作线程回调；面板必须排队到 GUI 线程。

    旧实现直接 chat_view.clear()/append → Qt 警告后 Qt6Gui 0xc0000005 崩溃。
    """
    global _QT_APP
    pytest.importorskip('PySide6')
    import threading

    from PySide6.QtCore import qInstallMessageHandler
    from PySide6.QtWidgets import QApplication

    from lightdb_studio.ui.ai_chat import AIChatPanel

    _QT_APP = QApplication.instance() or _QT_APP or QApplication([])
    qt_messages = []

    def _handler(mode, context, message):
        qt_messages.append(str(message))

    qInstallMessageHandler(_handler)
    threads = []

    class _ThreadStub:
        def is_enabled(self):
            return True

        def chat(self, messages, schema, on_done, on_error):
            worker = threading.Thread(target=lambda: on_done('threaded-answer'),
                                      daemon=True)
            worker.start()
            threads.append(worker)

    panel = AIChatPanel()
    try:
        panel.client = _ThreadStub()
        panel.input_edit.setPlainText('hi')
        panel._send()
        for worker in threads:
            worker.join(timeout=5)
        _QT_APP.processEvents()
        text = panel.chat_view.toPlainText()
        assert 'threaded-answer' in text, text
        assert panel.insert_btn.isEnabled()
        assert not any('different thread' in m for m in qt_messages), qt_messages
    finally:
        qInstallMessageHandler(None)
        panel.close()
