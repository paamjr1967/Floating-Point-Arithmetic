"""Run without -O. Optionally pass the path of the compiled check executable."""
import math
import operator
import random
import struct
import subprocess
import sys
from fractions import Fraction as Q
import fpa as f


def nearest(x, base, p):
    """Independent integer oracle for the normal, bounded test interval."""
    if not x:
        return Q(0)
    step = Q(1)
    while abs(x) >= step*base:
        step *= base
    while abs(x) < step:
        step /= base
    step /= base**(p-1)
    return round(x/step)*step


def check(T):
    b = T(T.radix)
    half = b**(1-T.p)/2
    assert 1+half == 1 and 1+3*half == 1+4*half
    tiny = b**(T.emin-T.p+1)
    assert tiny > 0 and tiny/2 == 0
    assert (b**T.emax*b).isinf()
    assert (T(0)/0).isnan() and (T(1)/0).isinf()
    assert f.sqrt(T(4)) == 2 and T(4)**0.5 == 2
    assert divmod(T(-7), 2) == (-4, 1)
    assert T(7)&3 == 3 and T(3)<<2 == 12 and pow(T(2), 5, 7) == 4
    assert round(T("2.5")) == 2 and math.ceil(T("2.5")) == 3
    v = [T(k) for k in range(4)]
    assert f.regression(v, v) == (1, 0) and f.describe(v)["mean"] == T("1.5")
    assert f.sample(T, 4) == f.sample(T, 4)
    assert f.dist([T(3), T(4)], [0, 0]) == 5
    assert f.ldexp(*f.frexp(T(5))) == 5
    assert f.isclose(T(1), T(1)) and f.isfinite(f.constant(T, "pi"))
    assert f.fmod(T(-7), 2) == -1 and f.remainder(T(7), 2) == -1
    assert f.modf(T("-1.5")) == (T("-0.5"), T(-1))
    assert f.atan2(T(0), T(2)) == 0
    for name in ("sqrt cbrt exp expm1 log log1p log2 log10 sin cos tan asin acos atan sinh "
                 "cosh tanh asinh acosh atanh degrees radians erf erfc gamma lgamma").split():
        x = 1.5 if name == "acosh" else 0.5
        assert math.isclose(float(getattr(f, name)(T(x))), getattr(math, name)(x),
                            rel_tol=0.003, abs_tol=1e-10), name
    m = f.Matrix(T, [[1, 2]])
    m @= f.Matrix(T, [[3], [4]])
    assert m.rows == ((11,),)
    rng = random.Random(754)
    for _ in range(250):
        a, b = (T(rng.randrange(64, 1024))/128 for _ in range(2))
        for op in (operator.add, operator.sub, operator.mul, operator.truediv):
            x = op(a.fraction(), b.fraction())
            assert op(a, b).fraction() == nearest(x, T.radix, T.p)
    a = T("0.1")
    assert f.fsum([a]*10) == 1
    return a+T("0.2")-T("0.3"), sum([a]*10)-1, tiny


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    for i in range(65536):
        raw = i.to_bytes(2, "big")
        value = struct.unpack(">e", raw)[0]
        x = f.binary16(value)
        if math.isnan(value):
            assert x.isnan()
        else:
            assert struct.pack(">e", float(x)) == raw
    print("65536 binary16 input patterns checked")
    cpp = {}
    if len(sys.argv) > 1:
        for line in subprocess.check_output([sys.argv[1]], text=True).splitlines():
            key, *fields = line.split()
            cpp[key] = fields
    for T in f.formats:
        results = check(T)
        if len(sys.argv) > 1:
            assert tuple(map(T, cpp[T.__name__])) == results
        print(T.__name__, *results)
    print("8000 rational comparisons passed")
    if cpp:
        print("24 C++ comparisons passed")
