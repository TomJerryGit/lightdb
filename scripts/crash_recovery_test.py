#!/usr/bin/env python3
"""进程崩溃恢复测试（200k 数据集，默认 2 次强制终止）。

父进程先复制一份独立数据目录，再启动写入子进程；子进程达到目标写入数后
被强制终止（Windows TerminateProcess / POSIX SIGKILL），父进程重新打开
数据库并验证：

  * 崩溃前 WAL 非空、btstats 存在但可能过期；
  * WAL redo/undo 后已报告成功的行都存在；
  * 行数、最大 ID 连续一致；
  * 恢复后 clean shutdown / reopen 行数一致且 open 快速。

注意：这是进程崩溃（kill），不是断电/掉缓存；不覆盖掉电持久性语义。

示例：
  python scripts/crash_recovery_test.py \
    --source-dir D:\\lightdb_capacity\\data_200k_2k_idx7 \
    --work-dir D:\\lightdb_capacity\\data_crash_200k \
    --iterations 2 --kill-after-rows 500 \
    --report _analysis_tmp\\crash_200k.json
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lightdb import __version__  # noqa: E402
from lightdb.db.database import Database  # noqa: E402
from lightdb.sql.executor import Executor  # noqa: E402

SCHEMA = 'lightdb-crash-recovery/1'


def _now():
    return time.strftime('%Y-%m-%dT%H:%M:%S')


def _write_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    payload = json.dumps(obj, ensure_ascii=False, indent=2) + '\n'
    # Windows 上父进程同时读 progress 文件时 os.replace 偶发 WinError 5；
    # 进度文件写入失败不应杀死被测子进程。
    for attempt in range(30):
        try:
            tmp.write_text(payload, encoding='utf-8')
            os.replace(tmp, path)
            return
        except OSError:
            if attempt == 29:
                raise
            time.sleep(0.02)


def _read_progress(path: Path):
    for _ in range(3):
        try:
            return json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            time.sleep(0.02)
    return None


def _row_value(ex, pk):
    """返回 (存在, v)；用于 mixed 用例的行级校验。"""
    rr = ex.execute_sql('SELECT v FROM cap WHERE id = %d' % int(pk), {})
    if (not isinstance(rr, dict) or rr.get('type') == 'error'
            or not rr.get('rows')):
        return False, None
    return True, rr['rows'][0][0]


def _pick_mixed_ids(ex, base_next, count):
    """从表尾下探 count 个确定存在的 id（点查，不做全表 ORDER BY）。"""
    ids = []
    probe = int(base_next) - 1
    attempts = 0
    while probe > 0 and len(ids) < count and attempts < 5000:
        if _row_value(ex, probe)[0]:
            ids.append(probe)
        probe -= 1
        attempts += 1
    return ids[:count]


def _child(args):
    """持续写入；只写进度文件，不安装 clean-shutdown 处理器。"""
    db = Database(str(Path(args.work_dir).resolve()))
    ex = Executor(db)
    tbl = db.get_table('cap')
    base_rows = int(tbl.bt.count())
    base_next = int(tbl._next_pk)
    idx = base_next
    rows_ok = 0
    errors = 0
    payload = "'" + ('x' * args.payload_bytes) + "'"
    progress = Path(args.progress)
    if args.mode == 'mixed':
        mixed = int(getattr(args, 'mixed_rows', 8))
        ids = _pick_mixed_ids(ex, base_next, mixed * 4)
        if len(ids) < mixed * 4:
            raise RuntimeError('not enough existing ids for mixed: %d' % len(ids))
        committed = {'inserts': [], 'updates': [], 'deletes': []}
        loser = {'inserts': [], 'updates': [], 'deletes': []}
        next_id = base_next
        errors = 0
        for i in range(mixed):
            one = 'committed-ins-%d' % next_id
            r = ex.execute_sql(
                "INSERT INTO cap VALUES (%d, '%s', 0)" % (next_id, one), {})
            if isinstance(r, dict) and r.get('type') != 'error':
                committed['inserts'].append({'id': next_id, 'v': 0,
                                             'payload': one})
                next_id += 1
            else:
                errors += 1
        for j, pk in enumerate(ids[:mixed]):
            old_ok, old_v = _row_value(ex, pk)
            if not old_ok:
                errors += 1
                continue
            new_v = 1000000 + j
            r = ex.execute_sql(
                "UPDATE cap SET v = %d WHERE id = %d" % (new_v, pk), {})
            if isinstance(r, dict) and r.get('type') != 'error':
                committed['updates'].append(
                    {'id': pk, 'old': old_v, 'new': new_v})
            else:
                errors += 1
        for pk in ids[mixed:mixed * 2]:
            old_ok, old_v = _row_value(ex, pk)
            if not old_ok:
                errors += 1
                continue
            r = ex.execute_sql('DELETE FROM cap WHERE id = %d' % pk, {})
            if isinstance(r, dict) and r.get('type') != 'error':
                committed['deletes'].append({'id': pk, 'old': old_v})
            else:
                errors += 1

        session = {}
        begin = ex.execute_sql('BEGIN', session)
        if not isinstance(begin, dict) or begin.get('type') == 'error':
            raise RuntimeError('mixed BEGIN failed: %r' % (begin,))
        for i in range(mixed):
            one = 'loser-ins-%d' % next_id
            r = ex.execute_sql(
                "INSERT INTO cap VALUES (%d, '%s', 0)" % (next_id, one),
                session)
            if isinstance(r, dict) and r.get('type') != 'error':
                loser['inserts'].append({'id': next_id, 'v': 0,
                                         'payload': one})
                next_id += 1
            else:
                errors += 1
        for j, pk in enumerate(ids[mixed * 2:mixed * 3]):
            old_ok, old_v = _row_value(ex, pk)
            if not old_ok:
                errors += 1
                continue
            new_v = 2000000 + j
            r = ex.execute_sql(
                "UPDATE cap SET v = %d WHERE id = %d" % (new_v, pk),
                session)
            if isinstance(r, dict) and r.get('type') != 'error':
                loser['updates'].append(
                    {'id': pk, 'old': old_v, 'new': new_v})
            else:
                errors += 1
        for pk in ids[mixed * 3:mixed * 4]:
            old_ok, old_v = _row_value(ex, pk)
            if not old_ok:
                errors += 1
                continue
            r = ex.execute_sql('DELETE FROM cap WHERE id = %d' % pk, session)
            if isinstance(r, dict) and r.get('type') != 'error':
                loser['deletes'].append({'id': pk, 'old': old_v})
            else:
                errors += 1
        _write_json(progress, {
            'mode': 'mixed', 'base_rows': base_rows, 'base_next': base_next,
            'committed': committed, 'loser': loser, 'errors': errors,
            'ready': True, 'pid': os.getpid(), 'ts': _now()})
        # 故意不 COMMIT / 不 shutdown；等父进程 TerminateProcess。
        while True:
            time.sleep(0.2)
    if args.mode == 'uncommitted':
        session = {}
        begin = ex.execute_sql('BEGIN', session)
        if not isinstance(begin, dict) or begin.get('type') == 'error':
            raise RuntimeError('BEGIN failed: %r' % (begin,))
        for i in range(int(args.uncommitted_rows)):
            idx = base_next + i
            r = ex.execute_sql(
                "INSERT INTO cap VALUES (%d, %s, %d)" % (idx, payload, 0),
                session)
            if isinstance(r, dict) and r.get('type') != 'error':
                rows_ok += 1
                last_id = idx
            else:
                errors += 1
        _write_json(progress, {
            'mode': 'uncommitted', 'base_rows': base_rows,
            'base_next': base_next, 'inserted': rows_ok,
            'last_id': last_id if rows_ok else base_next - 1,
            'errors': errors, 'ready': True,
            'pid': os.getpid(), 'ts': _now()})
        # 故意不 COMMIT / 不 shutdown；等父进程 TerminateProcess。
        while True:
            time.sleep(0.2)
    _write_json(progress, {'base_rows': base_rows, 'base_next': base_next,
                           'base_next_id': idx, 'rows_ok': 0,
                           'last_id': idx - 1, 'errors': 0,
                           'pid': os.getpid(), 'ts': _now()})
    while True:
        r = ex.execute_sql(
            "INSERT INTO cap VALUES (%d, %s, %d)" % (idx, payload, 0), {})
        if isinstance(r, dict) and r.get('type') != 'error':
            rows_ok += 1
            last_id = idx
        else:
            errors += 1
            last_id = idx - 1
        idx += 1
        if rows_ok % 15 == 0:
            _write_json(progress, {
                'base_rows': base_rows, 'base_next': base_next,
                'base_next_id': idx, 'rows_ok': rows_ok,
                'last_id': last_id, 'errors': errors,
                'pid': os.getpid(), 'ts': _now()})
        if errors and errors % 10 == 0:
            time.sleep(0.05)


def _prepare(work_dir: Path, source_dir: Path, report: dict):
    if source_dir is not None:
        if work_dir.exists():
            shutil.rmtree(work_dir)
        t0 = time.perf_counter()
        shutil.copytree(source_dir, work_dir)
        report['copy_seconds'] = round(time.perf_counter() - t0, 3)
        report['source_dir'] = str(source_dir)
    t0 = time.perf_counter()
    db = Database(str(work_dir))
    tbl = db.get_table('cap')
    rows = int(tbl.bt.count())
    nxt = int(tbl._next_pk)
    db.shutdown()
    report['prepare_open_seconds'] = round(time.perf_counter() - t0, 3)
    report['prepare_rows'] = rows
    report['prepare_next_pk'] = nxt
    return rows, nxt


def _start_child(work_dir: Path, progress: Path, log: Path,
                 payload_bytes: int, mode: str, uncommitted_rows: int,
                 mixed_rows: int = 8):
    if progress.exists():
        progress.unlink()
    log.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(Path(__file__).resolve()),
           '--child', '--work-dir', str(work_dir),
           '--progress', str(progress), '--payload-bytes',
           str(payload_bytes), '--mode', mode,
           '--uncommitted-rows', str(uncommitted_rows),
           '--mixed-rows', str(mixed_rows)]
    fh = open(log, 'w', encoding='utf-8')
    proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=fh, stderr=subprocess.STDOUT)
    fh.close()
    return proc


def _run_iteration(work_dir: Path, progress: Path, log: Path,
                   kill_after_rows: int, timeout: int,
                   payload_bytes: int, mode: str, uncommitted_rows: int,
                   mixed_rows: int,
                   report: dict):
    proc = _start_child(work_dir, progress, log, payload_bytes, mode,
                        uncommitted_rows, mixed_rows)
    t0 = time.perf_counter()
    prog = None
    while time.perf_counter() - t0 < timeout:
        prog = _read_progress(progress)
        if prog:
            if mode in ('uncommitted', 'mixed') and prog.get('ready'):
                break
            if (mode not in ('uncommitted', 'mixed')
                    and int(prog.get('rows_ok', 0)) >= kill_after_rows):
                break
        if proc.poll() is not None:
            break
        time.sleep(0.02)
    result = {'started_at': _now(), 'pid': proc.pid, 'mode': mode}
    if prog is None:
        prog = _read_progress(progress) or {}
    result.update({k: prog.get(k) for k in
                   ('base_rows', 'base_next', 'base_next_id', 'rows_ok',
                    'last_id', 'errors', 'inserted')})
    if mode == 'uncommitted':
        result['uncommitted_rows'] = int(prog.get('inserted') or 0)
        result['uncommitted_last_id'] = int(prog.get('last_id') or 0)
        result['rows_ok'] = 0
        result['reached_target'] = bool(prog.get('ready'))
    elif mode == 'mixed':
        for key in ('committed', 'loser', 'errors'):
            result[key] = prog.get(key)
        result['reached_target'] = bool(prog.get('ready'))
    else:
        result['reached_target'] = bool(
            int(prog.get('rows_ok', 0) or 0) >= kill_after_rows)
    if proc.poll() is None:
        proc.kill()                 # TerminateProcess / SIGKILL: 不给清理机会
    try:
        result['child_exit_code'] = proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()
        result['child_exit_code'] = proc.wait(timeout=30)
    result['kill_seconds'] = round(time.perf_counter() - t0, 3)
    result['wal_before_bytes'] = (
        (work_dir / 'cap.wal').stat().st_size
        if (work_dir / 'cap.wal').exists() else None)
    result['btstats_before_exists'] = (work_dir / 'cap.btstats').is_file()
    return result


def _recover_and_verify(work_dir: Path, report: dict):
    mode = report.get('mode', 'autocommit')
    # 在 Database 打开前直接分析 WAL：committed_ops 应该被 redo，
    # loser_ops 属于未提交事务，应该被 undo。
    try:
        from lightdb.storage.wal import WAL
        w = WAL(str(work_dir / 'cap.wal'))
        committed, loser = w.analyze()
        w.close()
        report['wal_committed_ops'] = len(committed)
        report['wal_loser_ops'] = len(loser)
    except Exception as exc:
        report['wal_analyze_error'] = str(exc)
    t0 = time.perf_counter()
    db = Database(str(work_dir))         # 这里触发 WAL 恢复
    open_s = time.perf_counter() - t0
    tbl = db.get_table('cap')
    ex = Executor(db)
    rows_after = int(tbl.bt.count())
    next_after = int(tbl._next_pk)
    last_recovered = next_after - 1
    base_rows = int(report.get('base_rows') or 0)
    report['rows_after_recovery'] = rows_after
    report['next_pk_after_recovery'] = next_after
    report['last_id_after_recovery'] = last_recovered
    report['recovery_open_seconds'] = round(open_s, 3)
    report['wal_after_bytes'] = int(tbl.wal.size_bytes())
    if mode == 'uncommitted':
        last_uncommitted = int(
            report.get('uncommitted_last_id') or report.get('last_id') or 0)
        report['uncommitted_last_id'] = last_uncommitted
        rr = None
        if last_uncommitted:
            rr = ex.execute_sql(
                'SELECT v FROM cap WHERE id = %d' % last_uncommitted, {})
        present = bool(
            isinstance(rr, dict) and rr.get('type') != 'error'
            and rr.get('rows'))
        report['uncommitted_last_id_absent'] = not present
        report['uncommitted_last_row'] = rr.get('rows') if rr else None
        report['rows_match_base'] = (rows_after == base_rows)
        report['next_pk_match_base'] = (
            next_after == int(report.get('base_next') or 0))
        report['contiguous_rows'] = None
    elif mode == 'mixed':
        committed = report.get('committed') or {}
        loser = report.get('loser') or {}
        c_ins = committed.get('inserts') or []
        c_upd = committed.get('updates') or []
        c_del = committed.get('deletes') or []
        l_ins = loser.get('inserts') or []
        l_upd = loser.get('updates') or []
        l_del = loser.get('deletes') or []
        base_next = int(report.get('base_next') or 0)
        # bt.count() 统计 BTree 索引项：DELETE 留墓碑索引项，所以不减少计数；
        # 可见行数 = base + inserts - deletes，另由 committed_deletes_absent 校验。
        expected_rows = base_rows + len(c_ins)
        expected_next = base_next + len(c_ins)
        report['expected_rows'] = expected_rows
        report['expected_visible_rows'] = expected_rows - len(c_del)
        report['expected_next_pk'] = expected_next
        report['rows_match_expected'] = (rows_after == expected_rows)
        report['next_pk_match_expected'] = (next_after == expected_next)
        report['committed_inserts_ok'] = all(
            _row_value(ex, i['id']) == (True, i['v']) for i in c_ins)
        report['committed_updates_ok'] = all(
            _row_value(ex, i['id']) == (True, i['new']) for i in c_upd)
        report['committed_deletes_absent'] = all(
            not _row_value(ex, i['id'])[0] for i in c_del)
        report['loser_inserts_absent'] = all(
            not _row_value(ex, i['id'])[0] for i in l_ins)
        report['loser_updates_restored'] = all(
            _row_value(ex, i['id']) == (True, i['old']) for i in l_upd)
        report['loser_deletes_restored'] = all(
            _row_value(ex, i['id']) == (True, i['old']) for i in l_del)
        expected_committed = len(c_ins) + len(c_upd) + len(c_del)
        expected_loser = len(l_ins) + len(l_upd) + len(l_del)
        report['wal_committed_expected'] = expected_committed
        report['wal_loser_expected'] = expected_loser
        report['wal_ops_match'] = (
            int(report.get('wal_committed_ops') or 0) == expected_committed
            and int(report.get('wal_loser_ops') or 0) == expected_loser)
    else:
        report['reported_rows'] = int(report.get('rows_ok') or 0)
        report['reported_last_id'] = int(report.get('last_id') or 0)
        report['reported_last_id_present'] = False
        if report['reported_last_id']:
            rr = ex.execute_sql(
                'SELECT v FROM cap WHERE id = %d' % report['reported_last_id'],
                {})
            report['reported_last_id_present'] = bool(
                isinstance(rr, dict) and rr.get('type') != 'error'
                and rr.get('rows'))
            report['reported_last_row'] = rr.get('rows')
        # 所有新行都是连续 id；允许最后一条未提交的 INSERT 被 undo。
        report['rows_cover_reported'] = (
            rows_after >= base_rows + report['reported_rows'])
        report['last_id_cover_reported'] = (
            last_recovered >= report['reported_last_id'])
        report['contiguous_rows'] = (
            rows_after == base_rows + max(
                0, last_recovered - int(report.get('base_next') or 0) + 1))
    try:
        t1 = time.perf_counter()
        db.shutdown()
        report['post_recovery_shutdown_seconds'] = round(
            time.perf_counter() - t1, 3)
    except Exception as exc:
        report['shutdown_error'] = str(exc)
        report['ok'] = False
        return report
    # clean reopen should use fresh btstats and not need recovery scan
    t2 = time.perf_counter()
    db2 = Database(str(work_dir))
    report['clean_reopen_seconds'] = round(time.perf_counter() - t2, 3)
    rows2 = int(db2.get_table('cap').bt.count())
    report['clean_reopen_rows'] = rows2
    report['clean_reopen_match'] = (rows2 == rows_after)
    db2.shutdown()
    common_ok = bool(
        report.get('clean_reopen_match')
        and report.get('btstats_before_exists')
        and report.get('reached_target')
        and int(report.get('wal_before_bytes') or 0) > 0)
    if mode == 'uncommitted':
        report['ok'] = bool(
            common_ok
            and report.get('rows_match_base')
            and report.get('next_pk_match_base')
            and report.get('uncommitted_last_id_absent')
            and int(report.get('wal_loser_ops') or 0) > 0
            and int(report.get('wal_committed_ops') or 0) == 0)
    elif mode == 'mixed':
        report['ok'] = bool(
            common_ok
            and report.get('rows_match_expected')
            and report.get('next_pk_match_expected')
            and report.get('committed_inserts_ok')
            and report.get('committed_updates_ok')
            and report.get('committed_deletes_absent')
            and report.get('loser_inserts_absent')
            and report.get('loser_updates_restored')
            and report.get('loser_deletes_restored')
            and report.get('wal_ops_match')
            and int(report.get('errors') or 0) == 0
            and int(report.get('wal_committed_ops') or 0) > 0
            and int(report.get('wal_loser_ops') or 0) > 0)
    else:
        report['ok'] = bool(
            common_ok
            and report.get('rows_cover_reported')
            and report.get('last_id_cover_reported')
            and report.get('reported_last_id_present')
            and report.get('contiguous_rows')
            and int(report.get('wal_committed_ops') or 0) > 0)
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description='LightDB 进程崩溃恢复测试')
    ap.add_argument('--source-dir', default='',
                    help='复制此 200k 数据目录作为独立工作目录')
    ap.add_argument('--work-dir', required=True)
    ap.add_argument('--iterations', type=int, default=2)
    ap.add_argument('--kill-after-rows', type=int, default=500)
    ap.add_argument('--timeout', type=int, default=120)
    ap.add_argument('--payload-bytes', type=int, default=2048)
    ap.add_argument('--mode', choices=('autocommit', 'uncommitted', 'mixed'),
                    default='autocommit')
    ap.add_argument('--uncommitted-rows', type=int, default=50)
    ap.add_argument('--mixed-rows', type=int, default=8)
    ap.add_argument('--report', default=str(
        ROOT / '_analysis_tmp' / 'crash_recovery_report.json'))
    ap.add_argument('--child', action='store_true', help=argparse.SUPPRESS)
    ap.add_argument('--progress', default='', help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if args.child:
        _child(args)
        return 0
    source = Path(args.source_dir).resolve() if args.source_dir else None
    work = Path(args.work_dir).resolve()
    report_path = Path(args.report)
    report = {'schema': SCHEMA, 'started_at': _now(),
              'lightdb_version': __version__, 'work_dir': str(work),
              'mode': args.mode,
              'iterations': [], 'gate': {'ok': False}}
    try:
        _prepare(work, source, report)
        progress = report_path.with_name(report_path.stem + '.progress.json')
        for i in range(args.iterations):
            log = report_path.with_name(report_path.stem + f'.child{i + 1}.log')
            rec = _run_iteration(work, progress, log, args.kill_after_rows,
                                 args.timeout, args.payload_bytes,
                                 args.mode, args.uncommitted_rows,
                                 args.mixed_rows, {})
            rec['iteration'] = i + 1
            rec = _recover_and_verify(work, rec)
            report['iterations'].append(rec)
            print('[crash] iteration %d ok=%s rows_after=%s '
                  'recovery_open=%.2fs clean_open=%.2fs' % (
                      i + 1, rec.get('ok'), rec.get('rows_after_recovery'),
                      rec.get('recovery_open_seconds') or 0,
                      rec.get('clean_reopen_seconds') or 0), flush=True)
        report['gate'] = {
            'ok': all(x.get('ok') for x in report['iterations']),
            'checks': [{'iteration': x['iteration'], 'ok': x.get('ok')}
                       for x in report['iterations']],
        }
    except Exception:
        report['error'] = traceback.format_exc()
        report['gate'] = {'ok': False, 'checks': []}
    report['ended_at'] = _now()
    _write_json(report_path, report)
    print('[crash] gate: %s' % ('PASS' if report['gate'].get('ok') else 'FAIL'))
    print('[crash] report: %s' % report_path)
    return 0 if report['gate'].get('ok') else 1


if __name__ == '__main__':
    sys.exit(main())
