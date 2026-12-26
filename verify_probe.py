"""Audit returned words. Only named live modes connect to a database."""
import argparse
import csv
from fractions import Fraction as Q
from io import StringIO
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter_ns

from flint import arb, ctx
from accuracy import function, nearest, ratio, reference_constant
from fpa_probe import jobs, TYPES

ROOT = Path(__file__).resolve().parent
COLUMNS = "FMT JOB_ID VALUE_TEXT WORD_HEX BATCH_NS RSS_BEFORE RSS_AFTER PEAK_B WORKER_PID".split()


def bounds(T, op, x, y):
    """Independent grid conversion and rational or Arb function enclosure."""
    if op == "const":
        target = reference_constant(x)
    else:
        q = nearest(Q(x), T)[0]
        if op in ("add", "sub", "mul", "div"):
            b = Q(y)
            value = {"add":q+b, "sub":q-b, "mul":q*b, "div":q/b}[op]
            return value, value
        arg = arb(q.numerator)/q.denominator
        target = arg.cot() if op == "cot" else function(op, arg)
    return ratio(target.lower()), ratio(target.upper())


def audit(rows):
    """Reject missing jobs, duplicate keys, damaged words or ambiguous references."""
    expected = {(fmt, job):(op,x,y) for fmt in TYPES for job,_,op,x,y in jobs(fmt)}
    worst = dict.fromkeys(TYPES, Q(0))
    metrics = {}
    with ctx.workprec(640):
        for row in rows:
            fmt, job, value, word, *fields = row
            op, x, y = expected.pop((fmt,job))
            T = TYPES[fmt]
            lo, hi = bounds(T,op,x,y)
            target, step = nearest(lo,T)
            if target != nearest(hi,T)[0]:
                raise ArithmeticError(("ambiguous reference",fmt,job))
            if not word.startswith("0x") or T.from_hex(word[2:]).fraction() != target or T(value).fraction() != target:
                raise ArithmeticError(("wrong value",fmt,job,word))
            worst[fmt] = max(worst[fmt], max(abs(target-lo),abs(target-hi))/step)
            sample = tuple(map(int, fields))
            if len(sample)!=5 or min(sample)<=0 or metrics.setdefault(fmt,sample)!=sample:
                raise ValueError(("invalid worker measurements",fmt,job))
    if expected:
        raise ValueError(("missing jobs",len(expected)))
    return worst, metrics


def offline():
    """Use a new child per format. No connection and no simulated server results."""
    for fmt in TYPES:
        text = subprocess.check_output([sys.executable, str(ROOT/"fpa_probe.py"),fmt], text=True)
        records = csv.reader(StringIO(text))
        if next(records) != COLUMNS:
            raise ValueError("unexpected local columns")
        yield from records


def connect(mode):
    if mode == "sqlserver":
        import pyodbc
        return pyodbc.connect(os.environ["FPA_ODBC"], timeout=15, autocommit=True)
    if mode == "oracle":
        import oracledb
        return oracledb.connect(dsn=os.environ["FPA_ORACLE_DSN"],
                                user=os.environ["FPA_ORACLE_USER"],
                                password=os.environ["FPA_ORACLE_PASSWORD"])
    raise ValueError("unknown database")


def session_bytes(cursor, mode):
    """Read only the current connection. Missing privileges leave a blank."""
    query = {
        "sqlserver": "SELECT CAST(memory_usage AS bigint)*8192 FROM sys.dm_exec_sessions WHERE session_id=@@SPID",
        "oracle": ("SELECT m.value FROM v$mystat m JOIN v$statname n "
                   "ON m.statistic#=n.statistic# WHERE n.name='session pga memory'"),
    }[mode]
    try:
        cursor.execute(query)
        row = cursor.fetchone()
        return int(row[0]) if row else None
    except Exception as exc:
        print("Session counter unavailable:", type(exc).__name__, file=sys.stderr)
        return None


def live(mode):
    """Verify every returned batch. Query time includes fetching all rows."""
    query = (ROOT/("probe_"+mode+".sql")).read_text(encoding="utf8")
    connection = connect(mode)
    timings = []
    snapshots = []
    try:
        cursor = connection.cursor()
        initial = session_bytes(cursor,mode)
        for trial in range(8):
            start = perf_counter_ns()
            cursor.execute(query)
            rows = cursor.fetchall()
            elapsed = perf_counter_ns()-start
            if [col[0].upper() for col in cursor.description] != COLUMNS:
                raise ValueError("unexpected database columns")
            worst, metrics = audit(rows)
            if trial:
                timings.append(elapsed)
                snapshots.append(metrics)
        final = session_bytes(cursor,mode)
    finally:
        connection.close()
    summary = {}
    for fmt in TYPES:
        samples = [run[fmt] for run in snapshots]
        summary[fmt] = (median(v[0] for v in samples),median(v[1] for v in samples),
                        median(v[2] for v in samples),max(v[3] for v in samples),
                        len({v[4] for v in samples}))
    return worst, summary, median(timings), initial, final


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["offline","sqlserver","oracle"])
    mode = parser.parse_args().mode
    if mode == "offline":
        worst, measurements = audit(offline())
        metrics = {fmt:(*row[:4],1) for fmt,row in measurements.items()}
        query_ns = initial = final = None
    else:
        worst, metrics, query_ns, initial, final = live(mode)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow("mode format matches max_ulp_bound batch_ns rss_before_B rss_after_B peak_B worker_count all_formats_query_ns session_start_B session_end_B".split())
    for fmt in TYPES:
        writer.writerow([mode, fmt, len(list(jobs(fmt))), float(worst[fmt]), *metrics[fmt], query_ns, initial, final])


if __name__ == "__main__":
    main()
