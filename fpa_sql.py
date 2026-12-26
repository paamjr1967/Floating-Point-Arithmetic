"""SQLite functions for the eight IEEE formats. Register once per connection.

The wire value is a BLOB containing a three-byte version marker, one format
identifier and the big-endian IEEE word. Keep numeric literals in SQL text
until the constructor runs. No ordinary REAL conversion is used internally.
"""
from fractions import Fraction
from functools import wraps
import operator
import random
import sqlite3
import sys
from pathlib import Path
import gmpy2 as g
import fpa as f

TYPES = {t.__name__: t for t in f.formats}
# Stable storage IDs. Never derive the ID from an object's size or byte order.
CODES = {f.binary16: 1, f.binary32: 2, f.binary64: 3, f.binary128: 4,
         f.binary256: 5, f.decimal32: 6, f.decimal64: 7, f.decimal128: 8}
DECODE = {v: k for k, v in CODES.items()}
MARK = b"FP\x01"


def pack(value):
    """Serialize one typed value. The same bytes survive database reopening."""
    if value is None:
        return None
    return MARK + bytes([CODES[type(value)]]) + value.to_bytes()


def unpack(blob):
    if blob is None:
        return None
    if not isinstance(blob, bytes) or len(blob) < 4 or blob[:3] != MARK or blob[3] not in DECODE:
        raise ValueError("expected a tagged floating-point BLOB")
    return DECODE[blob[3]].from_bytes(blob[4:])


def _convert(T, x):
    if isinstance(x, bytes):
        x = unpack(x)
    return pack(T(x))


def _same(*args):
    xs = tuple(map(unpack, args))
    if len({type(x) for x in xs}) != 1:
        raise TypeError("convert to one format before the operation")
    return xs


def _places(x, n, truncate):
    """ROUND uses halfway away from zero. TRUNC removes digits toward zero."""
    if not isinstance(n, int) or abs(n) > 300000:
        raise ValueError("integer scale from -300000 through 300000 required")
    if not x or not x.isfinite():
        return x
    scale = Fraction(10)**n
    q = abs(x.fraction())*scale
    c = int(q if truncate else q+Fraction(1, 2))
    return f.copysign(type(x)(c/scale), x)


def _sign(x):
    if x.isnan(): return x
    return type(x)((x > 0)-(x < 0))


def _cot(x):
    if x.radix == 2:
        with x.context():
            return type(x)(g.cot(x._v))
    with g.context(precision=f._bits(x)):
        return f._rounded(type(x), g.cot(f._wide(x)))


def _aggregate(action):
    class Reduction:
        """One accumulator per group. Fractions track exact finite moments."""
        def __init__(self):
            self.T = None
            self.n = 0
            self.total = self.squares = Fraction()
            self.extreme = None
            self.special = None

        def step(self, blob):
            if blob is None: return
            v = unpack(blob)
            if self.T is None: self.T = type(v)
            if type(v) != self.T:
                raise TypeError("mixed formats in aggregate")
            self.n += 1
            if action in ("min", "max"):
                if self.extreme is None or v.isnan():
                    self.extreme = v
                elif not self.extreme.isnan():
                    self.extreme = (min if action == "min" else max)(self.extreme, v)
            elif not v.isfinite():
                self.special = v if self.special is None else self.special + v
            else:
                q = v.fraction()
                self.total += q
                if action.startswith(("var", "std")):
                    self.squares += q*q

        def finalize(self):
            n, T = self.n, self.T
            if not n: return None
            if action in ("min", "max"): return pack(self.extreme)
            if action in ("sum", "avg"):
                if self.special is not None: return pack(self.special)
                return pack(T(self.total if action == "sum" else self.total/n))
            divisor = n-int(action.endswith("_samp"))
            if not divisor: return None
            if self.special is not None: return pack(T("nan"))
            q = (self.squares-self.total*self.total/n)/divisor
            if action.startswith("std"):
                with g.context(precision=640):
                    return pack(f._rounded(T, g.sqrt(g.mpfr(g.mpq(q.numerator, q.denominator)))))
            return pack(T(q))
    return Reduction


