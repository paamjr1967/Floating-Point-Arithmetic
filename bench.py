"""Windows-only benchmark driver. Usage: python bench.py ./bench.exe > measurements.csv"""
import ctypes as ct
import sys
import subprocess
from pathlib import Path
from time import perf_counter_ns
from statistics import median
import fpa


class Counters(ct.Structure):
    _fields_ = [("size", ct.c_uint32), ("faults", ct.c_uint32),
                ("peak", ct.c_size_t), ("rss", ct.c_size_t),
                ("rest", ct.c_size_t*6)]


def memory():
    """Return current and peak process working set sizes in bytes."""
    info = Counters()
    if not ct.windll.psapi.GetProcessMemoryInfo(ct.c_void_p(-1), ct.byref(info), ct.sizeof(info)):
        raise ct.WinError()
    return info


def worker(T):
    n = 2000
    a, b = T("0.75"), T("1.25")
    base = memory().rss
    # Construct distinct objects, including separate numeric payloads.
    values = [T("0.75" if i % 2 else "1.25") for i in range(100000)]
    loaded = memory().rss
    results = []
    for fn in (lambda v: v+a, lambda v: v*b, fpa.sqrt, fpa.sin):
        times = []
        for _ in range(8):
            start = perf_counter_ns()
            for i in range(n):
                last = fn(values[i])
            times.append((perf_counter_ns()-start)/n)
            if not last.isfinite():
                raise ArithmeticError("nonfinite")
        results.append(round(median(times[1:]), 2))
    print(T.__name__, "Python", base, loaded, *results, memory().peak)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        worker(getattr(fpa, sys.argv[2]))
    else:
        exe = str(Path(sys.argv[1]).resolve())
        print("format,language,base_B,loaded_B,add_ns,mul_ns,sqrt_ns,sin_ns,peak_B")
        for T in fpa.formats:
            for command in ([sys.executable, __file__, "--worker"], [exe]):
                row = subprocess.check_output([*command, T.__name__], text=True)
                print(",".join(row.split()), flush=True)
