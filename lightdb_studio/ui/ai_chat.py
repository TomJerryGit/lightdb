"""AI 对话面板"""
import re

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QPlainTextEdit,
    QPushButton, QLabel, QComboBox, QLineEdit, QListWidget,
    QListWidgetItem, QSplitter, QMessageBox, QToolButton, QMenu, QDialog,
    QDialogButtonBox, QFormLayout, QDoubleSpinBox, QSpinBox,
    QApplication
)
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QFont, QColor, QAction, QKeySequence

from ..core.ai_integration import (AIClient, AIConfig, AIConfigStore,
                                   list_ollama_models)
from ..core.ai_prompts import (DEFAULT_PROMPTS, PROMPT_LABELS,
                               load_prompts, render_prompt, save_prompts)
from ..utils.i18n import i18n


class AIChatPanel(QWidget):
    sql_generated = Signal(str)
    # 2026-12-03：AIClient.chat 在线程里回调；直接改 QTextEdit 会触发
    # "QObject: Cannot create children for a parent in a different thread"
    # 并最终崩溃（Qt6Gui 0xc0000005）。回调只 emit 信号，由 GUI 线程处理。
    _ai_done = Signal(int, str)
    _ai_error = Signal(int, str)
    _ai_warm_done = Signal(bool)

    def __init__(self, schema_provider=None, conn_getter=None, parent=None):
        super().__init__(parent)
        self.schema_provider = schema_provider
        self.conn_getter = conn_getter
        self.store = AIConfigStore()
        self.config = self.store.load()
        self.client = AIClient(self.config)
        self.messages = []      # [{'role': 'user'/'assistant', 'content': str}]
        self._request_id = 0
        self._ai_done.connect(self._on_ai_done)
        self._ai_error.connect(self._on_ai_error)
        self._ai_warm_done.connect(self._on_ai_warm_done)
        self._warmup_started = False
        self._wait_seconds = 0
        self._wait_timer = QTimer(self)
        self._wait_timer.setInterval(500)
        self._wait_timer.timeout.connect(self._tick_wait)
        self._build_ui()
        self._check_status()
        # 本地模型冷加载约 60-90s：面板建好后后台预热一次，用户点 AI 时已就绪。
        QTimer.singleShot(2000, self._warmup_local)

    def _warmup_local(self):
        if self._warmup_started:
            return
        try:
            provider = self.config.provider
        except Exception:
            return
        if provider != 'ollama' or not self.client.is_enabled():
            return
        self._warmup_started = True
        self.status_label.setText(
            f"AI: ollama / {self.config.model}"
            + i18n.t('ai_chat.warmup'))
        self.status_label.setStyleSheet("color: #d7ba7d;")
        self.client.warmup(lambda ok: self._ai_warm_done.emit(bool(ok)))

    def _on_ai_warm_done(self, ok):
        if ok:
            self._check_status()
        else:
            self.status_label.setText(
                f"AI: {self.config.provider} / {self.config.model}"
                + i18n.t('ai_chat.warmup_failed'))
            self.status_label.setStyleSheet("color: #f48771;")

    def _start_wait(self):
        self._wait_seconds = 0
        self._wait_timer.start()
        self.stop_btn.setEnabled(True)
        self._tick_wait()

    def _tick_wait(self):
        self._wait_seconds += 0.5
        self.status_label.setText(
            f"AI: {self.config.provider} / {self.config.model}"
            + i18n.t('ai_chat.generating')
            + f"{int(self._wait_seconds)}s")
        self.status_label.setStyleSheet("color: #d7ba7d;")

    def _stop_wait(self):
        self._wait_timer.stop()
        self.stop_btn.setEnabled(False)
        self._check_status()

    def _stop_generation(self):
        """放弃等待：递增请求号，迟到的回调会被丢弃。"""
        if self._wait_timer.isActive():
            self._request_id += 1
            self._stop_wait()
            self._append_message(
                'assistant', i18n.t('ai_chat.stopped'))

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # 顶部工具
        top = QHBoxLayout()
        top.setContentsMargins(4, 4, 4, 4)

        self.status_label = QLabel(i18n.t('ai_chat.not_configured'))
        self.status_label.setStyleSheet("color: #969696;")
        top.addWidget(self.status_label)
        top.addStretch()

        config_btn = QPushButton("⚙")
        config_btn.setFixedWidth(30)
        config_btn.setToolTip(i18n.t('ai_chat.config_tip'))
        config_btn.clicked.connect(self._open_config)
        top.addWidget(config_btn)

        clear_btn = QPushButton("🗑")
        clear_btn.setFixedWidth(30)
        clear_btn.setToolTip(i18n.t('ai_chat.clear_tip'))
        clear_btn.clicked.connect(self._clear)
        top.addWidget(clear_btn)
        layout.addLayout(top)

        # 快捷操作
        quick_row = QHBoxLayout()
        quick_row.setContentsMargins(4, 0, 4, 4)

        for text, slot in [
            (f"📖 {i18n.t('ai_chat.quick_explain')}", self._quick_explain),
            (f"🚀 {i18n.t('ai_chat.quick_optimize')}", self._quick_optimize),
            (f"🔍 {i18n.t('ai_chat.quick_index')}", self._quick_index),
        ]:
            btn = QPushButton(text)
            btn.clicked.connect(slot)
            quick_row.addWidget(btn)
        quick_row.addStretch()
        layout.addLayout(quick_row)

        # 对话列表
        self.chat_view = QTextEdit()
        self.chat_view.setReadOnly(True)
        self.chat_view.setFont(QFont("Microsoft YaHei", 10))
        layout.addWidget(self.chat_view, 1)

        # 输入区
        input_row = QHBoxLayout()
        input_row.setContentsMargins(4, 4, 4, 4)

        self.input_edit = QTextEdit()
        self.input_edit.setPlaceholderText(
            i18n.t('ai_chat.placeholder'))
        self.input_edit.setMaximumHeight(80)
        self.input_edit.keyPressEvent = self._wrap_input_key(
            self.input_edit.keyPressEvent)
        input_row.addWidget(self.input_edit, 1)

        send_btn = QPushButton(i18n.t('ai_chat.send'))
        send_btn.setMinimumHeight(80)
        send_btn.clicked.connect(self._send)
        input_row.addWidget(send_btn)
        layout.addLayout(input_row)

        # 操作栏
        action_row = QHBoxLayout()
        action_row.setContentsMargins(4, 0, 4, 4)

        self.insert_btn = QPushButton(f"📝 {i18n.t('ai_chat.insert')}")
        self.insert_btn.setEnabled(False)
        self.insert_btn.clicked.connect(self._insert_last)
        action_row.addWidget(self.insert_btn)
        self.copy_btn = QPushButton(f"📋 {i18n.t('ai_chat.copy')}")
        self.copy_btn.setEnabled(False)
        self.copy_btn.clicked.connect(self._copy_last_answer)
        action_row.addWidget(self.copy_btn)
        self.stop_btn = QPushButton(f"⏹ {i18n.t('ai_chat.stop')}")
        self.stop_btn.setToolTip(i18n.t('ai_chat.stop_tip'))
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._stop_generation)
        action_row.addWidget(self.stop_btn)
        action_row.addStretch()
        layout.addLayout(action_row)

    def _wrap_input_key(self, original):
        def new(event):
            if (event.key() == Qt.Key_Return and
                    event.modifiers() & Qt.ControlModifier):
                self._send()
                return
            original(event)
        return new

    def _check_status(self):
        if self.client.is_enabled():
            self.status_label.setText(
                f"AI: {self.config.provider} / {self.config.model}")
            self.status_label.setStyleSheet("color: #89d185;")
        else:
            self.status_label.setText(
                i18n.t('ai_chat.not_configured_click'))
            self.status_label.setStyleSheet("color: #f48771;")

    def _open_config(self):
        dlg = AIConfigDialog(self.config, self)
        if dlg.exec() == AIConfigDialog.Accepted:
            self.config = dlg.get_config()
            self.store.save(self.config)
            self.client = AIClient(self.config)
            self._check_status()

    def _clear(self):
        self.messages = []
        self.chat_view.clear()
        self.insert_btn.setEnabled(False)

    # ==================== 消息显示 ====================

    def _append_message(self, role: str, content: str):
        color = '#569cd6' if role == 'user' else '#89d185'
        label = i18n.t('ai_chat.you') if role == 'user' else 'AI'
        html = f"""
        <div style="margin: 8px 0;">
          <span style="color: {color}; font-weight: bold;">{label}:</span>
          <div style="margin-top: 4px;">{self._message_html(content)}</div>
        </div>
        """
        self.chat_view.append(html)
        # 滚动到底部
        sb = self.chat_view.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _message_html(self, content: str) -> str:
        """轻量 Markdown：``` 代码块渲染成等宽 pre，去掉围栏。

        截图反馈：模型回答里的 ```sql ... ``` 之前原样显示，阅读体验差。
        """
        parts = str(content).split('```')
        out = []
        for index, part in enumerate(parts):
            if index % 2 == 1:
                code = part
                lines = code.split('\n', 1)
                if (len(lines) == 2 and lines[0].strip()
                        and re.fullmatch(r'[A-Za-z0-9_+.-]*',
                                         lines[0].strip())):
                    code = lines[1]
                out.append(
                    '<pre style="background:#1e1e1e;color:#d4d4d4;'
                    'padding:8px;border-radius:4px;white-space:pre-wrap;'
                    'font-family:Consolas,monospace;margin:6px 0;">'
                    + self._escape(code.strip('\n')) + '</pre>')
            else:
                text = self._escape(part)
                if text.strip():
                    out.append(
                        '<div style="white-space: pre-wrap;">'
                        + text + '</div>')
        return ''.join(out)

    def _copy_last_answer(self):
        for message in reversed(self.messages):
            if message.get('role') == 'assistant':
                QApplication.clipboard().setText(
                    str(message.get('content', '')))
                self.status_label.setText(i18n.t('ai_chat.copied'))
                QTimer.singleShot(1500, self._check_status)
                return

    def _escape(self, s):
        return (s.replace('&', '&amp;')
                 .replace('<', '&lt;')
                 .replace('>', '&gt;'))

    # ==================== 发送 ====================

    def _send(self):
        text = self.input_edit.toPlainText().strip()
        if not text:
            return

        if not self.client.is_enabled():
            QMessageBox.warning(
                self, i18n.t('msg.title.info'),
                i18n.t('msg.ai_not_configured'))
            return

        self.input_edit.clear()
        self.messages.append({'role': 'user', 'content': text})
        self._append_message('user', text)

        # 获取 schema
        schema = None
        if self.schema_provider:
            try:
                tables, cols = self.schema_provider()
                schema = {'tables': tables, 'columns': cols}
            except Exception:
                pass

        # 调用 AI
        self._append_message('assistant', '思考中...')
        self._request_id += 1
        rid = self._request_id

        def on_done(response):
            # 不要在这里碰任何 QWidget：本回调运行在 AIClient 的线程里。
            try:
                self._ai_done.emit(rid, str(response))
            except RuntimeError:                  # 面板已销毁
                pass

        def on_error(err):
            try:
                self._ai_error.emit(rid, str(err))
            except RuntimeError:
                pass

        try:
            self._start_wait()
            self.client.chat(self.messages, schema, on_done, on_error)
        except Exception as e:                    # noqa: BLE001
            self._stop_wait()
            self._on_ai_error(rid, str(e))

    def _on_ai_done(self, rid: int, response: str):
        if rid != self._request_id:
            return                                # 已被「停止」放弃
        self._stop_wait()
        self.messages.append({'role': 'assistant', 'content': response})
        self._rewrite_chat()
        self.insert_btn.setEnabled(True)
        self.copy_btn.setEnabled(True)

    def _on_ai_error(self, rid: int, err: str):
        if rid != self._request_id:
            return
        self._stop_wait()
        # 移除"思考中..."占位（只存在于视图，不在 messages 里）
        self._rewrite_chat()
        self._append_message('assistant', f'❌ 错误: {err}')
        self.insert_btn.setEnabled(True)

    def _rewrite_chat(self):
        """重绘整个对话"""
        self.chat_view.clear()
        for m in self.messages:
            self._append_message(m['role'], m['content'])

    # ==================== 快捷操作 ====================

    def _get_editor_sql(self):
        """通过主窗口获取编辑器 SQL：优先选中文本，否则全文。"""
        win = self.window()
        if hasattr(win, '_current_widgets'):
            editor, _ = win._current_widgets()
            if editor:
                try:
                    cursor = editor.textCursor()
                    selected = cursor.selectedText().replace(
                        '\u2029', '\n').strip()
                except Exception:
                    selected = ''
                if selected:
                    return selected
                return editor.toPlainText().strip()
        return ''

    def _quick_explain(self):
        sql = self._get_editor_sql()
        if not sql:
            QMessageBox.information(self, i18n.t('msg.title.info'), i18n.t('msg.ai_no_sql'))
            return
        self.input_edit.setPlainText(render_prompt('explain', sql))
        self._send()

    def _quick_optimize(self):
        sql = self._get_editor_sql()
        if not sql:
            return
        self.input_edit.setPlainText(render_prompt('optimize', sql))
        self._send()

    def _quick_index(self):
        sql = self._get_editor_sql()
        if not sql:
            return
        self.input_edit.setPlainText(render_prompt('index', sql))
        self._send()

    def _insert_last(self):
        """插入最后一条 AI 生成的 SQL"""
        for m in reversed(self.messages):
            if m['role'] == 'assistant':
                sql = self._extract_sql(m['content'])
                if sql:
                    self.sql_generated.emit(sql)
                return

    def _extract_sql(self, text):
        """从 AI 回复中提取 SQL"""
        import re
        # 优先 ```sql ... ```
        m = re.search(r'```(?:sql)?\s*(.+?)```', text,
                      re.DOTALL | re.IGNORECASE)
        if m:
            return m.group(1).strip()
        # 或者直接看是否像 SQL
        lines = []
        for line in text.split('\n'):
            if re.match(r'\s*(SELECT|INSERT|UPDATE|DELETE|CREATE|'
                        r'ALTER|DROP|WITH)\s',
                        line, re.IGNORECASE):
                lines.append(line)
            elif lines:
                lines.append(line)
        if lines:
            return '\n'.join(lines).strip()
        return text.strip()


