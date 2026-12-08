"""结果表格复制 / 右键菜单 / 导出选中（从 result_table.py 拆出）。"""
from PySide6.QtWidgets import QApplication, QFileDialog, QMenu, QMessageBox

from ..utils.i18n import i18n


class ResultTableCopyMixin:
    """复制、右键菜单、导出选中行。"""

    def _selected_matrix(self):
            """返回 (rows, cols) 选中的矩形单元格原始值；无选择返回 ([], [], [])。"""
            if self._virtual_active:
                selection = self.virtual_view.selectionModel()
                indexes = sorted(selection.selectedIndexes(),
                                 key=lambda i: (i.row(), i.column())) \
                    if selection is not None else []
                if not indexes:
                    return [], [], []
                rows = sorted({i.row() for i in indexes})
                cols = sorted({i.column() for i in indexes})
                matrix = [[self._raw_value(r, c) for c in cols] for r in rows]
                return rows, cols, matrix
            ranges = self.table.selectedRanges()
            if not ranges:
                # 兜底：某些无焦点/非可见状态下 selectRow 不一定产生 selectedRanges，
                # 但 clipboard 操作仍应可用 → 回退到当前单元格（真实 GUI 点击行时
                # 一定会有 ranges，这里只影响脚本/测试环境）。
                cur = self.table.currentIndex()
                if cur is not None and cur.isValid():
                    return [cur.row()], [cur.column()], [
                        [self._raw_value(cur.row(), cur.column())]]
                return [], [], []
            rng = ranges[0]
            rows = list(range(rng.topRow(), rng.bottomRow() + 1))
            cols = list(range(rng.leftColumn(), rng.rightColumn() + 1))
            matrix = [[self._raw_value(r, c) for c in cols] for r in rows]
            return rows, cols, matrix

    def selected_block_text(self, include_headers=False):
            rows, cols, matrix = self._selected_matrix()
            if not rows:
                return ''
            lines = []
            if include_headers:
                lines.append('\t'.join(self._column_name(c) for c in cols))
            for row in matrix:
                lines.append('\t'.join(
                    'NULL' if v is None else str(v) for v in row))
            return '\n'.join(lines)

    def copy_selection(self, include_headers=False):
            text = self.selected_block_text(include_headers=include_headers)
            if text:
                QApplication.clipboard().setText(text)
            return text

    def copy_with_headers(self):
            return self.copy_selection(include_headers=True)

    def copy_without_headers(self):
            return self.copy_selection(include_headers=False)

    def copy_column_names(self):
            """复制选中列的列名（未选中时取当前单元格所在列）。"""
            rows, cols, matrix = self._selected_matrix()
            if not cols:
                current = self.table.currentColumn()
                if current < 0:
                    return ''
                cols = [current]
            names = [self._column_name(c) for c in cols]
            text = ', '.join(names)
            QApplication.clipboard().setText(text)
            self.info_label.setText(
                i18n.t('result.copied_columns').format(n=len(names)))
            return text

    def copy_as_sql_literals(self):
            """把选中单元格转成 SQL 常量（字符串加引号、NULL/数字原样）。"""
            rows, cols, matrix = self._selected_matrix()
            if not rows:
                return ''
            values = [value for row in matrix for value in row]
            text = ', '.join(self._sql_literal(value) for value in values)
            QApplication.clipboard().setText(text)
            self.info_label.setText(
                i18n.t('result.copied_sql_literals').format(n=len(values)))
            return text

    def copy_as_where_in(self):
            """把选中行的某一列复制成 `col IN (v1, v2, ...)`。"""
            rows, cols, matrix = self._selected_matrix()
            if not rows or not cols:
                return ''
            index = 0
            if not self._virtual_active:
                current = self.table.currentColumn()
                if current in cols:
                    index = cols.index(current)
            name = self._column_name(cols[index])
            values = [self._sql_literal(row[index]) for row in matrix]
            text = f"{name} IN ({', '.join(values)})"
            QApplication.clipboard().setText(text)
            self.info_label.setText(
                i18n.t('result.copied_where_in').format(n=len(values)))
            return text

    def copy_as_update_set(self):
            """把选中行的各列复制成 `col = value, ...`（UPDATE SET 片段）。"""
            rows, cols, matrix = self._selected_matrix()
            if not rows or not cols:
                return ''
            row = matrix[0]
            parts = [f"{self._column_name(cols[i])} = "
                     f"{self._sql_literal(row[i])}"
                     for i in range(len(cols))]
            text = ', '.join(parts)
            QApplication.clipboard().setText(text)
            self.info_label.setText(
                i18n.t('result.copied_update').format(n=len(parts)))
            return text

    @staticmethod
    def _sql_literal(value):
            if value is None:
                return 'NULL'
            if isinstance(value, bool):
                return '1' if value else '0'
            if isinstance(value, (int, float)):
                return repr(value)
            if isinstance(value, bytes):
                return "0x" + value.hex()
            s = str(value).replace('\\', '\\\\').replace("'", "\\'")
            return f"'{s}'"

    def copy_as_insert(self, table_name='result'):
            rows, cols, matrix = self._selected_matrix()
            if not rows:
                return ''
            names = ', '.join('`%s`' % self._column_name(c).replace('`', '``')
                              for c in cols)
            values = []
            for row in matrix:
                literals = ', '.join(self._sql_literal(v) for v in row)
                values.append(f'({literals})')
            sql = (f'INSERT INTO `{table_name}` ({names}) VALUES\n'
                   + ',\n'.join(values) + ';')
            QApplication.clipboard().setText(sql)
            return sql

    def copy_as_csv(self):
            import csv as _csv
            import io
            rows, cols, matrix = self._selected_matrix()
            if not rows:
                return ''
            buf = io.StringIO()
            writer = _csv.writer(buf)
            writer.writerow([self._column_name(c) for c in cols])
            for row in matrix:
                writer.writerow(['' if v is None else v for v in row])
            text = buf.getvalue()
            QApplication.clipboard().setText(text)
            return text

    def build_copy_menu(self, parent=None):
            menu = QMenu(parent or self)
            act = menu.addAction(i18n.t('result.copy.block'))
            act.triggered.connect(self.copy_without_headers)
            act = menu.addAction(i18n.t('result.copy.block_headers'))
            act.triggered.connect(self.copy_with_headers)
            menu.addSeparator()
            act = menu.addAction(i18n.t('result.copy.as_insert'))
            act.triggered.connect(self.copy_as_insert)
            act = menu.addAction(i18n.t('result.copy.as_csv'))
            act.triggered.connect(self.copy_as_csv)
            menu.addSeparator()
            act = menu.addAction(i18n.t('result.copy.column_names'))
            act.triggered.connect(self.copy_column_names)
            act = menu.addAction(i18n.t('result.copy.as_sql_literals'))
            act.triggered.connect(self.copy_as_sql_literals)
            act = menu.addAction(i18n.t('result.copy.as_where_in'))
            act.triggered.connect(self.copy_as_where_in)
            act = menu.addAction(i18n.t('result.copy.as_update_set'))
            act.triggered.connect(self.copy_as_update_set)
            return menu

    def build_context_menu(self, parent=None):
            menu = QMenu(parent or self)
            menu.addMenu(self.build_copy_menu(menu))
            menu.addSeparator()
            act = menu.addAction(i18n.t('result.copy.cell_detail'))
            act.triggered.connect(self._show_current_cell_detail)
            act = menu.addAction(i18n.t('action.row_detail'))
            act.triggered.connect(self._show_current_row_detail)
            act = menu.addAction(i18n.t('result.copy.export_csv'))
            act.triggered.connect(lambda: self._export_selected_ui('csv'))
            act = menu.addAction(i18n.t('result.copy.export_xlsx'))
            act.triggered.connect(lambda: self._export_selected_ui('xlsx'))
            act = menu.addAction(i18n.t('result.copy.export_json'))
            act.triggered.connect(lambda: self._export_selected_ui('json'))
            act = menu.addAction(i18n.t('result.copy.export_sql'))
            act.triggered.connect(lambda: self._export_selected_ui('sql_insert'))
            menu.addSeparator()
            act = menu.addAction(i18n.t('result.copy.column_visibility'))
            act.triggered.connect(self._open_column_visibility_dialog)
            return menu

    def _on_cell_context_menu(self, pos):
            self.build_context_menu().exec(self.table.viewport().mapToGlobal(pos))

    def _show_current_cell_detail(self):
            cell = self.table.currentItem()
            if cell is None:
                return
            self.show_cell_detail(cell.row(), cell.column())

    def selected_rows_data(self):
            rows, cols, matrix = self._selected_matrix()
            if not rows:
                return [], []
            return [self._column_name(c) for c in cols], matrix

    def export_selected(self, filepath, fmt=None):
            """仅导出选中行（CSV/XLSX/JSON/SQL INSERT）。"""
            columns, rows = self.selected_rows_data()
            if not rows:
                return {'ok': False, 'error': i18n.t('result.export.no_selection'), 'rows': 0,
                        'path': str(filepath) if filepath else ''}
            fmt = fmt or (str(filepath).rsplit('.', 1)[-1].lower()
                          if filepath and '.' in str(filepath) else 'csv')
            aliases = {'sql': 'sql_insert', 'insert': 'sql_insert'}
            fmt = aliases.get(fmt, fmt)
            if fmt not in ('csv', 'xlsx', 'json', 'sql_insert'):
                return {'ok': False, 'error': i18n.t('result.export.unsupported').format(fmt=fmt),
                        'rows': 0}
            try:
                from .import_export import write_export_chunked
                write_export_chunked(str(filepath), columns, rows, fmt=fmt)
                return {'ok': True, 'path': str(filepath), 'rows': len(rows),
                        'columns': len(columns), 'format': fmt, 'error': ''}
            except Exception as exc:                      # noqa: BLE001
                return {'ok': False, 'error': i18n.t('result.export.failed').format(error=exc),
                        'rows': 0, 'path': str(filepath)}

    def _export_selected_ui(self, fmt):
            from PySide6.QtWidgets import QMessageBox, QFileDialog
            columns, rows = self.selected_rows_data()
            if not rows:
                QMessageBox.information(self, i18n.t('result.export.dialog_title'), i18n.t('result.export.no_selection'))
                return {'ok': False, 'error': '未选择行'}
            extension = {'sql_insert': 'sql', 'sql': 'sql'}.get(fmt, fmt)
            path, _ = QFileDialog.getSaveFileName(
                self, i18n.t('result.export.dialog_title'), f'selection.{extension}',
                f'{extension.upper()} (*.{extension})')
            if not path:
                return {'ok': False, 'error': i18n.t('result.export.cancelled')}
            result = self.export_selected(path, fmt=fmt)
            if not result.get('ok'):
                QMessageBox.warning(self, i18n.t('result.export.failed_title'), result.get('error', ''))
            return result
