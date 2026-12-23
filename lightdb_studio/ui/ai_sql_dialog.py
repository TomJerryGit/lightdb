# -*- coding: utf-8 -*-
"""AI SQL 助手对话框（task-43）：生成 → 预览 → 语法校验 → 填入/确认执行。

- AI 未配置/请求失败：显式红字提示，不伪造 SQL；示例库离线可用；
- 生成 SQL 用引擎 parser 校验，非法显式标红且禁止执行；
- 存储过程提示本引擎 CALL 兼容范围；过程体含结果集 SELECT 标为不兼容；
- DDL 执行前二次确认（QMessageBox），确认后由主窗口执行。
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit,
    QPushButton, QVBoxLayout, QLineEdit, QGroupBox, QFormLayout,
)

from ..core.ai_sql_assistant import (
    AISQLAssistant, AISQLGenerationError, AISQLParseError,
    AISQLUnavailableError, validate_sql,
)
from . import ai_examples
from .theme import theme_color
from ..utils.i18n import i18n
from .a11y import apply_form_accessible_names


class AISQLDialog(QDialog):
    insert_requested = Signal(str)
    execute_requested = Signal(str)

    def __init__(self, assistant=None, schema_provider=None, parent=None):
        super().__init__(parent)
        self.assistant = assistant or AISQLAssistant()
        self.schema_provider = schema_provider or (lambda: ([], {}))
        self.last_result = None
        self.last_error = ''
        self.setWindowTitle(i18n.t('ai_sql.title'))
        self.resize(980, 760)
        self._build_ui()
        apply_form_accessible_names(self)
        self._refresh_context()

    # ---------- UI ----------

    def _build_ui(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.kind_combo = QComboBox()
        self.kind_combo.addItem(i18n.t('ai_sql.kind_table'), 'table')
        self.kind_combo.addItem(i18n.t('ai_sql.kind_procedure'),
                                'procedure')
        self.kind_combo.setAccessibleName(i18n.t('ai_sql.generate_type'))
        self.kind_combo.currentIndexChanged.connect(self._on_kind_changed)
        form.addRow(i18n.t('ai_sql.generate_type_label'), self.kind_combo)
        self.context_label = QLabel('')
        self.context_label.setWordWrap(True)
        self.context_label.setStyleSheet(
            'color: %s;' % theme_color('fg_dim'))
        form.addRow(i18n.t('ai_sql.context'), self.context_label)
        layout.addLayout(form)

        self.description = QPlainTextEdit()
        self.description.setPlaceholderText(
            i18n.t('ai_sql.prompt_placeholder'))
        self.description.setMaximumHeight(90)
        layout.addWidget(QLabel(i18n.t('ai_sql.prompt_label')))
        layout.addWidget(self.description)

        row = QHBoxLayout()
        self.generate_btn = QPushButton(f"🤖 {i18n.t('ai_sql.generate')}")
        self.generate_btn.setAccessibleName(i18n.t('ai_sql.generate'))
        self.generate_btn.clicked.connect(self.generate)
        row.addWidget(self.generate_btn)
        self.example_combo = QComboBox()
        for raw_example in ai_examples.all_examples():
            example = ai_examples.localized_example(raw_example, i18n.lang)
            self.example_combo.addItem(
                f'[{ai_examples.category_label(example["category"], i18n.lang)}] '
                f'{example["title"]}', example['id'])
        self.example_combo.setAccessibleName(i18n.t('ai_sql.examples'))
        row.addWidget(self.example_combo, 1)
        self.example_btn = QPushButton(f"📚 {i18n.t('ai_sql.insert_example')}")
        self.example_btn.clicked.connect(self.load_selected_example)
        row.addWidget(self.example_btn)
        row.addStretch()
        layout.addLayout(row)

        self.ai_hint = QLabel('')
        self.ai_hint.setWordWrap(True)
        try:
            configured = self.assistant.is_configured()
        except Exception:
            configured = False
        if configured:
            self.ai_hint.setText(i18n.t('ai_sql.ai_ready'))
            self.ai_hint.setStyleSheet('color: #89d185;')
        else:
            self.ai_hint.setText(i18n.t('ai_sql.ai_missing'))
            self.ai_hint.setStyleSheet('color: #d7ba7d;')
        layout.addWidget(self.ai_hint)

        layout.addWidget(QLabel(i18n.t('ai_sql.preview')))
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setFont(QFont('Consolas', 10))
        self.preview.setStyleSheet(
            'background: %s; color: %s;'
            % (theme_color('bg'), theme_color('fg')))
        layout.addWidget(self.preview, 1)
        self.explanation = QLabel('')
        self.explanation.setWordWrap(True)
        self.explanation.setStyleSheet(
            'color: %s;' % theme_color('fg_dim'))
        layout.addWidget(self.explanation)
        self.status = QLabel('')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.procedure_hint = QLabel('')
        self.procedure_hint.setWordWrap(True)
        self.procedure_hint.setStyleSheet('color: #d7ba7d;')
        layout.addWidget(self.procedure_hint)

        bottom = QHBoxLayout()
        self.fill_btn = QPushButton(i18n.t('ai_sql.insert_editor'))
        self.fill_btn.setAccessibleName(i18n.t('ai_sql.insert_editor'))
        self.fill_btn.setEnabled(False)
        self.fill_btn.clicked.connect(self.fill_editor)
        bottom.addWidget(self.fill_btn)
        self.execute_btn = QPushButton(i18n.t('ai_sql.execute'))
        self.execute_btn.setAccessibleName(
            i18n.t('ai_sql.execute_accessible'))
        self.execute_btn.setEnabled(False)
        self.execute_btn.clicked.connect(self.confirm_and_execute)
        bottom.addWidget(self.execute_btn)
        bottom.addStretch()
        close = QPushButton(i18n.t('ai_sql.close'))
        close.clicked.connect(self.accept)
        bottom.addWidget(close)
        layout.addLayout(bottom)

    def _on_kind_changed(self, *_args):
        kind = self.current_kind()
        if kind == 'procedure':
            self.procedure_hint.setText(i18n.t('ai_sql.procedure_hint'))
        else:
            self.procedure_hint.setText('')

    def current_kind(self):
        return self.kind_combo.currentData() or 'table'

    def _refresh_context(self):
        try:
            tables, columns = self.schema_provider() or ([], {})
        except Exception:
            tables, columns = [], {}
        self.context_tables = list(tables or [])
        self.context_columns = dict(columns or {})
        text = i18n.t('ai_sql.context_tables').format(
            n=len(self.context_tables))
        if self.context_tables:
            self.context_label.setStyleSheet(
                'color: %s;' % theme_color('fg_dim'))
            text += i18n.t('ai_sql.context_ref').format(
                names=', '.join(map(str, self.context_tables[:8])))
        else:
            # 明确提示没有库表上下文；生成仍可用于纯描述性 DDL，
            # 但不能让用户误以为已经参考了当前库。
            self.context_label.setStyleSheet('color: #d7ba7d;')
            text += i18n.t('ai_sql.context_unavailable')
        self.context_label.setText(text)

    # ---------- 生成 / 示例 ----------

    def generate(self):
        description = self.description.toPlainText().strip()
        if not description:
            self._show_error(i18n.t('ai_sql.prompt_required'))
            return None
        self.generate_btn.setEnabled(False)
        self.status.setText(i18n.t('ai_sql.generating'))
        try:
            if self.current_kind() == 'procedure':
                result = self.assistant.generate_procedure(
                    description, self.context_tables, self.context_columns)
            else:
                result = self.assistant.generate_table(
                    description, self.context_tables, self.context_columns)
            self.show_result(result)
            return result
        except AISQLUnavailableError as exc:
            self._show_error(i18n.t('ai_sql.unavailable').format(error=exc))
        except AISQLGenerationError as exc:
            self._show_error(
                i18n.t('ai_sql.generate_failed').format(error=exc))
        except AISQLParseError as exc:
            self._show_error(
                i18n.t('ai_sql.parse_failed').format(error=exc))
        except Exception as exc:                      # noqa: BLE001
            self._show_error(i18n.t('ai_sql.failed').format(error=exc))
        finally:
            self.generate_btn.setEnabled(True)
        return None

    def load_selected_example(self):
        example_id = self.example_combo.currentData()
        example = ai_examples.get_example(example_id)
        if example is None:
            self._show_error(i18n.t('ai_sql.example_missing'))
            return None
        example = ai_examples.localized_example(example, i18n.lang)
        self.last_result = None
        self.last_error = ''
        self.preview.setPlainText(example['sql'])
        self.explanation.setText(i18n.t('ai_sql.example_detail').format(
            description=example['description'],
            warning=example['warning']))
        validation = validate_sql(example['sql'])
        self._update_execute_state(validation)
        self.status.setText(i18n.t('ai_sql.offline_loaded'))
        self.status.setStyleSheet('color: #89d185;')
        return example

    def show_result(self, result):
        self.last_result = result
        self.last_error = ''
        self.preview.setPlainText(result.sql or '')
        self.explanation.setText(result.explanation or '')
        self.procedure_hint.setText('')
        if result.capability:
            notes = result.capability.get('notes') or []
            self.procedure_hint.setText(
                i18n.t('ai_sql.engine_notes').format(
                    notes='\n'.join('• ' + n for n in notes)))
        self._update_execute_state({
            'ok': result.valid, 'error': result.error})
        if not result.valid:
            self.status.setText(i18n.t('ai_sql.parser_invalid').format(
                error=result.error))
            self.status.setStyleSheet('color: #f48771;')
            return
        if result.engine_issues:
            self.status.setText(
                i18n.t('ai_sql.engine_incompatible').format(
                    issues='; '.join(result.engine_issues)))
            self.status.setStyleSheet('color: #f48771;')
            return
        self.status.setText(i18n.t('ai_sql.syntax_ok'))
        self.status.setStyleSheet('color: #89d185;')

    def _update_execute_state(self, validation):
        ok = bool(validation.get('ok'))
        self.fill_btn.setEnabled(bool(self.preview.toPlainText().strip()))
        engine_ok = True
        if self.last_result is not None:
            engine_ok = bool(self.last_result.engine_compatible)
        self.execute_btn.setEnabled(ok and engine_ok)

    def _show_error(self, message):
        self.last_error = str(message)
        self.last_result = None
        self.preview.setPlainText('')
        self.explanation.setText('')
        self.status.setText(str(message))
        self.status.setStyleSheet('color: #f48771;')
        self.fill_btn.setEnabled(False)
        self.execute_btn.setEnabled(False)

    # ---------- 插入 / 执行 ----------

    def fill_editor(self):
        sql = self.preview.toPlainText().strip()
        if not sql:
            return False
        self.insert_requested.emit(sql)
        self.status.setText(i18n.t('ai_sql.sent_editor'))
        self.status.setStyleSheet('color: #89d185;')
        return True

    def confirm_and_execute(self):
        sql = self.preview.toPlainText().strip()
        if not sql:
            return False
        validation = validate_sql(sql)
        if not validation['ok']:
            self._show_error(i18n.t('ai_sql.syntax_failed').format(
                error=validation['error']))
            return False
        if self.last_result is not None and not self.last_result.engine_compatible:
            self._show_error(
                i18n.t('ai_sql.engine_incompatible_exec').format(
                    issues='; '.join(self.last_result.engine_issues)))
            return False
        ret = QMessageBox.question(
            self, i18n.t('ai_sql.confirm_title'),
            i18n.t('ai_sql.confirm_body').format(sql=sql[:800]),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ret != QMessageBox.Yes:
            self.status.setText(i18n.t('ai_sql.cancelled'))
            self.status.setStyleSheet('color: #d7ba7d;')
            return False
        self.execute_requested.emit(sql)
        self.status.setText(i18n.t('ai_sql.sent_execute'))
        self.status.setStyleSheet('color: #89d185;')
        return True