class AIConfigDialog(QDialog):
    def __init__(self, config: AIConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self.setWindowTitle(i18n.t('ai_chat.settings_title'))
        self.resize(520, 460)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        form = QFormLayout()

        self.provider_combo = QComboBox()
        self.provider_combo.addItems(
            ['openai', 'claude', 'ollama', 'disabled'])
        self.provider_combo.setCurrentText(self.config.provider)
        self.provider_combo.currentTextChanged.connect(self._on_provider)
        form.addRow(i18n.t('ai_chat.provider'), self.provider_combo)

        self.api_key_edit = QLineEdit(self.config.api_key)
        self.api_key_edit.setEchoMode(QLineEdit.Password)
        self.api_key_edit.setPlaceholderText("sk-...")
        form.addRow("API Key:", self.api_key_edit)

        self.base_url_edit = QLineEdit(self.config.base_url)
        self.base_url_edit.setPlaceholderText(
            i18n.t('ai_chat.base_url_placeholder'))
        form.addRow("Base URL:", self.base_url_edit)

        self.model_edit = QLineEdit(self.config.model)
        self.model_edit.setPlaceholderText(
            "gpt-4o-mini / claude-3-haiku-20240307 / llama3.2:1b")
        model_row = QHBoxLayout()
        model_row.setContentsMargins(0, 0, 0, 0)
        model_row.addWidget(self.model_edit, 1)
        self.detect_models_btn = QPushButton(i18n.t('ai_chat.detect'))
        self.detect_models_btn.setToolTip(i18n.t('ai_chat.detect_tip'))
        self.detect_models_btn.clicked.connect(self._detect_models)
        model_row.addWidget(self.detect_models_btn)
        form.addRow(i18n.t('ai_chat.model'), model_row)
        self.model_hint = QLabel('')
        self.model_hint.setStyleSheet("color: #969696; font-size: 11px;")
        self.model_hint.setWordWrap(True)
        form.addRow('', self.model_hint)

        self.temp_spin = QDoubleSpinBox()
        self.temp_spin.setRange(0.0, 2.0)
        self.temp_spin.setSingleStep(0.1)
        self.temp_spin.setValue(self.config.temperature)
        form.addRow("Temperature:", self.temp_spin)

        self.tokens_spin = QSpinBox()
        self.tokens_spin.setRange(100, 32000)
        self.tokens_spin.setSingleStep(500)
        self.tokens_spin.setValue(self.config.max_tokens)
        form.addRow("Max Tokens:", self.tokens_spin)

        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(5, 300)
        self.timeout_spin.setValue(self.config.timeout)
        form.addRow(i18n.t('ai_chat.timeout'), self.timeout_spin)

        # 2026-12-03：快捷动作提示词可自定义（{sql} 占位）
        self.prompt_edits = {}
        prompts = load_prompts()
        for key in ('explain', 'optimize', 'index'):
            edit = QPlainTextEdit(prompts.get(key,
                                              DEFAULT_PROMPTS[key]))
            edit.setMaximumHeight(56)
            edit.setToolTip(i18n.t('ai_chat.prompt_tip'))
            form.addRow(
                f'{PROMPT_LABELS[key]}{i18n.t("ai_chat.template")}', edit)
            self.prompt_edits[key] = edit

        layout.addLayout(form)

        info = QLabel(i18n.t('ai_chat.models_help'))
        info.setStyleSheet("color: #969696; font-size: 11px;")
        info.setWordWrap(True)
        layout.addWidget(info)

        layout.addStretch()

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText(i18n.t('ai_chat.save'))
        buttons.button(QDialogButtonBox.Cancel).setText(
            i18n.t('ai_chat.cancel'))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _detect_models(self):
        """查询本机 Ollama 模型并填入（失败给可操作提示，不弹模态框）。"""
        base = (self.base_url_edit.text().strip()
                or 'http://localhost:11434')
        models = list_ollama_models(base)
        if not models:
            self.model_hint.setText(i18n.t('ai_chat.no_ollama'))
            self.model_hint.setStyleSheet("color: #f48771; font-size: 11px;")
            return
        self.model_hint.setText('检测到: ' + ', '.join(models))
        self.model_hint.setStyleSheet("color: #89d185; font-size: 11px;")
        if self.model_edit.text().strip() not in models:
            self.model_edit.setText(models[0])

    def _on_provider(self, provider):
        defaults = {
            'openai': ('gpt-4o-mini', 'https://api.openai.com/v1'),
            'claude': ('claude-3-haiku-20240307',
                       'https://api.anthropic.com'),
            'ollama': ('llama3.2:1b', 'http://localhost:11434'),
            'disabled': ('', ''),
        }
        if provider in defaults:
            model, url = defaults[provider]
            self.model_edit.setText(model)
            self.base_url_edit.setText(url)
            self.api_key_edit.setEnabled(provider != 'ollama'
                                          and provider != 'disabled')

    def accept(self):
        try:
            save_prompts({key: edit.toPlainText()
                          for key, edit in self.prompt_edits.items()})
        except Exception:
            pass
        super().accept()

    def get_config(self) -> AIConfig:
        return AIConfig(
            provider=self.provider_combo.currentText(),
            api_key=self.api_key_edit.text(),
            base_url=self.base_url_edit.text(),
            model=self.model_edit.text(),
            temperature=self.temp_spin.value(),
            max_tokens=self.tokens_spin.value(),
            timeout=self.timeout_spin.value(),
        )