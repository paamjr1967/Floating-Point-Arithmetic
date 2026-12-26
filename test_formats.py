"""Check every binary and decimal format through 1024 bits.

Usage: python test_formats.py [./general.exe] [--accuracy]
The oracle works on a rational q and a separate exponent e, so that operands
near the limits of a wide format never expand into a huge integer. The option
--accuracy compares functions with Arb enclosures and needs python-flint.
"""
import math
import operator
import random
import subprocess
import sys
from fractions import Fraction as Q
from pathlib import Path
import fpa as f

OPS = (operator.add, operator.sub, operator.mul, operator.truediv)


def oracle(T, q, e=0):
    """Round q*radix**e to T. Return (integer, exponent) or a signed infinity."""
    b = T.radix
    if not q:
        return 0, 0
    k = round((abs(q.numerator).bit_length()-q.denominator.bit_length())/math.log2(b))
    while abs(q) < Q(b)**k:
        k -= 1
    while abs(q) >= Q(b)**(k+1):
        k += 1
    if k+e < T.emin-T.p-1:
        return 0, 0
    if k+e > T.emax:
        return math.inf if q > 0 else -math.inf
    step = max(k+e, T.emin)-T.p+1
    m = round(q/Q(b)**(step-e))
    if abs(m) >= b**T.p:
        assert abs(m) == b**T.p
        m, step = m//b, step+1
    if abs(m) >= b**(T.p-1) and step+T.p-1 > T.emax:
        return math.inf if q > 0 else -math.inf
    return reduced(m, step, b)


def reduced(m, e, b):
    if not m:
        return 0, 0
    while m % b == 0:
        m, e = m//b, e+1
    return m, e


def value(x):
    if x.isnan():
        return "nan"
    if x.isinf():
        return -math.inf if x._v.is_signed() else math.inf
    return reduced(*x._parts(), x.radix)


def parameters():
    """Published table entries and the general formulas of IEEE 754-2019."""
    table = {(2, 16): (11, 15), (2, 32): (24, 127), (2, 64): (53, 1023), (2, 128): (113, 16383),
             (2, 256): (237, 262143), (10, 32): (7, 96), (10, 64): (16, 384), (10, 128): (34, 6144)}
    assert len(f.all_formats) == 65 and set(f.formats) <= set(f.all_formats)
    for T in f.all_formats:
        k, p = T.width, T.p
        if (T.radix, k) in table:
            assert (p, T.emax) == table[T.radix, k]
        assert T.emin == 1-T.emax
        if T.radix == 2:
            assert T.emax == 2**(k-p-1)-1 and T.bias == T.emax
            if k >= 64:
                assert k-p == round(4*math.log2(k))-13
        else:
            assert p == 9*k//32-2 and T.emax == 3*2**(k//16+3) and T.bias == T.emax+p-2
        # Exact integer checks of the digit counts.
        if T.radix == 2:
            assert 10**T.digits10 <= 2**(p-1) < 10**(T.digits10+1)
            assert 10**(T.max_digits10-2) < 2**p < 10**(T.max_digits10-1)
        assert getattr(f, T.__name__) is T
        assert T.standard is (T is not f.binary96)
    for call in (f.binary_format, f.decimal_format):
        for bad in (0, 48, 100, 1056):
            try:
                call(bad)
            except ValueError:
                pass
            else:
                raise AssertionError(bad)


