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


def interface(T):
    """Exercise operators and routines with target-format operands."""
    x, y = T(7), T(2)
    assert (x+y, x-y, x*y, x/y, x//y, x%y, x**y) == (9, 5, 14, T("3.5"), 3, 1, 49)
    assert (7+x, 9-x, 3*y, 7/y, 7//y, 7%y, 2**y) == (14, 2, 6, T("3.5"), 3, 1, 4)
    assert x > y and x >= y and y < x and y <= x and x != y
    z = x
    z += y
    z -= y
    z *= y
    z /= y
    z //= y
    z %= y
    z **= y
    assert type(z) is T and z == 1
    assert [(x&y).bits(), (x|y).bits(), (x^y).bits()] == [x.bits()&y.bits(), x.bits()|y.bits(), x.bits()^y.bits()]
    assert (~~x).bits() == x.bits() and (x>>1).bits() == x.bits()>>1
    assert abs(-x) == f.fabs(-x) == x and min(x, y) == y and max(x, y) == x
    assert f.pow(y, x) == 128 and f.pow(y, x, T(5)) == 3
    assert round(T("1.25"), 1) == T("1.2") and f.copysign(y, -x) == -2
    assert f.floor(-x/y) == -4 and f.trunc(-x/y) == -3 and f.ceil(x/y) == 4
    assert f.factorial(T(5)) == 120 and f.comb(x, y) == 21 and f.perm(x, y) == 42
    assert f.gcd(x, y) == 1 and f.lcm(x, y) == 14 and f.prod([x,y]) == 14
    assert f.isinf(f.constant(T,"inf")) and f.isnan(f.constant(T,"nan"))
    assert f.log(T(8), y) == 3 and f.log1p(T(0)) == 0 and f.expm1(T(0)) == 0
    assert f.isclose(T("0.25"), T("0.26"), abs_tol=T("0.02"))
    assert not f.isclose(x, y)
    assert T(x.to_decimal()) == x and T(Q(1, 4)).fraction() == Q(1,4)
    assert format(T("1.25"), ".4f") == "1.2500"
    if T.radix == 10:
        assert f.fmod(T("0.3"), T("0.1")) == f.remainder(T("0.3"), T("0.1")) == 0
        assert f.fmod(T("1e80"), T(3)) == 1
    v = [T(1), T(2), T(3)]
    assert f.mean(v) == f.median(v) == 2 and f.mode(v+[y]) == 2
    assert f.variance(v) == f.stdev(v) == 1
    assert f.stdev([T(-1000), T(1000)]).isfinite()
    for name, args in (("random", ()), ("uniform", (0, 1)), ("gauss", (0, 1)),
                       ("normalvariate", (0, 1)), ("expovariate", (2,)),
                       ("betavariate", (2, 3)), ("triangular", (0, 1, "0.3"))):
        xs = f.sample(T, 16, 42, name, *args)
        assert xs == f.sample(T, 16, 42, name, *args)
        assert all(type(i) is T and i.isfinite() for i in xs)
        if name in ("random","uniform","betavariate","triangular"):
            assert all(0 <= i <= 1 for i in xs)
    w = f.Complex(T, 3, 4)
    assert abs(w) == 5 and w/w == 1 and w*w.conjugate() == 25
    assert y+w == w+y and y*w == w*y and y-w == -(w-y)
    assert w+w-w == w and w**2 == f.Complex(T, -7, 24)
    assert f.cmath.polar(w)[0] == 5 and f.cmath.rect(T(1), T(0)) == 1
    assert f.cmath.phase(f.Complex(T, 1)) == 0 and f.cmath.isfinite(w)
    assert f.cmath.isinf(f.Complex(T, "inf")) and f.cmath.isnan(f.Complex(T, "nan"))
    assert f.cmath.isclose(w, w) and not f.cmath.isclose(w, -w)
    assert f.cmath.sqrt(T(-1)) == f.Complex(T, 0, 1)
    assert f.cmath.log(f.Complex(T, 8), T(2)) == 3
    A = T(T.radix)**T.p
    assert sum([A,T(1),-A]) == 0 and sum([A,-A,T(1)]) == f.fsum([A,T(1),-A]) == 1
    assert (f.Matrix(T, [[A,1,-A]]) @ f.Matrix(T, [[1],[1],[1]])).rows[0][0] == 0



def check(T):
    interface(T)
    b = T(T.radix)
    half = b**(1-T.p)/2
    assert 1+half == 1 and 1+3*half == 1+4*half
    tiny = b**(T.emin-T.p+1)
    assert tiny > 0 and tiny/2 == 0
    assert (b**T.emax*b).isinf()
    assert (T(0)/0).isnan() and (T(1)/0).isinf()
    assert f.sqrt(T(4)) == 2 and T(4)**0.5 == 2
    assert divmod(T(-7), 2) == (-4, 1)
    assert operator.index(T(7))&3 == 3 and operator.index(T(3))<<2 == 12 and pow(T(2), 5, 7) == 4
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

