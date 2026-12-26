"""Measure the shared adapter in the Python worker that actually executes it."""
from statistics import median
import os
import sys
from time import perf_counter_ns
import pandas as pd
from fpa_db import frame, TYPES

TOKENS = ("0.01","0.1","0.3","0.5","0.9","1.25","2.5","3.75","5.125")
CONSTANTS = "pi e tau ln2 ln10 sqrt2 sqrt3 phi egamma".split()
MATH = "sqrt exp log log10 sin cos tan cot asin acos atan atan2 radians degrees pow".split()


def jobs(fmt):
    """Return deterministic text inputs, one row for each distinct output."""
    for n, token in enumerate(TOKENS):
        for op in MATH:
            if op in ("asin", "acos") and n >= 5:
                continue
            y = {"atan2":"0.75", "pow":"1.25"}.get(op)
            yield (str(n)+"_"+op, fmt, op, token, y)
        for op in ("add","sub","mul","div"):
            yield (str(n)+"_"+op, fmt, op, token, "0.75")
    for key in CONSTANTS:
        yield ("const_"+key, fmt, "const", key, None)


def memory():
    """Resident bytes and process lifetime high-water mark on Windows or Linux."""
    if sys.platform == "win32":
        from bench import memory as working_set
        m = working_set()
        return m.rss, m.peak
    if sys.platform.startswith("linux"):
        with open("/proc/self/status", encoding="ascii", errors="replace") as stream:
            data = {line.split(":")[0]:int(line.split()[1])*1024 for line in stream
                    if line.startswith(("VmRSS:", "VmHWM:"))}
        return data["VmRSS"], data["VmHWM"]
    raise OSError("Worker memory measurement requires Windows or Linux")


def measure(fmt):
    """Execute one warm-up and seven timed batches. Retain the last output."""
    if fmt not in TYPES:
        raise ValueError("unknown format")
    inputs = pd.DataFrame(jobs(fmt), columns=["job_id","fmt","op","x","y"])
    before, _ = memory()
    elapsed = []
    for trial in range(8):
        start = perf_counter_ns()
        out = frame(inputs)
        elapsed.append(perf_counter_ns()-start)
        if trial < 7:
            del out
    after, peak = memory()
    out.insert(0, "FMT", fmt)
    out["BATCH_NS"] = str(median(elapsed[1:]))
    out["RSS_BEFORE"] = str(before)
    out["RSS_AFTER"] = str(after)
    out["PEAK_B"] = str(peak)
    out["WORKER_PID"] = str(os.getpid())
    return out


def server(data):
    """Run all formats selected by the dedicated SQL probe, once per format."""
    names = list(data.iloc[:, 0])
    if sorted(names) != sorted(TYPES):
        raise ValueError("expected each of the eight format names once")
    return pd.concat([measure(fmt) for fmt in TYPES], ignore_index=True)


if __name__ == "__main__":
    measure(sys.argv[1]).to_csv(sys.stdout, index=False, lineterminator="\n")
