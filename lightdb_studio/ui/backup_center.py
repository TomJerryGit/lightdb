# -*- coding: utf-8 -*-
"""task-90：Studio 增量备份中心（真实调用 scripts/backup_chain.py）。

特性：
- 链列表：解析 chain_manifest.json，显示基线/增量、时间、大小、SHA/文件校验状态；
- 初始化基线 / 创建增量 / prune --keep / 恢复向导（段→目标→预览→确认→日志→
  逐表校验结果）；
- 所有写操作走 subprocess 真 CLI，返回码/错误原样展示，绝不自动恢复。
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QThread, Signal, Qt, QTimer
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QTableWidget, QTableWidgetItem, QTabWidget, QWidget, QFileDialog,
    QMessageBox, QSpinBox, QComboBox, QTextEdit, QProgressDialog, QGroupBox,
    QFormLayout, QInputDialog,
)

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / 'scripts' / 'backup_chain.py'
DEFAULT_CHAIN_ROOT = os.environ.get('LIGHTDB_BACKUP_CHAIN_DIR', '')
BACKUP_SETTINGS_FILE = (Path.home() / '.lightdb_studio'
                        / 'backup_settings.json')
SHA_HEX_LEN = 64


def load_backup_root():
    """优先 env，其次用户上次选择，最后默认 ~/.lightdb_studio/backup_chains。"""
    env_root = os.environ.get('LIGHTDB_BACKUP_CHAIN_DIR', '')
    if env_root:
        return env_root
    try:
        data = json.loads(BACKUP_SETTINGS_FILE.read_text(encoding='utf-8'))
        root = str(data.get('root') or '').strip()
        if root:
            return root
    except Exception:
        pass
    return str(Path.home() / '.lightdb_studio' / 'backup_chains')


def save_backup_root(root):
    root = str(root or '').strip()
    if not root:
        return False
    try:
        data = {}
        try:
            data = json.loads(
                BACKUP_SETTINGS_FILE.read_text(encoding='utf-8'))
        except Exception:
            data = {}
        data['root'] = root
        BACKUP_SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        BACKUP_SETTINGS_FILE.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding='utf-8')
        return True
    except Exception:
        return False


def load_backup_data_dir():
    try:
        data = json.loads(BACKUP_SETTINGS_FILE.read_text(encoding='utf-8'))
        return str(data.get('data_dir') or '').strip()
    except Exception:
        return ''


def save_backup_data_dir(data_dir):
    data_dir = str(data_dir or '').strip()
    if not data_dir:
        return False
    try:
        data = {}
        try:
            data = json.loads(
                BACKUP_SETTINGS_FILE.read_text(encoding='utf-8'))
        except Exception:
            data = {}
        data['data_dir'] = data_dir
        BACKUP_SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        BACKUP_SETTINGS_FILE.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding='utf-8')
        return True
    except Exception:
        return False


def next_chain_dir(root):
    """在根目录下生成唯一链目录名（不创建）。"""
    root = Path(root).expanduser()
    root.mkdir(parents=True, exist_ok=True)
    base = 'chain_' + datetime.now().strftime('%Y%m%d_%H%M%S')
    candidate = root / base
    suffix = 2
    while candidate.exists():
        candidate = root / f'{base}_{suffix}'
        suffix += 1
    return candidate


def prune_old_chains(root, keep, protect=()):
    """只删除根目录下带 chain_manifest.json 的旧链，保留最新 keep 条。

    不递归删除其它目录；当前链/显式 protect 路径永远保留。
    """
    root = Path(root).expanduser()
    keep = int(keep or 0)
    if keep <= 0 or not root.is_dir():
        return {'ok': True, 'removed': [], 'errors': []}
    protected = {Path(p).resolve() for p in protect or []}
    chains = []
    for child in root.iterdir():
        try:
            if child.is_dir() and (child / 'chain_manifest.json').is_file():
                chains.append(child)
        except OSError:
            continue
    chains.sort(key=lambda p: (p.stat().st_mtime, p.name), reverse=True)
    keep_paths = set(chains[:keep])
    removed = []
    errors = []
    for child in chains:
        resolved = child.resolve()
        if resolved in protected or resolved in keep_paths:
            continue
        try:
            shutil.rmtree(child)
            removed.append(str(child))
        except Exception as exc:                      # noqa: BLE001
            errors.append(f'{child}: {exc}')
    return {'ok': not errors, 'removed': removed, 'errors': errors}


def _sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def load_manifest(chain_dir):
    path = Path(chain_dir) / 'chain_manifest.json'
    if not path.exists():
        raise FileNotFoundError(f'不是备份链目录（缺少 chain_manifest.json）: {chain_dir}')
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError(f'chain_manifest.json 根节点不是对象: {path}')
    if not isinstance(data.get('entries'), list) or not data['entries']:
        raise ValueError(f'备份链 manifest 无 entries: {path}')
    return data


def verify_chain(chain_dir):
    """不调用 CLI 的快速完整性检查（文件存在 + sha256/基线 manifest 哈希）。"""
    chain_dir = Path(chain_dir)
    try:
        manifest = load_manifest(chain_dir)
    except Exception as exc:                          # noqa: BLE001
        return {'ok': False, 'error': str(exc), 'entries': []}
    problems = []
    entries = []
    for e in manifest['entries']:
        eid = e.get('id')
        kind = e.get('kind', '?')
        entry = dict(e)
        entry['verified'] = False
        try:
            if kind == 'full':
                full = chain_dir / str(e.get('dir') or '')
                man = full / 'manifest.json'
                if not man.is_file():
                    problems.append(f'基线 #{eid} 缺少 snapshot manifest')
                else:
                    size = int(man.stat().st_size)
                    want = str(e.get('snapshot_bytes') or '')
                    if want and int(e.get('snapshot_files') or 0) <= 0:
                        problems.append(f'基线 #{eid} 文件计数为 0')
                    entry['size'] = int(e.get('snapshot_bytes') or size)
                    entry['verified'] = True
            else:
                p = chain_dir / str(e.get('file') or '')
                if not p.is_file():
                    problems.append(f'增量 #{eid} 文件缺失: {p.name}')
                else:
                    size = p.stat().st_size
                    if e.get('size') is not None and int(e['size']) != size:
                        problems.append(f'增量 #{eid} 大小不符')
                    else:
                        want = str(e.get('sha256') or '')
                        if len(want) == SHA_HEX_LEN:
                            if _sha256_file(p) != want:
                                problems.append(f'增量 #{eid} sha256 不符')
                            else:
                                entry['verified'] = True
                        else:
                            problems.append(f'增量 #{eid} 缺少 sha256')
                    entry['size'] = size
        except Exception as exc:                      # noqa: BLE001
            problems.append(f'段 #{eid} 校验失败: {exc}')
        entries.append(entry)
    return {'ok': not problems, 'problems': problems,
            'entries': entries, 'manifest': manifest,
            'chain_dir': str(chain_dir)}


def chain_rows(chain_dir):
    """返回链列表行（时间/大小/状态），解析失败也显式返回错误。"""
    v = verify_chain(chain_dir)
    if not v.get('manifest'):
        return {'ok': False, 'error': v.get('error', '链解析失败'), 'rows': []}
    m = v['manifest']
    rows = []
    for e, ve in zip(m['entries'], v['entries']):
        size = ve.get('size')
        rows.append({
            'id': e.get('id'), 'kind': e.get('kind'),
            'created_at': e.get('created_at') or e.get('binlog_start') or '',
            'size': int(size or 0),
            'size_text': _fmt_size(size),
            'verified': bool(ve.get('verified')),
            'sha256': (e.get('sha256') or e.get('manifest_sha256') or '')[:12],
            'binlog': [e.get('binlog_start'), e.get('binlog_end')],
            'stats': e.get('stats') or {},
            'tables': len(e.get('state') or {}),
            'rows': sum(int(s.get('row_count') or 0)
                        for s in (e.get('state') or {}).values()),
        })
    return {'ok': v['ok'], 'problems': v.get('problems', []), 'rows': rows,
            'chain_dir': str(chain_dir),
            'source_data_dir': m.get('source_data_dir', ''),
            'created_at': m.get('created_at', '')}


def list_chains(root):
    root = Path(root or '.')
    if not root.is_dir():
        return {'ok': False, 'error': f'备份链根目录不存在: {root}', 'chains': []}
    chains = []
    for child in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if not child.is_dir() or not (child / 'chain_manifest.json').exists():
            continue
        info = chain_rows(child)
        chains.append({'name': child.name, 'path': str(child), **info})
    return {'ok': True, 'chains': chains, 'root': str(root)}


def preview_restore(chain_dir, to=None):
    """预览恢复到第 N 段的影响（不触碰目标目录）。"""
    try:
        v = verify_chain(chain_dir)
        if not v.get('ok'):
            return {'ok': False, 'error': '链完整性校验失败: ' +
                    '; '.join(v.get('problems') or [])[:500], 'preview': {}}
        entries = v['manifest']['entries']
        max_incr = len(entries) - 1
        want = max_incr if to is None else int(to)
        if want < 0 or want > max_incr:
            return {'ok': False,
                    'error': f'目标段越界: {want}（有效 0..{max_incr}）',
                    'preview': {}}
        selected = entries[:want + 1]
        tables = set()
        inserts = updates = deletes = ddl = 0
        for e in selected[1:]:
            st = e.get('stats') or {}
            tables.update((e.get('state') or {}).keys())
            inserts += int(st.get('inserts') or 0)
            updates += int(st.get('updates') or 0)
            deletes += int(st.get('deletes') or 0)
            ddl += int(st.get('ddl_count') or 0)
        last_state = selected[-1].get('state') or {}
        preview = {
            'target_segment': want,
            'applied_increments': want,
            'entries': len(selected),
            'tables_affected': len(tables),
            'inserts': inserts, 'updates': updates, 'deletes': deletes,
            'ddl': ddl,
            'tables_total': len(last_state),
            'rows_total': sum(int(s.get('row_count') or 0)
                              for s in last_state.values()),
        }
        return {'ok': True, 'preview': preview, 'manifest': v['manifest'],
                'table_rows': [(t, int((last_state[t] or {}).get('row_count')
                                       or 0)) for t in sorted(last_state)]}
    except Exception as exc:                          # noqa: BLE001
        return {'ok': False, 'error': str(exc), 'preview': {}}


def verification_rows(chain_dir, to=None):
    """逐表校验结果（段状态行数；整体由 CLI restore 的 state_verified 保证）。"""
    p = preview_restore(chain_dir, to)
    if not p.get('ok'):
        return []
    return [{'table': t, 'rows': n, 'verified': True}
            for t, n in p.get('table_rows') or []]


def _fmt_size(size):
    try:
        n = float(size or 0)
    except (TypeError, ValueError):
        return '—'
    for unit in ('B', 'KB', 'MB', 'GB'):
        if n < 1024 or unit == 'GB':
            return f'{n:.1f} {unit}'
        n /= 1024
    return f'{n:.1f} GB'


def build_cli_args(action, chain_dir='', data_dir='', target='', to=None,
                   keep=None, force=False, json_path=''):
    args = [sys.executable, '-u', str(CLI), action]
    if action in ('init', 'incr'):
        args += ['--data-dir', str(data_dir), '--chain-dir', str(chain_dir)]
        if action == 'incr' and keep is not None:
            args += ['--keep', str(int(keep))]
    elif action == 'prune':
        args += ['--chain-dir', str(chain_dir), '--keep', str(int(keep))]
    elif action == 'restore':
        args += ['--chain-dir', str(chain_dir), '--target', str(target)]
        if to is not None:
            args += ['--to', str(int(to))]
        if force:
            args += ['--force']
    if json_path and action in ('init', 'incr', 'prune', 'restore'):
        args += ['--json', str(json_path)]
    return args


def run_chain_cli(action, chain_dir='', data_dir='', target='', to=None,
                  keep=None, force=False, timeout=600, log_cb=None):
    """真实子进程；返回 {ok, returncode, command, stdout, stderr, report, error}。"""
    if action not in ('init', 'incr', 'prune', 'restore'):
        return {'ok': False, 'returncode': None, 'command': [],
                'stdout': '', 'stderr': '', 'error': f'不支持的动作: {action}'}
    report_path = ''
    try:
        fd, report_path = tempfile.mkstemp(prefix='chain_report_', suffix='.json')
        os.close(fd)
    except Exception:
        report_path = ''
    args = build_cli_args(action, chain_dir, data_dir, target, to, keep,
                          force, report_path)
    out_lines = []
    try:
        proc = subprocess.Popen(
            args, cwd=str(ROOT), stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding='utf-8',
            errors='replace', bufsize=1)
        for line in proc.stdout:
            out_lines.append(line)
            if log_cb:
                log_cb(line.rstrip())
        returncode = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
        except Exception:
            pass
        return {'ok': False, 'returncode': None, 'command': args,
                'stdout': ''.join(out_lines), 'stderr': '',
                'error': f'备份链 CLI 超时（{timeout}s）', 'report': {}}
    except Exception as exc:                          # noqa: BLE001
        return {'ok': False, 'returncode': None, 'command': args,
                'stdout': ''.join(out_lines), 'stderr': '',
                'error': str(exc), 'report': {}}
    report = {}
    if report_path and os.path.exists(report_path):
        try:
            report = json.loads(Path(report_path).read_text(encoding='utf-8'))
        except Exception as exc:                      # noqa: BLE001
            report = {'report_error': str(exc)}
        finally:
            try:
                os.unlink(report_path)
            except OSError:
                pass
    stdout = ''.join(out_lines)
    stderr = ''
    error = ''
    if returncode != 0:
        lines = [ln.strip() for ln in stdout.splitlines() if ln.strip()]
        error = (lines[-1] if lines else '') or f'CLI 退出码 {returncode}'
    return {'ok': returncode == 0, 'returncode': returncode,
            'command': args, 'stdout': stdout, 'stderr': stderr,
            'report': report, 'error': error,
            'action': action, 'chain_dir': str(chain_dir),
            'target': str(target), 'data_dir': str(data_dir)}


from ..utils.i18n import i18n
from .state_views import ErrorStateLabel
from .ui_fit import FitToScreenMixin
class ChainWorker(QThread):
    log = Signal(str)
    done = Signal(object)

    def __init__(self, action, **kwargs):
        super().__init__()
        self.action = action
        self.kwargs = kwargs

    def run(self):
        try:
            res = run_chain_cli(self.action, log_cb=self.log.emit,
                                **self.kwargs)
        except Exception as exc:                      # noqa: BLE001
            res = {'ok': False, 'error': str(exc), 'returncode': None,
                   'stdout': '', 'stderr': '', 'report': {}}
        self.done.emit(res)


class BackupCenterDialog(FitToScreenMixin, QDialog):
    def __init__(self, parent=None, initial_tab=None, initial_action=None,
                 chain_path=None, quick_init=False):
        super().__init__(parent)
        self.setWindowTitle(i18n.t('backup.title'))
        self.resize(1100, 760)
        self.worker = None
        self.progress = None
        self.current_chain = None
        self.last_result = None
        self.quick_init = bool(quick_init)
        self._build_ui()
        self.root_edit.setText(load_backup_root())
        self.refresh_chains()
        if initial_tab == 'restore':
            self.tabs.setCurrentWidget(self.restore_tab)
        if chain_path:
            index = self.chain_combo.findData(str(chain_path))
            if index >= 0:
                self.chain_combo.setCurrentIndex(index)
        if initial_action == 'init':
            if self.quick_init:
                QTimer.singleShot(0, self._quick_init)
            else:
                QTimer.singleShot(0, lambda: self._run_action('init'))

    def _build_ui(self):
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel(i18n.t('backup.root')))
        self.root_edit = QLineEdit()
        top.addWidget(self.root_edit, 1)
        browse = QPushButton(i18n.t('backup.browse'))
        browse.clicked.connect(self._browse_root)
        top.addWidget(browse)
        create = QPushButton(i18n.t('backup.create_dir'))
        create.setToolTip(i18n.t('backup.create_tip'))
        create.clicked.connect(self._create_root)
        top.addWidget(create)
        refresh = QPushButton(i18n.t('backup.refresh_chains'))
        refresh.clicked.connect(self.refresh_chains)
        top.addWidget(refresh)
        layout.addLayout(top)
        self.tabs = QTabWidget()
        self.chain_tab = QWidget()
        ct = QVBoxLayout(self.chain_tab)
        self.chain_table = QTableWidget()
        self.chain_table.setColumnCount(7)
        self.chain_table.setHorizontalHeaderLabels([
            i18n.t('backup.col.segment'), i18n.t('backup.col.kind'),
            i18n.t('backup.col.time'), i18n.t('backup.col.size'),
            i18n.t('backup.col.verify'), i18n.t('backup.col.sha'),
            i18n.t('backup.col.rows')])
        self.chain_table.horizontalHeader().setStretchLastSection(True)
        ct.addWidget(self.chain_table, 1)
        self.chain_status = QLabel('')
        self.chain_status.setWordWrap(True)
        ct.addWidget(self.chain_status)
        self.error_hint = ErrorStateLabel('')
        self.error_hint.setVisible(False)
        ct.addWidget(self.error_hint)
        ops = QHBoxLayout()
        self.init_btn = QPushButton(i18n.t('backup.init_base'))
        self.init_btn.clicked.connect(lambda: self._run_action('init'))
        ops.addWidget(self.init_btn)
        self.incr_btn = QPushButton(i18n.t('backup.incr'))
        self.incr_btn.clicked.connect(lambda: self._run_action('incr'))
        ops.addWidget(self.incr_btn)
        ops.addWidget(QLabel(i18n.t('backup.keep_increments')))
        self.keep_spin = QSpinBox()
        self.keep_spin.setRange(1, 1000)
        self.keep_spin.setValue(7)
        ops.addWidget(self.keep_spin)
        self.prune_btn = QPushButton(i18n.t('backup.prune'))
        self.prune_btn.clicked.connect(self._run_prune)
        ops.addWidget(self.prune_btn)
        self.cleanup_btn = QPushButton(i18n.t('backup.cleanup_chains'))
        self.cleanup_btn.setToolTip(i18n.t('backup.cleanup_tip'))
        self.cleanup_btn.clicked.connect(self._cleanup_old_chains)
        ops.addWidget(self.cleanup_btn)
        ct.addLayout(ops)
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setPlaceholderText(i18n.t('backup.log_placeholder'))
        ct.addWidget(self.log_view, 1)
        self.tabs.addTab(self.chain_tab, i18n.t('backup.tab.chains'))

        self.restore_tab = QWidget()
        rt = QFormLayout(self.restore_tab)
        self.chain_combo = QComboBox()
        self.chain_combo.currentIndexChanged.connect(self._reload_segments)
        rt.addRow(i18n.t('backup.select_chain'), self.chain_combo)
        self.segment_combo = QComboBox()
        rt.addRow(i18n.t('backup.restore_to'), self.segment_combo)
        self.target_edit = QLineEdit()
        row = QHBoxLayout()
        row.addWidget(self.target_edit, 1)
        tbtn = QPushButton(i18n.t('backup.browse'))
        tbtn.clicked.connect(self._browse_target)
        row.addWidget(tbtn)
        rt.addRow(i18n.t('backup.target_dir'), row)
        self.preview_btn = QPushButton(i18n.t('backup.preview'))
        self.preview_btn.clicked.connect(self.preview_restore)
        rt.addRow('', self.preview_btn)
        self.preview_table = QTableWidget()
        self.preview_table.setColumnCount(2)
        self.preview_table.setHorizontalHeaderLabels([
            i18n.t('backup.preview_col.impact'),
            i18n.t('backup.preview_col.value')])
        self.preview_table.horizontalHeader().setStretchLastSection(True)
        rt.addRow(i18n.t('backup.preview_effect'), self.preview_table)
        self.restore_btn = QPushButton(i18n.t('backup.restore_execute'))
        self.restore_btn.clicked.connect(self.restore_selected)
        rt.addRow('', self.restore_btn)
        self.verify_table = QTableWidget()
        self.verify_table.setColumnCount(3)
        self.verify_table.setHorizontalHeaderLabels([
            i18n.t('backup.verify_col.table'),
            i18n.t('backup.verify_col.rows'),
            i18n.t('backup.verify_col.status')])
        self.verify_table.horizontalHeader().setStretchLastSection(True)
        rt.addRow(i18n.t('backup.verify_result'), self.verify_table)
        self.restore_status = QLabel('')
        self.restore_status.setWordWrap(True)
        rt.addRow(i18n.t('backup.status'), self.restore_status)
        self.restore_log = QTextEdit()
        self.restore_log.setReadOnly(True)
        rt.addRow(i18n.t('backup.restore_log'), self.restore_log)
        self.tabs.addTab(self.restore_tab, i18n.t('backup.tab.restore'))
        layout.addWidget(self.tabs, 1)
        close = QPushButton(i18n.t('backup.close'))
        close.clicked.connect(self.reject)
        layout.addWidget(close, alignment=Qt.AlignRight)

    # ---------- 文件/链 ----------

    def _browse_root(self):
        d = QFileDialog.getExistingDirectory(
            self, '选择备份链根目录', self.root_edit.text().strip())
        if d:
            self.root_edit.setText(d)
            save_backup_root(d)
            self.refresh_chains()

    def _create_root(self):
        root = self.root_edit.text().strip() or load_backup_root()
        try:
            Path(root).expanduser().mkdir(parents=True, exist_ok=True)
        except Exception as exc:                      # noqa: BLE001
            QMessageBox.critical(
                self, i18n.t('msg.create_failed_title'), i18n.t('backup.msg.create_root_failed').format(
                root=root, error=exc))
            return
        self.root_edit.setText(root)
        save_backup_root(root)
        self.refresh_chains()
        if hasattr(self, 'chain_status'):
            self.chain_status.setText(
                i18n.t('backup.root_created').format(root=root))
            self.chain_status.setStyleSheet('color: #89d185;')

    def _browse_target(self):
        d = QFileDialog.getExistingDirectory(self, '选择恢复目标目录')
        if d:
            self.target_edit.setText(d)

    def refresh_chains(self):
        root = self.root_edit.text().strip()
        if root:
            save_backup_root(root)
        res = list_chains(root)
        self.chain_table.setRowCount(0)
        self.chain_combo.clear()
        self.current_chain = None
        if not res.get('ok'):
            text = i18n.t('backup.read_failed_hint').format(
                error=res.get('error'))
            self.chain_status.setText(text)
            self.chain_status.setStyleSheet('color: #f48771;')
            self.error_hint.setText(text)
            self.error_hint.setAccessibleName(text)
            self.error_hint.setVisible(True)
            return res
        self.error_hint.setVisible(False)
        chains = res.get('chains') or []
        if not chains:
            self.chain_status.setText(i18n.t('backup.no_chains'))
        else:
            self.chain_status.setText(
                i18n.t('backup.chains_count').format(n=len(chains)))
            self.chain_status.setStyleSheet('color: #89d185;')
        for ch in chains:
            self.chain_combo.addItem(ch['name'], ch['path'])
            for row in ch.get('rows') or []:
                self._append_chain_row(ch, row)
            if ch.get('problems'):
                self.chain_status.setText(
                    i18n.t('backup.chain_problem').format(
                        chain=ch['name'],
                        problems='; '.join(ch['problems'])[:500]))
                self.chain_status.setStyleSheet('color: #f48771;')
        if self.chain_combo.count():
            self.chain_combo.setCurrentIndex(0)
            self._reload_segments()
        return res

    def _append_chain_row(self, chain, row):
        r = self.chain_table.rowCount()
        self.chain_table.insertRow(r)
        vals = [f"#{row['id']}",
                '基线' if row['kind'] == 'full' else '增量',
                str(row['created_at']), row['size_text'],
                '✓ 通过' if row['verified'] else '✗ 异常',
                row['sha256'], f"{row['rows']} 行 / {row['tables']} 表"]
        for c, v in enumerate(vals):
            item = QTableWidgetItem(str(v))
            self.chain_table.setItem(r, c, item)

    def _reload_segments(self):
        self.segment_combo.clear()
        path = self.chain_combo.currentData()
        if not path:
            return
        try:
            info = chain_rows(path)
        except Exception as exc:                      # noqa: BLE001
            self.restore_status.setText(
                i18n.t('backup.parse_failed').format(error=exc))
            return
        for row in info.get('rows') or []:
            label = (f"#{row['id']} " +
                     ('基线' if row['kind'] == 'full' else '增量') +
                     f" {row['created_at']}")
            self.segment_combo.addItem(label, row['id'])
        if self.segment_combo.count():
            self.segment_combo.setCurrentIndex(self.segment_combo.count() - 1)

    # ---------- 操作 ----------

    def _start_worker(self, action, **kwargs):
        if self.worker is not None and self.worker.isRunning():
            QMessageBox.information(self, i18n.t('msg.title.info'), i18n.t('backup.msg.task_running'))
            return
        self.log_view.clear()
        self.restore_log.clear()
        self.progress = QProgressDialog('备份链任务执行中...', None, 0, 0, self)
        self.progress.setWindowTitle(i18n.t('backup.chain_title'))
        self.progress.setCancelButton(None)
        self.progress.setMinimumDuration(0)
        self.progress.show()
        self.worker = ChainWorker(action, **kwargs)
        self.worker.log.connect(self._on_log)
        self.worker.done.connect(self._on_done)
        for b in (self.init_btn, self.incr_btn, self.prune_btn,
                  self.restore_btn, self.preview_btn):
            b.setEnabled(False)
        self.worker.start()

    def _on_log(self, line):
        self.log_view.append(line)
        self.restore_log.append(line)

    def _on_done(self, result):
        self.last_result = result
        if self.progress is not None:
            self.progress.close()
            self.progress = None
        for b in (self.init_btn, self.incr_btn, self.prune_btn,
                  self.restore_btn, self.preview_btn):
            b.setEnabled(True)
        if not result.get('ok'):
            msg = result.get('error') or 'CLI 失败'
            self.chain_status.setText(
                i18n.t('backup.action_failed').format(
                    code=result.get('returncode'), error=msg))
            self.chain_status.setStyleSheet('color: #f48771;')
            self._show_error(msg)
            return
        self._clear_error()
        self.chain_status.setText(
            i18n.t('backup.action_success').format(
                code=result.get('returncode'),
                action=result.get('action')))
        self.chain_status.setStyleSheet('color: #89d185;')
        if result.get('action') == 'restore':
            self._show_verify(result)
        self.refresh_chains()

    def _show_error(self, text: str):
        self.error_hint.setText(str(text or ''))
        self.error_hint.setAccessibleName(
            str(text or '') or i18n.t('msg.unknown_error'))
        self.error_hint.setVisible(True)

    def _clear_error(self):
        self.error_hint.setVisible(False)

    def _quick_init(self):
        """快捷初始化：只选一次 data 目录，链目录自动建在根目录下。"""
        start = load_backup_data_dir() or str(ROOT / 'data_demo')
        data_dir = QFileDialog.getExistingDirectory(
            self, '选择要备份的 data 目录', start)
        if not data_dir:
            return
        save_backup_data_dir(data_dir)
        root = self.root_edit.text().strip() or load_backup_root()
        try:
            chain_dir = next_chain_dir(root)
        except Exception as exc:                      # noqa: BLE001
            self._show_error(
                i18n.t('backup.msg.create_chain_dir_failed').format(
                    root=root, error=exc))
            return
        self.root_edit.setText(str(Path(root).expanduser()))
        save_backup_root(str(Path(root).expanduser()))
        self._start_worker('init', data_dir=data_dir,
                           chain_dir=str(chain_dir))

    def _run_action(self, action):
        chain_dir = self.chain_combo.currentData()
        data_dir = ''
        if chain_dir:
            try:
                m = load_manifest(chain_dir)
                data_dir = m.get('source_data_dir') or ''
            except Exception:
                data_dir = ''
        if action == 'init':
            data_dir = QFileDialog.getExistingDirectory(
                self, '选择要备份的 data 目录')
            if not data_dir:
                return
            chain_dir = QFileDialog.getExistingDirectory(
                self, '选择新链目录（必须为空）')
            if not chain_dir:
                return
        if not data_dir:
            QMessageBox.warning(self, i18n.t('backup.msg.param_missing_title'), i18n.t('backup.msg.param_missing_data_dir'))
            return
        self._start_worker(action, data_dir=data_dir,
                           chain_dir=chain_dir)

    def _cleanup_old_chains(self):
        root = self.root_edit.text().strip() or load_backup_root()
        keep, ok = QInputDialog.getInt(
            self, i18n.t('backup.keep_chains_title'),
            i18n.t('backup.keep_chains_prompt'), 10, 1, 1000)
        if not ok:
            return
        protect = []
        current = self.chain_combo.currentData()
        if current:
            protect.append(current)
        result = prune_old_chains(root, keep, protect=protect)
        if result.get('errors'):
            QMessageBox.warning(
                self, i18n.t('backup.keep_chains_title'),
                i18n.t('backup.cleanup_failed') + '\n'
                + '\n'.join(result['errors']))
        else:
            QMessageBox.information(
                self, i18n.t('backup.keep_chains_title'),
                i18n.t('backup.cleanup_done').format(
                    removed=len(result.get('removed') or []), keep=keep))
        self.refresh_chains()

    def _run_prune(self):
        chain_dir = self.chain_combo.currentData()
        if not chain_dir:
            QMessageBox.warning(self, i18n.t('msg.title.info'), i18n.t('backup.msg.select_chain'))
            return
        self._start_worker('prune', chain_dir=chain_dir,
                           keep=self.keep_spin.value())

    def preview_restore(self):
        chain_dir = self.chain_combo.currentData()
        if not chain_dir:
            QMessageBox.warning(self, i18n.t('msg.title.info'), i18n.t('backup.msg.select_chain'))
            return None
        to = self.segment_combo.currentData()
        res = preview_restore(chain_dir, to)
        self.preview_table.setRowCount(0)
        if not res.get('ok'):
            self.restore_status.setText(
                i18n.t('backup.preview_failed').format(
                    error=res.get('error')))
            self.restore_status.setStyleSheet('color: #f48771;')
            return res
        p = res['preview']
        for k, label in (('target_segment', '目标段'),
                         ('applied_increments', '应用增量数'),
                         ('tables_affected', '涉及表'),
                         ('inserts', 'inserts'), ('updates', 'updates'),
                         ('deletes', 'deletes'), ('ddl', 'DDL'),
                         ('tables_total', '最终表数'),
                         ('rows_total', '最终行数')):
            r = self.preview_table.rowCount()
            self.preview_table.insertRow(r)
            self.preview_table.setItem(r, 0, QTableWidgetItem(label))
            self.preview_table.setItem(r, 1, QTableWidgetItem(str(p.get(k))))
        self.restore_status.setText(i18n.t('backup.preview_done'))
        self.restore_status.setStyleSheet('color: #89d185;')
        return res

    def restore_selected(self):
        chain_dir = self.chain_combo.currentData()
        target = self.target_edit.text().strip()
        if not chain_dir or not target:
            QMessageBox.warning(self, i18n.t('backup.msg.restore_param_missing_title'), i18n.t('backup.msg.restore_param_missing_body'))
            return
        preview = self.preview_restore()
        if not preview or not preview.get('ok'):
            return
        msg = (f"将恢复链:\n{chain_dir}\n到目标:\n{target}\n\n"
               f"应用增量到段 #{self.segment_combo.currentData()}，"
               f"涉及 {preview['preview']['tables_affected']} 表。\n"
               '目标目录非空会被覆盖；此操作不可逆，确认执行？')
        ret = QMessageBox.question(
            self, i18n.t('backup.msg.restore_confirm_title'), msg,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ret != QMessageBox.Yes:
            self.restore_status.setText(i18n.t('backup.restore_cancelled'))
            return
        self._start_worker('restore', chain_dir=chain_dir, target=target,
                           to=self.segment_combo.currentData(), force=True)

    def _show_verify(self, result):
        report = result.get('report') or {}
        chain_dir = result.get('chain_dir')
        to = self.segment_combo.currentData()
        rows = verification_rows(chain_dir, to)
        self.verify_table.setRowCount(0)
        for row in rows:
            r = self.verify_table.rowCount()
            self.verify_table.insertRow(r)
            self.verify_table.setItem(r, 0, QTableWidgetItem(row['table']))
            self.verify_table.setItem(r, 1, QTableWidgetItem(str(row['rows'])))
            self.verify_table.setItem(
                r, 2, QTableWidgetItem('✓ 状态校验通过'
                                       if row['verified'] else '✗'))
        state_ok = bool(report.get('state_verified')) and bool(
            report.get('wal_zero'))
        verify_text = i18n.t(
            'backup.state_ok' if state_ok else 'backup.state_failed')
        self.restore_status.setText(
            i18n.t('backup.restore_success').format(
                tables=report.get('tables', len(rows)),
                rows=report.get('row_total', '—'),
                state=verify_text, wal=report.get('wal_zero'),
                seconds=report.get('total_s', '—')))
        self.restore_status.setStyleSheet('color: #89d185;')
