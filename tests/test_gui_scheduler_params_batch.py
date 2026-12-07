"""备份定时 / SQL 参数化 / 对象树批量导出回归。"""
from types import SimpleNamespace

from PySide6.QtWidgets import QApplication, QDialog, QFileDialog

from lightdb_studio.core import scheduler as scheduler_mod
from lightdb_studio.core.scheduler import ScheduledJob, Scheduler
from lightdb_studio.ui import backup_center as bc
from lightdb_studio.utils.sql_params import (
    parse_params, placeholder_count, to_pymysql_sql,
)


def _app():
    return QApplication.instance() or QApplication([])


def test_scheduler_backup_job_uses_runner(tmp_path, monkeypatch):
    monkeypatch.setattr(scheduler_mod, 'SCHEDULE_FILE',
                        tmp_path / 'schedules.json')
    calls = []

    def runner(job):
        calls.append(job.name)
        return {'ok': True, 'output': 'backup done', 'rows': 0}

    sched = Scheduler(backup_runner=runner)
    job = ScheduledJob(
        name='每日备份', job_type='backup',
        backup_data_dir=str(tmp_path), backup_action='init')
    sched._execute(job)
    assert calls == ['每日备份']
    assert job.last_status == 'success'
    assert sched.history[-1].output == 'backup done'


def test_scheduler_backup_failure_is_explicit(tmp_path, monkeypatch):
    monkeypatch.setattr(scheduler_mod, 'SCHEDULE_FILE',
                        tmp_path / 'schedules.json')
    sched = Scheduler(backup_runner=lambda job: {
        'ok': False, 'error': 'data dir missing'})
    job = ScheduledJob(name='坏备份', job_type='backup')
    sched._execute(job)
    assert job.last_status == 'failed'
    assert 'data dir missing' in sched.history[-1].error


def test_job_editor_backup_fields(qapp):
    from lightdb_studio.ui.scheduler_panel import JobEditorDialog
    dlg = JobEditorDialog(conn_names=['c'])
    try:
        dlg.type_combo.setCurrentIndex(2)
        dlg.backup_data_edit.setText(r'D:\data_demo')
        dlg.backup_root_edit.setText(r'D:\backups')
        dlg.backup_action_combo.setCurrentIndex(1)
        dlg.backup_keep_spin.setValue(5)
        dlg.backup_keep_chains_spin.setValue(4)
        job = dlg.get_job()
        assert job.job_type == 'backup'
        assert job.backup_data_dir == r'D:\data_demo'
        assert job.backup_root == r'D:\backups'
        assert job.backup_action == 'incr'
        assert job.backup_keep == 5
        assert job.backup_keep_chains == 4
    finally:
        dlg.close()


def test_sql_param_conversion_and_validation():
    sql = "SELECT * FROM t WHERE a=? AND b=? AND c LIKE '%x%'"
    assert placeholder_count(sql) == 2
    assert to_pymysql_sql(sql) == (
        "SELECT * FROM t WHERE a=%s AND b=%s AND c LIKE '%%x%%'")
    assert parse_params('NULL\n1\n2.5\nTRUE\nAlice') == [
        None, 1, 2.5, True, 'Alice']
    assert placeholder_count("SELECT '?' AS q") == 0


def test_param_query_dialog_accepts_matching_params(qapp):
    from lightdb_studio.ui.param_query import ParameterizedQueryDialog
    dlg = ParameterizedQueryDialog('SELECT * FROM t WHERE id=?')
    try:
        dlg.params_edit.setPlainText('7')
        dlg._validate_and_accept()
        assert dlg.result() == QDialog.Accepted
        assert dlg.result_query() == ('SELECT * FROM t WHERE id=%s', [7])
    finally:
        dlg.close()


def test_object_tree_batch_export(tmp_path, monkeypatch, qapp):
    from lightdb_studio.ui.object_tree import ObjectTree

    class FakeConn:
        config = SimpleNamespace(name='c')

        def query(self, sql):
            return ['id', 'name'], [[1, 'a']]

    tree = ObjectTree()
    try:
        tree.connections['c'] = FakeConn()
        monkeypatch.setattr(
            QFileDialog, 'getExistingDirectory',
            staticmethod(lambda *args, **kwargs: str(tmp_path)))
        result = tree._export_tables_batch(['t1'], 'c', 'd')
        assert result['ok'] is True, result
        assert (tmp_path / 't1.csv').read_text(encoding='utf-8')
    finally:
        tree.close()


def test_next_chain_dir_generates_under_root(tmp_path):
    first = bc.next_chain_dir(tmp_path)
    first.mkdir()
    second = bc.next_chain_dir(tmp_path)
    assert first.parent == tmp_path
    assert second.parent == tmp_path
    assert first != second


def test_prune_old_chains_keeps_newest(tmp_path):
    import os
    chains = []
    for i in range(4):
        chain = tmp_path / f'chain_{i}'
        chain.mkdir()
        (chain / 'chain_manifest.json').write_text('{}', encoding='utf-8')
        os.utime(chain, (1000 + i, 1000 + i))
        chains.append(chain)
    result = bc.prune_old_chains(tmp_path, 2)
    assert result['ok'] is True, result
    assert (tmp_path / 'chain_2').is_dir()
    assert (tmp_path / 'chain_3').is_dir()
    assert not (tmp_path / 'chain_0').exists()
    assert not (tmp_path / 'chain_1').exists()
    # protect 可强制保留一条旧链
    chain = tmp_path / 'keep_me'
    chain.mkdir()
    (chain / 'chain_manifest.json').write_text('{}', encoding='utf-8')
    os.utime(chain, (1, 1))
    result = bc.prune_old_chains(tmp_path, 1, protect=[chain])
    assert result['ok'] is True
    assert chain.is_dir()
