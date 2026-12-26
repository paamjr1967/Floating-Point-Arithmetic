"""Shared, closed list of calculations for database adapters.

Only fixed operation names are dispatched. Text is always parsed as numeric
data or as a hexadecimal IEEE word, never as source code or a SQL expression.
"""
from collections import defaultdict
from fpa_sql import register, TYPES, pack, unpack


class Operations:
    def __init__(self):
        self.scalar = {}
        self.aggregate = {}

    def create_function(self, name, n, fn, **options):
        self.scalar[name,n] = fn

    def create_aggregate(self, name, n, cls):
        self.aggregate[name] = cls

    def call(self, name, *args):
        return self.scalar[name,len(args)](*args)

    def reduce(self, name, values):
        state = self.aggregate[name]()
        for v in values:
            state.step(v)
        return state.finalize()


ops = register(Operations())
AGG = {s[3:] for s in ops.aggregate} | {"count", "count_all"}
BINARY = set("add sub mul div mod pow power atan2 atn2 and or xor".split())
SCALED = set("round trunc truncate shl shr rotl rotr".split())


def literal(T, text):
    if text is None: return None
    if text.lower().startswith("0x"): return pack(T.from_hex(text[2:]))
    return pack(T(text))


def batch(records):
    """Receive columns job, format, operation, x, y. Yield job, value, word.

    Repeat a job only for one aggregate over the same format and operation.
    The second argument is a text scale for rounding or shifts and a seed
    for random. A NULL second argument selects unseeded random generation.
    """
    groups = defaultdict(list)
    for job, fmt, op, x, y in records:
        groups[str(job)].append((fmt.lower(),op.lower(),x,y))
    for job, rows in groups.items():
        fmt, name, x, y = rows[0]
        if any(row[:2] != (fmt,name) for row in rows):
            raise ValueError("each job needs one format and operation")
        T = TYPES[fmt]
        if name in AGG:
            values = [literal(T, row[2]) for row in rows]
            if name in ("count", "count_all"):
                yield job,str(len(rows) if name=="count_all" else sum(v is not None for v in values)),None
                continue
            result = ops.reduce("fp_"+name, values)
        elif len(rows)!=1:
            raise ValueError("duplicate scalar job")
        elif name == "cast":
            result = literal(T,x)
        elif name == "pi":
            result = ops.call("fp_pi",fmt)
        elif name == "const":
            result = ops.call("fp_const",fmt,x)
        elif name in ("rand","random"):
            result = ops.call("fp_rand",fmt) if y is None else ops.call("fp_rand",fmt,int(y))
        elif name in BINARY:
            result = ops.call("fp_"+name,literal(T,x),literal(T,y))
        elif name in SCALED:
            result = ops.call("fp_"+name,literal(T,x),None if y is None else int(y))
        elif name in {"abs","neg","sign","square","sqrt","exp","log","ln","log10","sin","cos",
                      "tan","cot","asin","acos","atan","degrees","radians","floor","ceil",
                      "ceiling","not","byteswap","popcount"}:
            result = ops.call("fp_"+name,literal(T,x))
        else:
            raise ValueError("unsupported operation")
        if result is None:
            yield job,None,None
        elif isinstance(result,bytes):
            v = unpack(result)
            yield job,str(v),"0x"+v.hex()
        else:
            yield job,str(result),None


def frame(data):
    """Table interface for SQL Server Machine Learning Services and Oracle OML4Py."""
    import pandas as pd
    rows = ([None if pd.isna(x) else str(x) for x in row]
            for row in data.itertuples(index=False,name=None))
    return pd.DataFrame(list(batch(rows)), columns=["JOB_ID","VALUE_TEXT","WORD_HEX"])