def register(db):
    """Install constructors, scalar functions and aggregates on sqlite3.Connection."""
    def scalar(name, arity, fn, deterministic=True):
        @wraps(fn)
        def nullable(*args):
            if any(x is None for x in args): return None
            return fn(*args)
        db.create_function(name, arity, nullable, deterministic=deterministic)

    for name, T in TYPES.items():
        scalar(name, 1, lambda x, T=T: _convert(T, x))
    scalar("fp_type", 1, lambda b: type(unpack(b)).__name__)
    scalar("fp_text", 1, lambda b: str(unpack(b)))
    scalar("fp_hex", 1, lambda b: unpack(b).hex())
    scalar("fp_from_hex", 2, lambda t, s: pack(TYPES[t].from_hex(s)))
    scalar("fp_fixed", 2, lambda b, n: format(unpack(b), f".{n}f")
           if isinstance(n, int) and 0 <= n <= 100000 else _bad_scale())
    scalar("fp_const", 2, lambda t, name: pack(f.constant(TYPES[t], name)))
    scalar("fp_pi", 1, lambda t: pack(f.constant(TYPES[t], "pi")))
    for name in ("fp_rand", "fp_random"):
        scalar(name, 1, lambda t: pack(f.sample(TYPES[t], 1, random.getrandbits(256))[0]), False)
        scalar(name, 2, lambda t, seed: pack(f.sample(TYPES[t], 1, seed)[0]))

    unary = {"abs": abs, "neg": operator.neg, "sign": _sign, "square": lambda x: x*x,
             "cot": _cot, "ln": f.log, "not": operator.invert, "byteswap": lambda x:x.byteswap()}
    for name in "sqrt exp log log10 sin cos tan asin acos atan radians degrees".split():
        unary[name] = getattr(f, name)
    for name in ("floor", "ceil", "ceiling"):
        op = f.floor if name == "floor" else f.ceil
        unary[name] = lambda x, op=op: type(x)(op(x)) if x.isfinite() and x else x
    for name, op in unary.items():
        scalar("fp_"+name, 1, lambda b, fn=op: pack(fn(unpack(b))))

    binary = {"add":operator.add, "sub":operator.sub, "mul":operator.mul, "div":operator.truediv,
              "mod":f.fmod, "power":operator.pow, "pow":operator.pow, "atan2":f.atan2,
              "atn2":f.atan2, "and":operator.and_, "or":operator.or_, "xor":operator.xor}
    for name, op in binary.items():
        scalar("fp_"+name, 2, lambda a,b,fn=op: pack(fn(*_same(a,b))))
    for name, op in {"shl":operator.lshift,"shr":operator.rshift,
                     "rotl":f.Number.rotl,"rotr":f.Number.rotr}.items():
        scalar("fp_"+name, 2, lambda a,n,fn=op:pack(fn(unpack(a), n)))
    scalar("fp_popcount", 1, lambda b: unpack(b).popcount())
    for name in ("round", "trunc", "truncate"):
        trunc = name != "round"
        scalar("fp_"+name, 1, lambda b,t=trunc:pack(_places(unpack(b), 0, t)))
        scalar("fp_"+name, 2, lambda b,n,t=trunc:pack(_places(unpack(b), n, t)))
    for name in ("sum","avg","min","max","var_pop","var_samp","stddev_pop","stddev_samp",
                 "var","variance","stddev"):
        action = {"var":"var_samp","variance":"var_samp","stddev":"stddev_samp"}.get(name,name)
        db.create_aggregate("fp_"+name, 1, _aggregate(action))
    return db


def _bad_scale():
    raise ValueError("fixed precision requires 0 through 100000 places")


if __name__ == "__main__":
    # The example script is read from the same project directory.
    root = Path(__file__).resolve().parent
    with register(sqlite3.connect(":memory:")) as db:
        db.executescript((root/"formats.sql").read_text(encoding="utf8"))
        for row in db.execute("SELECT * FROM fp_results ORDER BY format"):
            print(*row)