def operands(T, rng, n):
    """Significand and exponent pairs from the center and both ends of the range."""
    lo, hi = T.emin-T.p+1, T.emax-T.p+1
    for i in range(n):
        size = rng.choice((T.p, T.p, rng.randint(1, T.p)))
        pair = []
        base = (0, lo, hi, (lo-T.p)//2, hi//2)[i % 5]
        for _ in range(2):
            m = rng.randrange(1, T.radix**size)*rng.choice((1, -1))
            pair.append((m, min(hi, max(lo, base+rng.randint(-T.p-2, T.p+2)))))
        yield pair


def arithmetic(T, rng, n):
    count, cases = 0, []
    for (ma, ea), (mb, eb) in operands(T, rng, n):
        a, b = T._make(ma, ea), T._make(mb, eb)
        assert value(a) == reduced(ma, ea, T.radix)
        e = min(ea, eb)
        r = T.radix
        exact = [None]*4
        if abs(ea-eb) <= 4*T.p+8:
            u, v = ma*r**(ea-e), mb*r**(eb-e)
            exact[:2] = (Q(u+v), e), (Q(u-v), e)
        exact[2:] = (Q(ma*mb), ea+eb), (Q(ma, mb), ea-eb)
        for op, target in zip(OPS, exact):
            if target:
                assert value(op(a, b)) == oracle(T, *target), (T, op, a, b)
                count += 1
        if exact[0]:
            assert value(a//b) == oracle(T, Q(u//v)) and value(a % b) == oracle(T, Q(u % v), e), (T, a, b)
            near = u-round(Q(u, v))*v
            assert value(f.remainder(a, b)) == oracle(T, Q(near), e)
            assert (a > b) == (u > v) and (a == b) == (u == v)
            count += 4
        s = f.sqrt(abs(a))
        m, k = value(s)
        # Exact squares decide whether the root is the nearest value.
        step = max(k+digits(m, r)-T.p, T.emin-T.p+1)
        m *= r**(k-step)
        x, y = (2*m-1)**2, (2*m+1)**2
        t, shift = 4*abs(ma), ea-2*step
        if shift >= 0:
            t *= r**shift
        else:
            x, y = x*r**-shift, y*r**-shift
        assert x <= t <= y, (T, a, s)
        count += 1
        cases.append((a, b))
    return count, cases


def digits(m, b):
    return m.bit_length() if b == 2 else len(str(abs(m)))


def words(T, rng):
    """Encodings, boundaries, special values and text round trips."""
    w, p, b = T.width, T.p, T.radix
    big = T._make(b**p-1, T.emax-p+1)
    tiny = T._make(1, T.emin-p+1)
    assert big.isfinite() and (big*b).isinf() and (big+big).isinf() and big/big == 1
    assert tiny > 0 and tiny/2 == 0 and (tiny*3)/2 == tiny*2 and -tiny < 0
    if b == 2:
        assert big.bits() == ((1 << (w-p))-2 << (p-1)) | ((1 << (p-1))-1) and tiny.bits() == 1
        assert T(1).bits() == T.bias << (p-1)
    else:
        t = 15*w//16-10
        assert T(1).bits() == (T.bias << (t+3)) | 1 and tiny.bits() == 1
        assert 10**p-1 < 10 << t
        # A coefficient of at least 2**(t+3) uses the second BID layout.
        c, q = 10**p-1, T.emax-p+1+T.bias
        if c >> (t+3):
            assert big.bits() == (3 << (w-3)) | (q << (t+1)) | (c & ((1 << (t+1))-1))
        else:
            assert big.bits() == (q << (t+3)) | c
    for x in (big, tiny, -big, T("1.25"), T("0.1"), T("-0"), T("inf"), T("-inf")):
        z = T.from_bits(x.bits())
        assert z == x and z._v.is_signed() == x._v.is_signed() and T.from_hex(x.hex()) == x
        assert T(str(x)) == x
        assert (x ^ (1 << (w-1))).bits() == x.bits() ^ (1 << (w-1))
    assert T.from_bits(T("nan").bits()).isnan()
    for _ in range(40):
        word = rng.getrandbits(w)
        x = T.from_bits(word)
        assert x.bits() == word and (~~x).bits() == word and x.rotl(37).rotr(37).bits() == word
        if x.isfinite() and x:
            assert T(str(x)).bits() == word if b == 2 else T(str(x)) == x
    a = T("0.1")
    assert f.fsum([a]*10) == 1 and value(a) == oracle(T, Q(1, 10))
    one = T(b)**p
    assert one+1-one == 0 and one-one+1 == 1
    for bad in ("abc", "1.2.3", "", "0x10", "1_000"):
        try:
            T(bad)
        except ValueError:
            pass
        else:
            raise AssertionError((T, bad))


def accuracy(T):
    """Nearest value of 17 functions and 9 constants at moderate arguments."""
    from flint import arb, ctx
    from accuracy import function, ratio, reference_constant
    names = ("sqrt cbrt exp expm1 log log10 log2 log1p sin cos tan atan sinh cosh tanh "
             "erf erfc").split()
    count = 0
    with ctx.workprec(2*f._precision(T)):
        def check(name, got, target):
            lo, hi = oracle(T, ratio(target.lower())), oracle(T, ratio(target.upper()))
            assert lo == hi == value(got), (T, name, got)
        for token in ("0.1", "0.9", "1.25", "5.125"):
            x = T(token)
            n, d = x.as_integer_ratio()
            for name in names:
                check(name, getattr(f, name)(x), function(name, arb(n)/d))
                count += 1
        for name in "pi e tau ln2 ln10 sqrt2 sqrt3 phi egamma".split():
            reference_constant.cache_clear()
            check(name, f.constant(T, name), reference_constant(name))
            count += 1
    reference_constant.cache_clear()
    return count


def neighbor(a, b):
    """Next representable value after a in the direction of b."""
    T, r = type(a), a.radix
    if a == b:
        return value(b)
    m, e = value(a)
    step = max(e+digits(m, r)-T.p, T.emin-T.p+1)
    m *= r**(e-step)
    if abs(m) == r**(T.p-1) and step > T.emin-T.p+1 and (b > a) != (m > 0):
        m, step = m*r, step-1
    return reduced(m+(1 if b > a else -1), step, r)


def middle(a, b):
    """Exact mean rounded once, or None for a large exponent gap."""
    T, r = type(a), a.radix
    (u, x), (v, y) = a._parts(), b._parts()
    e = min(x, y)
    if max(x, y)-e > 4*T.p+8:
        return None
    return oracle(T, Q(u*r**(x-e)+v*r**(y-e), 2), e)


def compare_cpp(exe, cases):
    """Compare words from C++ with the values computed in Python."""
    text = "".join(f"{type(a).__name__} {a.hex()} {b.hex()}\n" for a, b in cases)
    lines = subprocess.check_output([exe], input=text, text=True).splitlines()
    assert len(lines) == len(cases)
    count = 0
    for (a, b), line in zip(cases, lines):
        T = type(a)
        x = f.fabs(a)
        half = T("0.5")
        expected = [a+b, a-b, a*b, a/b, a//b, a % b, f.fmod(a, b), f.remainder(a, b),
                    f.sqrt(x), T(str(a))]
        cpp_only = neighbor(a, b), middle(a, b)
        z = a if abs(a._magnitude()) < 200 else half
        expected += [f.exp(z), f.log(f.fabs(z)), f.sin(z), f.atan2(z, T("0.75")), f.erf(z),
                     f.constant(T, "pi")]
        got = [T.from_hex(h) for h in line.split()]
        found = value(got.pop(11)), value(got.pop(10))
        assert found[0] == cpp_only[0], (T, "nextafter", a, b)
        assert cpp_only[1] is None or found[1] == cpp_only[1], (T, "midpoint", a, b)
        assert len(got) == len(expected)
        for i, (u, v) in enumerate(zip(got, expected)):
            assert value(u) == value(v), (T, i, a, b, u, v)
        count += len(got)+2
    return count


def main():
    if not __debug__:
        raise RuntimeError("enable assertions")
    exe = [s for s in sys.argv[1:] if not s.startswith("--")]
    parameters()
    total = functions = matched = 0
    skipped = []
    for T in f.all_formats:
        rng = random.Random(1024*T.radix+T.width)
        words(T, rng)
        n, cases = arithmetic(T, rng, 100)
        total += n
        if "--accuracy" in sys.argv:
            functions += accuracy(T)
        if exe:
            if T.radix == 10 and T.width > 864:
                skipped.append(T.__name__)
            else:
                matched += compare_cpp(str(Path(exe[0]).resolve()), cases)
    print(len(f.all_formats), "formats,", total, "exact arithmetic checks passed")
    if functions:
        print(functions, "function and constant checks passed")
    if exe:
        print(matched, "C++ words matched. Python only:", *skipped)


if __name__ == "__main__":
    main()
