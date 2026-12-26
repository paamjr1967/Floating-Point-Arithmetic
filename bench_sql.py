"""Windows benchmark for the SQLite extension. Run python bench_sql.py > sql.csv."""
from pathlib import Path
from statistics import median
import sqlite3
import subprocess
import sys
from time import perf_counter_ns
import fpa
from fpa_sql import register, pack
from bench import memory


def worker(T):
    db = register(sqlite3.connect(":memory:"))
    db.execute("CREATE TABLE samples(x BLOB NOT NULL) STRICT")
    a, b = pack(T("0.75")), pack(T("1.25"))
    base = memory().rss
    db.executemany("INSERT INTO samples VALUES(?)", ((a if i%2 else b,) for i in range(100000)))
    db.commit()
    loaded = memory().rss
    costs = []
    for expr, args in (("fp_add(x,?)",(a,)), ("fp_mul(x,?)",(b,)),
                       ("fp_sqrt(x)",()), ("fp_sin(x)",())):
        sql = "SELECT "+expr+" FROM samples LIMIT 2000"
        elapsed = []
        for _ in range(8):
            start = perf_counter_ns()
            rows = db.execute(sql,args).fetchall()
            elapsed.append((perf_counter_ns()-start)/len(rows))
            assert len(rows)==2000 and len(rows[0][0])==T.width//8+4
            del rows
        costs.append(round(median(elapsed[1:]),2))
    print(T.__name__, "SQLite", base, loaded, *costs, memory().peak)
    db.close()


if __name__ == "__main__":
    if len(sys.argv)==2:
        worker(getattr(fpa,sys.argv[1]))
    else:
        print("format,language,base_B,loaded_B,add_ns,mul_ns,sqrt_ns,sin_ns,peak_B")
        for T in fpa.formats:
            line = subprocess.check_output([sys.executable,str(Path(__file__).resolve()),T.__name__],text=True)
            print(",".join(line.split()),flush=True)
