#!/usr/bin/env python3
"""LightDB 持续 soak 测试（默认 20 分钟）。

针对已有 `cap(id, payload, v)` 表：
  * 10 个写线程持续单行 INSERT；
  * 2 个读线程做点查；
  * 周期采样 RSS、WAL、binlog、slowlog、checkpoint；
  * 超过阈值提前停止；
  * 结束时 clean shutdown + 重新打开，校验行数与最后写入点；
  * 输出 JSON 报告（含每次采样）。

示例：
  python scripts/soak_test.py \
    --data-dir D:\\lightdb_capacity\\data_1m_v405 \
    --report D:\\lightdb_project\\_analysis_tmp\\soak_1m_20min.json

注意：这是快速稳定性测试，不等价于 24h soak；通过也不代表长期无泄漏。
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import sys
import threading
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import psutil  # noqa: E402

from lightdb import __version__  # noqa: E402
from lightdb.db.database import Database  # noqa: E402
from lightdb.sql.executor import Executor  # noqa: E402

SOAK_SCHEMA = 'lightdb-soak/1'


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _rss_mb() -> float:
    try:
        return psutil.Process().memory_info().rss / (1024 * 1024)
    except Exception:
        return 0.0


def _percentile(values, q: float) -> float:
    if not values:
        return 0.0
    data = sorted(values)
    pos = (len(data) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(data) - 1)
    if lo == hi:
        return float(data[lo])
    return float(data[lo] + (data[hi] - data[lo]) * (pos - lo))


def _ok(result) -> bool:
    return isinstance(result, dict) and result.get('type') != 'error'


def _sql_literal(value: str) -> str:
    return "'" + str(value).replace('\\', '\\\\').replace("'", "''") + "'"


def _state_path(data_dir: Path) -> Path:
    # 4.0.6+ 把状态文件放在数据目录根；兼容旧布局。
    for path in (data_dir / '.binlog_state.json',
                 data_dir / 'binlog' / '.binlog_state.json'):
        if path.exists():
            return path
    return data_dir / '.binlog_state.json'


def _binlog_metrics(data_dir: Path, bl=None) -> dict:
    out = {'files': 0, 'bytes': 0, 'events': None,
           'state_exists': False, 'state_bytes': 0}
    # 活跃文件仍在追加，bl._files 的 size 只在轮转/重扫时刷新；
    # 字节数直接 stat 目录，file count/事件数仍来自内存索引。
    try:
        files = list((data_dir / 'binlog').glob('binlog.*'))
        out['files'] = len(files)
        out['bytes'] = sum(p.stat().st_size for p in files)
    except OSError:
        pass
    if bl is not None:
        try:
            out['events'] = sum(int(f.get('count', 0)) for f in bl._files)
        except Exception:
            pass
    state = _state_path(data_dir)
    try:
        out['state_exists'] = state.is_file()
        out['state_bytes'] = state.stat().st_size if state.exists() else 0
    except OSError:
        pass
    return out


def _slowlog_metrics(db, data_dir: Path) -> dict:
    out = {'bytes': 0, 'total': 0, 'rotations': 0, 'write_errors': 0,
           'threshold_ms': 0}
    try:
        snap = db.slowlog.snapshot()
        out.update({
            'bytes': int(snap.get('file_bytes', 0)),
            'total': int(snap.get('total', 0)),
            'rotations': int(snap.get('rotations', 0)),
            'write_errors': int(snap.get('write_errors', 0)),
            'threshold_ms': snap.get('threshold_ms', 0),
        })
    except Exception:
        try:
            out['bytes'] = (data_dir / 'slow.log').stat().st_size
        except OSError:
            pass
    return out


def _wal_metrics(tbl, db) -> dict:
    w = tbl.wal_status()
    cs = getattr(db, 'checkpoint_stats', {}) or {}
    return {
        'wal_bytes': int(w.get('wal_bytes', 0)),
        'wal_records': int(w.get('wal_records', 0)),
        'limit_bytes': int(w.get('limit_bytes', 0)),
        'limit_records': int(w.get('limit_records', 0)),
        'checkpoints': int(w.get('checkpoints', 0)),
        'db_checkpoint_calls': int(cs.get('calls', 0)),
        'dat_bytes': int(w.get('dat_bytes', 0)),
        'rows': int(w.get('rows', 0)),
    }


def _sample(db, tbl, data_dir: Path, bl, started: float,
            writers_ok: int, writers_err: int, readers_ok: int,
            readers_err: int) -> dict:
    wal = _wal_metrics(tbl, db)
    binlog = _binlog_metrics(data_dir, bl)
    slow = _slowlog_metrics(db, data_dir)
    mem = psutil.Process().memory_info()
    private_mb = getattr(mem, 'private', 0) or 0
    try:
        bp = tbl.bp.stats()
    except Exception:
        bp = {}
    try:
        lm = tbl.lock_manager.stats()
    except Exception:
        lm = {}
    try:
        disk = shutil.disk_usage(str(data_dir))
        free_gb = disk.free / (1024 ** 3)
    except OSError:
        free_gb = 0.0
    return {
        'ts': _utc_now(),
        'elapsed_s': round(time.perf_counter() - started, 2),
        'rss_mb': round(_rss_mb(), 2),
        'private_mb': round(private_mb / (1024 * 1024), 2),
        'free_disk_gb': round(free_gb, 3),
        'bp_pages': bp.get('pages_in_cache', 0),
        'bp_total_pages': bp.get('total_pages', 0),
        'bp_evictions': bp.get('evictions', 0),
        'bp_hits': bp.get('hits', 0),
        'bp_misses': bp.get('misses', 0),
        'bp_reused': bp.get('reused', 0),
        'lock_key_conds': lm.get('key_conds', 0),
        'lock_total_locks': lm.get('total_locks', 0),
        'wal_bytes': wal['wal_bytes'],
        'wal_records': wal['wal_records'],
        'wal_limit_bytes': wal['limit_bytes'],
        'checkpoints': wal['checkpoints'],
        'db_checkpoint_calls': wal['db_checkpoint_calls'],
        'dat_bytes': wal['dat_bytes'],
        'rows': wal['rows'],
        'binlog_files': binlog['files'],
        'binlog_bytes': binlog['bytes'],
        'binlog_events': binlog['events'],
        'binlog_state_exists': binlog['state_exists'],
        'binlog_state_bytes': binlog['state_bytes'],
        'slowlog_bytes': slow['bytes'],
        'slowlog_total': slow['total'],
        'slowlog_rotations': slow['rotations'],
        'slowlog_write_errors': slow['write_errors'],
        'write_ok': writers_ok,
        'write_err': writers_err,
        'read_ok': readers_ok,
        'read_err': readers_err,
    }


def _write_json(path: Path, report: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2, default=str)
        fh.write('\n')
    os.replace(tmp, path)


def run_soak(args) -> dict:
    data_dir = Path(args.data_dir).resolve()
    report = {
        'schema': SOAK_SCHEMA,
        'started_at': _utc_now(),
        'ended_at': None,
        'lightdb_version': __version__,
        'plan': {
            'data_dir': str(data_dir),
            'table': args.table,
            'duration_seconds': args.duration_seconds,
            'warmup_seconds': args.warmup_seconds,
            'sample_seconds': args.sample_seconds,
            'writers': args.writers,
            'readers': args.readers,
            'payload_bytes': args.payload_bytes,
            'rss_limit_mb': args.rss_limit_mb,
            'min_free_disk_gb': args.min_free_disk_gb,
            'max_errors': args.max_errors,
            'slowlog_limit_mb': args.slowlog_limit_mb,
            'note': '20-minute quick soak; not equivalent to 24h soak',
        },
        'baseline': {},
        'samples': [],
        'summary': {},
        'restart': {'ok': False},
        'gate': {'ok': False, 'checks': []},
        'errors': [],
    }
    if not data_dir.is_dir():
        report['errors'].append(f'data dir not found: {data_dir}')
        return report

    db = None
    threads = []
    stop_event = threading.Event()
    started = time.perf_counter()
    stats_lock = threading.Lock()
    stats = {
        'write_ok': 0, 'write_err': 0, 'read_ok': 0, 'read_err': 0,
        'errors': [], 'latencies': [],
    }
    last_ok = {}
    try:
        open_started = time.perf_counter()
        db = Database(str(data_dir))
        ex = Executor(db)
        tbl = db.get_table(args.table)
        base_rows = int(tbl.bt.count())
        base_next = int(tbl._next_pk)
        if base_rows <= 0:
            raise RuntimeError(f'table {args.table} is empty; need existing data')
        bl = None
        try:
            bl = db.binlog_log
        except Exception:
            pass
        report['open_seconds'] = round(
            time.perf_counter() - open_started, 3)
        started = time.perf_counter()
        first = _sample(db, tbl, data_dir, bl, started, 0, 0, 0, 0)
        report['baseline'] = {
            'rows': base_rows, 'next_pk': base_next,
            'wal_bytes': first['wal_bytes'],
            'wal_records': first['wal_records'],
            'checkpoints': first['checkpoints'],
            'binlog_files': first['binlog_files'],
            'binlog_bytes': first['binlog_bytes'],
            'binlog_events': first['binlog_events'],
            'slowlog_bytes': first['slowlog_bytes'],
            'slowlog_total': first['slowlog_total'],
            'rss_mb': first['rss_mb'],
            'free_disk_gb': first['free_disk_gb'],
        }
        report['samples'].append(first)
        payload = 'x' * int(args.payload_bytes)
        payload_sql = _sql_literal(payload)
        writer_count = int(args.writers)
        reader_count = int(args.readers)
        sample_started = [started]

        def writer_loop(wid: int):
            idx = base_next + wid
            local_err = 0
            local_errors = []
            while not stop_event.is_set():
                v = wid % 1000
                r = ex.execute_sql(
                    f'INSERT INTO {args.table} VALUES '
                    f'({idx}, {payload_sql}, {v})', {})
                if _ok(r):
                    last_ok[wid] = (idx, v)
                    with stats_lock:
                        stats['write_ok'] += 1
                else:
                    local_err += 1
                    with stats_lock:
                        stats['write_err'] += 1
                    if len(local_errors) < 3:
                        local_errors.append(f'writer {wid} id={idx}: {r}')
                idx += writer_count
                if local_err and local_err % 10 == 0:
                    # 避免持续错误时刷爆报告。
                    time.sleep(0.05)
                if args.writer_sleep_ms > 0:
                    # 表级锁下让读者有机会拿到锁；默认 0 保持吞吐型负载。
                    time.sleep(args.writer_sleep_ms / 1000.0)
            with stats_lock:
                stats['errors'].extend(local_errors)

        def reader_loop(rid: int):
            rng = random.Random(20261217 + rid)
            lats = []
            local_errors = []
            while not stop_event.is_set():
                idx = rng.randint(1, base_rows)
                t0 = time.perf_counter()
                r = ex.execute_sql(
                    f'SELECT v FROM {args.table} WHERE id = {idx}', {})
                dt = (time.perf_counter() - t0) * 1000
                lats.append(dt)
                if _ok(r):
                    with stats_lock:
                        stats['read_ok'] += 1
                else:
                    with stats_lock:
                        stats['read_err'] += 1
                    if len(local_errors) < 3:
                        local_errors.append(f'reader {rid} id={idx}: {r}')
                time.sleep(0.01)
            with stats_lock:
                stats['latencies'].extend(lats)
                stats['errors'].extend(local_errors)

        for w in range(writer_count):
            t = threading.Thread(target=writer_loop, args=(w,),
                                 name=f'soak-writer-{w}', daemon=True)
            threads.append(t)
            t.start()
        for r in range(reader_count):
            t = threading.Thread(target=reader_loop, args=(r,),
                                 name=f'soak-reader-{r}', daemon=True)
            threads.append(t)
            t.start()

        last_sample = started
        baseline_sample = None
        stop_reason = 'duration'
        while True:
            elapsed = time.perf_counter() - started
            if elapsed >= args.duration_seconds:
                stop_reason = 'duration'
                break
            if time.perf_counter() - last_sample >= args.sample_seconds:
                with stats_lock:
                    wok, werr = stats['write_ok'], stats['write_err']
                    rok, rerr = stats['read_ok'], stats['read_err']
                sample = _sample(db, tbl, data_dir, bl, started,
                                 wok, werr, rok, rerr)
                report['samples'].append(sample)
                last_sample = time.perf_counter()
                if baseline_sample is None and elapsed >= args.warmup_seconds:
                    baseline_sample = sample
                print(
                    '[soak] %5.1fs rss=%.0fMB wal=%d cp=%d '
                    'binlog=%d/%dMB slow=%dKB '
                    'write_ok=%d err=%d' % (
                        elapsed, sample['rss_mb'], sample['wal_bytes'],
                        sample['checkpoints'], sample['binlog_files'],
                        round(sample['binlog_bytes'] / 1e6),
                        round(sample['slowlog_bytes'] / 1e3),
                        sample['write_ok'], sample['write_err'] + sample['read_err']),
                    flush=True)
                if sample['rss_mb'] > args.rss_limit_mb:
                    stop_reason = 'rss_limit'
                elif sample['free_disk_gb'] < args.min_free_disk_gb:
                    stop_reason = 'disk_limit'
                elif (sample['write_err'] + sample['read_err']) > args.max_errors:
                    stop_reason = 'error_limit'
                if stop_reason != 'duration':
                    break
            time.sleep(min(0.5, max(0.05, args.duration_seconds - elapsed)))

        stop_event.set()
        for t in threads:
            t.join(timeout=60)
        threads = []
        elapsed = time.perf_counter() - started
        with stats_lock:
            wok, werr = stats['write_ok'], stats['write_err']
            rok, rerr = stats['read_ok'], stats['read_err']
        final = _sample(db, tbl, data_dir, bl, started,
                        wok, werr, rok, rerr)
        report['samples'].append(final)
        base = baseline_sample or first

        # clean shutdown + reopen：验证 btstats/binlog state 与行数。
        try:
            db.shutdown()
            db = None
        except Exception as exc:
            report['errors'].append(f'shutdown: {exc}')
        restart = {'kind': 'clean_shutdown_reopen', 'ok': False}
        db2 = None
        try:
            t0 = time.perf_counter()
            db2 = Database(str(data_dir))
            restart['open_seconds'] = round(time.perf_counter() - t0, 3)
            tbl2 = db2.get_table(args.table)
            rows_after = int(tbl2.bt.count())
            expected = base_rows + wok
            restart.update({
                'rows_before': base_rows,
                'rows_after': rows_after,
                'expected_rows': expected,
                'rows_match': rows_after == expected,
                'next_pk': int(tbl2._next_pk),
                'btstats_exists': (data_dir / f'{args.table}.btstats').is_file(),
                'binlog_state_exists': _state_path(data_dir).is_file(),
            })
            last_id = max((x[0] for x in last_ok.values()), default=None)
            if last_id is not None:
                rr = Executor(db2).execute_sql(
                    f'SELECT v FROM {args.table} WHERE id = {last_id}', {})
                restart['last_id'] = last_id
                restart['last_point_ok'] = _ok(rr) and bool(rr.get('rows'))
                restart['last_point'] = rr.get('rows')
            else:
                restart['last_point_ok'] = True
            restart['ok'] = bool(
                restart.get('rows_match')
                and restart.get('last_point_ok')
                and restart.get('btstats_exists')
                and restart.get('binlog_state_exists'))
            db2.shutdown()
        except Exception as exc:
            restart['error'] = str(exc)
            report['errors'].append(f'restart: {exc}')
            if db2 is not None:
                try:
                    db2.shutdown()
                except Exception:
                    pass
        report['restart'] = restart

        latency = stats.get('latencies', [])
        total_err = werr + rerr
        cp_start = int(report['baseline']['checkpoints'])
        cp_end = int(final['checkpoints'])
        wal_limit = int(final.get('wal_limit_bytes', 0))
        wal_bound = max(2 * wal_limit, 64 * 1024 * 1024)
        rss_base = float(base.get('rss_mb', 0))
        rss_end = float(final['rss_mb'])
        slow_limit = int(args.slowlog_limit_mb) * 1024 * 1024
        checks = []

        def check(name, ok, detail):
            checks.append({'name': name, 'ok': bool(ok), 'detail': detail})

        check('errors_zero', total_err == 0,
              f'write_err={werr} read_err={rerr}')
        check('open_bounded',
              float(report.get('open_seconds', 0)) <= args.max_open_seconds,
              f'open={report.get("open_seconds")}s '
              f'limit={args.max_open_seconds}s')
        check('duration_completed',
              stop_reason == 'duration'
              and elapsed <= args.duration_seconds + 60,
              f'stop_reason={stop_reason} elapsed={elapsed:.1f}s')
        check('checkpoint_ran', cp_end > cp_start,
              f'{cp_start}->{cp_end}')
        wal_peak = max(int(s.get('wal_bytes', 0)) for s in report['samples'])
        check('wal_bounded', wal_peak <= wal_bound,
              f'peak={wal_peak} bound={wal_bound}')
        check('rss_bounded',
              rss_base > 0 and rss_end <= rss_base * 1.2,
              f'baseline={rss_base:.1f}MB end={rss_end:.1f}MB limit={rss_base * 1.2:.1f}MB')
        check('disk_guard',
              float(final['free_disk_gb']) >= args.min_free_disk_gb,
              f'free={final["free_disk_gb"]}GB min={args.min_free_disk_gb}GB')
        check('binlog_state', bool(final.get('binlog_state_exists')),
              f'files={final["binlog_files"]} bytes={final["binlog_bytes"]}')
        check('slowlog_bounded', final['slowlog_bytes'] <= slow_limit,
              f'slowlog={final["slowlog_bytes"]} limit={slow_limit}')
        check('restart_rows', bool(restart.get('rows_match')),
              f'{restart.get("rows_before")}+{wok} -> '
              f'{restart.get("rows_after")}')
        check('restart_point', bool(restart.get('last_point_ok')),
              f'last_id={restart.get("last_id")} point={restart.get("last_point")}')
        check('restart_resources',
              bool(restart.get('btstats_exists')
                   and restart.get('binlog_state_exists')),
              f'btstats={restart.get("btstats_exists")} '
              f'binlog_state={restart.get("binlog_state_exists")}')
        gate_ok = all(c['ok'] for c in checks)

        report['summary'] = {
            'open_seconds': report.get('open_seconds'),
            'elapsed_s': round(elapsed, 2),
            'stop_reason': stop_reason,
            'write_ok': wok, 'write_err': werr,
            'read_ok': rok, 'read_err': rerr,
            'errors': total_err,
            'rss_peak_mb': max(float(s['rss_mb']) for s in report['samples']),
            'rss_baseline_mb': rss_base, 'rss_end_mb': rss_end,
            'private_baseline_mb': float(base.get('private_mb', 0)),
            'private_peak_mb': max(float(s.get('private_mb', 0))
                                   for s in report['samples']),
            'private_end_mb': float(final.get('private_mb', 0)),
            'wal_peak_bytes': wal_peak,
            'wal_end_bytes': int(final['wal_bytes']),
            'checkpoint_start': cp_start, 'checkpoint_end': cp_end,
            'binlog_start_files': report['baseline']['binlog_files'],
            'binlog_end_files': int(final['binlog_files']),
            'binlog_start_bytes': report['baseline']['binlog_bytes'],
            'binlog_end_bytes': int(final['binlog_bytes']),
            'binlog_end_events': final.get('binlog_events'),
            'slowlog_start_bytes': report['baseline']['slowlog_bytes'],
            'slowlog_end_bytes': int(final['slowlog_bytes']),
            'slowlog_end_total': final.get('slowlog_total'),
            'point_latency_n': len(latency),
            'point_p50_ms': round(_percentile(latency, 0.50), 3),
            'point_p99_ms': round(_percentile(latency, 0.99), 3),
            'point_max_ms': round(max(latency), 3) if latency else 0.0,
            'free_disk_min_gb': round(min(float(s['free_disk_gb'])
                                          for s in report['samples']), 3),
            'bp_pages_peak': max(int(s.get('bp_pages', 0))
                                 for s in report['samples']),
            'bp_pages_end': int(final.get('bp_pages', 0)),
            'bp_evictions_end': int(final.get('bp_evictions', 0)),
            'bp_hits_end': int(final.get('bp_hits', 0)),
            'bp_misses_end': int(final.get('bp_misses', 0)),
            'bp_reused_end': int(final.get('bp_reused', 0)),
            'lock_key_conds_end': int(final.get('lock_key_conds', 0)),
        }
        def gate(checks):
            return {'ok': gate_ok, 'checks': checks}
        report['gate'] = gate(checks)
        report['errors'].extend(stats['errors'])
    except Exception:
        report['errors'].append(traceback.format_exc())
        report['gate'] = {'ok': False, 'checks': []}
    finally:
        stop_event.set()
        for t in threads:
            try:
                t.join(timeout=10)
            except Exception:
                pass
        if db is not None:
            try:
                db.shutdown()
            except Exception:
                pass
    report['ended_at'] = _utc_now()
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='LightDB 持续 soak 测试')
    ap.add_argument('--data-dir', required=True,
                    help='含 cap(id,payload,v) 表的已有数据目录')
    ap.add_argument('--report', default=str(
        ROOT / '_analysis_tmp' / 'soak_report.json'))
    ap.add_argument('--table', default='cap')
    ap.add_argument('--duration-seconds', type=int, default=1200,
                    help='总时长（含 warmup），默认 1200=20 分钟')
    ap.add_argument('--warmup-seconds', type=int, default=30)
    ap.add_argument('--sample-seconds', type=int, default=15)
    ap.add_argument('--writers', type=int, default=10)
    ap.add_argument('--readers', type=int, default=2)
    ap.add_argument('--writer-sleep-ms', type=float, default=0,
                    help='每次写入后短暂让出表锁，便于读者推进')
    ap.add_argument('--payload-bytes', type=int, default=2048)
    ap.add_argument('--rss-limit-mb', type=float, default=6144)
    ap.add_argument('--min-free-disk-gb', type=float, default=10)
    ap.add_argument('--max-errors', type=int, default=10)
    ap.add_argument('--slowlog-limit-mb', type=float, default=256)
    ap.add_argument('--max-open-seconds', type=float, default=120,
                    help='打开数据库阶段上限；超过则 soak gate 失败')
    args = ap.parse_args(argv)
    if args.duration_seconds < 1:
        ap.error('--duration-seconds must be >= 1')
    report = run_soak(args)
    _write_json(Path(args.report), report)
    gate = report.get('gate', {})
    print('[soak] gate: %s' % ('PASS' if gate.get('ok') else 'FAIL'),
          flush=True)
    for c in gate.get('checks', []):
        print('[soak] %-20s %-4s %s' % (
            c['name'], 'PASS' if c['ok'] else 'FAIL', c.get('detail', '')),
            flush=True)
    print('[soak] report: %s' % args.report, flush=True)
    return 0 if gate.get('ok') else 1


if __name__ == '__main__':
    sys.exit(main())
