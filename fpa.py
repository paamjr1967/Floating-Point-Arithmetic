"""Format-specific arithmetic. Use strings for decimal literals."""
import cmath
import decimal
import math
import operator
import random
import statistics
from decimal import Decimal, localcontext
from fractions import Fraction
import gmpy2 as g

__version__ = "1.0.0"


def _ratio(x):
    return Fraction(*map(int, x.as_integer_ratio()))


class Number:
    __slots__ = ("_v",)

    @classmethod
    def context(cls):
        if cls.radix == 2:
            return g.ieee(cls.width)
        return localcontext(decimal.Context(prec=cls.p, Emin=cls.emin, Emax=cls.emax,
                                            clamp=1, rounding=decimal.ROUND_HALF_EVEN, traps=[]))

    def __init__(self, value=0):
        if isinstance(value, Number):
            if type(self) is type(value):
                self._v = value._v
                return
            value = value.fraction() if value.isfinite() and value else str(value)
        with self.context() as ctx:
            if self.radix == 2:
                if isinstance(value, Decimal):
                    value = str(value)
                if isinstance(value, Fraction):
                    value = g.mpq(value.numerator, value.denominator)
                self._v = g.mpfr(value)
            elif isinstance(value, Fraction):
                self._v = ctx.divide(Decimal(value.numerator), Decimal(value.denominator))
            else:
                self._v = ctx.create_decimal(Decimal(value))

    def fraction(self): return _ratio(self._v)
    def as_integer_ratio(self): return self.fraction().as_integer_ratio()
    def isfinite(self): return self._v.is_finite()
    def isinf(self): return self._v.is_infinite()
    def isnan(self): return self._v.is_nan()
    def __bool__(self): return bool(self._v)
    def __str__(self): return str(self._v)
    def __repr__(self): return f"{type(self).__name__}('{self}')"
    def __float__(self): return float(self._v)
    def __int__(self): return int(self.fraction())
    def __trunc__(self): return int(self)
    def __floor__(self): return math.floor(self.fraction())
    def __ceil__(self): return math.ceil(self.fraction())

    def __index__(self):
        n = int(self)
        if n != self.fraction():
            raise TypeError("integral operand required")
        return n

    def __round__(self, n=None):
        if n is None:
            return round(self.fraction())
        return type(self)(round(self.fraction(), n))

    def _cast(self, x):
        if isinstance(x, Number) and type(x) is not type(self):
            raise TypeError("convert formats explicitly")
        return type(self)(x)

    def _op(self, x, op):
        y = self._cast(x)
        with self.context():
            return type(self)(op(self._v, y._v))

    def __pos__(self): return self
    def __neg__(self):
        with self.context():
            return type(self)(-self._v if self.radix == 2 else self._v.copy_negate())

    def __abs__(self):
        return -self if self._v.is_signed() else self

    def __pow__(self, x, mod=None):
        if mod is not None:
            return pow(operator.index(self), operator.index(x), operator.index(mod))
        if self._cast(x) == type(self)("0.5"):
            return sqrt(self)
        return self._op(x, operator.pow)

    def __rpow__(self, x): return self._cast(x) ** self

    def __divmod__(self, x):
        q, r = divmod(self.fraction(), self._cast(x).fraction())
        return type(self)(q), type(self)(r)

    def __rdivmod__(self, x): return divmod(self._cast(x), self)
    def __floordiv__(self, x): return divmod(self, x)[0]
    def __mod__(self, x): return divmod(self, x)[1]
    def __rfloordiv__(self, x): return divmod(x, self)[0]
    def __rmod__(self, x): return divmod(x, self)[1]
    def __invert__(self): return ~operator.index(self)

    def _cmp(self, x, op):
        if isinstance(x, Number):
            x = x.fraction() if x.isfinite() else float(x)
        if not isinstance(x, (int, float, Decimal, Fraction)):
            return NotImplemented
        a = self.fraction() if self.isfinite() else float(self)
        with localcontext() as ctx:
            ctx.traps[decimal.InvalidOperation] = False
            return op(a, x)


def _operators():
    for name in ("add", "sub", "mul", "truediv"):
        op = getattr(operator, name)
        setattr(Number, f"__{name}__", lambda a, b, f=op: a._op(b, f))
        setattr(Number, f"__r{name}__", lambda a, b, f=op: a._cast(b)._op(a, f))
    for name in ("lt", "le", "gt", "ge", "eq", "ne"):
        setattr(Number, f"__{name}__", lambda a, b, f=getattr(operator, name): a._cmp(b, f))
    Number.__hash__ = None
    for name in ("and", "or", "xor", "lshift", "rshift"):
        op = getattr(operator, "__" + name + "__")
        setattr(Number, f"__{name}__", lambda a, b, f=op: f(operator.index(a), operator.index(b)))
        setattr(Number, f"__r{name}__", lambda a, b, f=op: f(operator.index(b), operator.index(a)))


_operators()


class binary16(Number):
    radix, width, p, emin, emax = 2, 16, 11, -14, 15


class binary32(Number):
    radix, width, p, emin, emax = 2, 32, 24, -126, 127


class binary64(Number):
    radix, width, p, emin, emax = 2, 64, 53, -1022, 1023


class binary128(Number):
    radix, width, p, emin, emax = 2, 128, 113, -16382, 16383


class binary256(Number):
    radix, width, p, emin, emax = 2, 256, 237, -262142, 262143


class decimal32(Number):
    radix, width, p, emin, emax = 10, 32, 7, -95, 96


class decimal64(Number):
    radix, width, p, emin, emax = 10, 64, 16, -383, 384


class decimal128(Number):
    radix, width, p, emin, emax = 10, 128, 34, -6143, 6144


formats = (binary16, binary32, binary64, binary128, binary256, decimal32, decimal64, decimal128)


class Matrix:
    def __init__(self, T, rows):
        self.T = T
        self.rows = tuple(tuple(T(x) for x in row) for row in rows)
        if not self.rows or not self.rows[0] or any(len(r) != len(self.rows[0]) for r in self.rows):
            raise ValueError("non-empty rectangular matrix required")

    def __matmul__(self, other):
        if self.T != other.T or len(self.rows[0]) != len(other.rows):
            raise ValueError("incompatible dimensions or formats")
        cols = tuple(zip(*other.rows))
        return Matrix(self.T, [[sum((x*y for x, y in zip(row, col)), self.T())
                                 for col in cols] for row in self.rows])


def _wide(x):
    if not x.isfinite() or not x:
        return g.mpfr(str(x))
    return g.mpfr(g.mpq(*x.as_integer_ratio()))


def _real(name, x, *args):
    if not isinstance(x, Number):
        return getattr(math, name)(x, *args)
    T = type(x)
    values = [x] + [x._cast(y) for y in args]
    if x.radix == 10 and name in ("sqrt", "exp", "log", "log10") and not args:
        with T.context() as ctx:
            return T(getattr(ctx, "ln" if name == "log" else name)(x._v))
    with g.ieee(256) if x.radix == 10 else T.context():
        vs = [_wide(y) if x.radix == 10 else y._v for y in values]
        if name == "lgamma":
            z = g.lgamma(vs[0])[0]
        elif name == "log" and args:
            z = g.log(vs[0]) / g.log(vs[1])
        else:
            z = getattr(g, name)(*vs)
        return T(str(z) if x.radix == 10 else z)


def _function(name):
    def evaluate(x, *args):
        return _real(name, x, *args)
    evaluate.__name__ = name
    return evaluate


for _name in ("sqrt cbrt exp expm1 log log1p log2 log10 sin cos tan asin acos atan atan2 "
              "sinh cosh tanh asinh acosh atanh degrees radians erf erfc gamma lgamma "
              "fmod remainder").split():
    globals()[_name] = _function(_name)


def isfinite(x): return x.isfinite() if isinstance(x, Number) else math.isfinite(x)
def isinf(x): return x.isinf() if isinstance(x, Number) else math.isinf(x)
def isnan(x): return x.isnan() if isinstance(x, Number) else math.isnan(x)
def fabs(x): return abs(x)
def copysign(x, y): return -abs(x) if x._cast(y)._v.is_signed() else abs(x)
def ldexp(x, n): return type(x)(x.fraction() * Fraction(2)**operator.index(n)) if x and isfinite(x) else x
def pow(x, y, mod=None): return x ** y if mod is None else _builtin_pow(x, y, mod)


from builtins import pow as _builtin_pow
from math import ceil, floor, trunc, factorial, comb, perm, gcd, lcm, prod, inf, nan, pi, e, tau


def constant(T, name):
    with g.ieee(256):
        return T(str({"pi": g.const_pi(), "e": g.exp(1), "tau": 2*g.const_pi(),
                      "inf": inf, "nan": nan}[name]))


def modf(x):
    if not isfinite(x):
        return (x if isnan(x) else copysign(type(x)(), x)), x
    return copysign(x-int(x), x), copysign(type(x)(int(x)), x)


def frexp(x):
    if not x or not isfinite(x):
        return x, 0
    a, b = abs(x).as_integer_ratio()
    k = a.bit_length() - b.bit_length()
    n = k + (Fraction(a, b) >= Fraction(2)**k)
    return ldexp(x, -n), n


def fsum(xs):
    xs = list(xs)
    if not xs or not isinstance(xs[0], Number):
        return math.fsum(xs)
    a = xs[0]
    vals = [a._cast(v) for v in xs]
    if not all(map(isfinite, vals)):
        return sum(vals, type(a)())
    return type(a)(sum((v.fraction() for v in vals), Fraction()))


def hypot(*xs):
    if not xs or not isinstance(xs[0], Number):
        return math.hypot(*xs)
    T = type(xs[0])
    vals = [xs[0]._cast(v) for v in xs]
    if any(map(isinf, vals)): return T("inf")
    if any(map(isnan, vals)): return T("nan")
    with g.context(precision=max(256, 2*T.p+32)):
        return T(str(g.sqrt(sum(_wide(v)**2 for v in vals))))


def dist(a, b): return hypot(*(x-y for x, y in zip(a, b, strict=True)))


def isclose(a, b, *, rel_tol=1e-9, abs_tol=0):
    if min(rel_tol, abs_tol) < 0:
        raise ValueError("negative tolerance")
    if a == b: return True
    if not isfinite(a) or not isfinite(b): return False
    x, y = _ratio(a), _ratio(b)
    return abs(x-y) <= max(_ratio(abs_tol), _ratio(rel_tol)*max(abs(x), abs(y)))


def describe(xs):
    """Exact summaries of stored samples, rounded to the first format."""
    xs = list(xs)
    T = type(xs[0])
    q = [x.fraction() for x in xs]
    return {key: T(getattr(statistics, key)(q)) for key in ("mean", "median", "mode", "variance")} | {
        "stdev": sqrt(T(statistics.variance(q)))}


def regression(xs, ys):
    x, y = list(xs), list(ys)
    if len(x) != len(y) or len(x) < 2: raise ValueError("paired data required")
    T = type(x[0])
    u, v = [t.fraction() for t in x], [t.fraction() for t in y]
    a, b = statistics.mean(u), statistics.mean(v)
    m = sum((i-a)*(j-b) for i, j in zip(u, v))/sum((i-a)**2 for i in u)
    return T(m), T(b-m*a)


def sample(T, n, seed=0, distribution="random", *args):
    rng = random.Random(seed)
    if distribution not in ("random", "uniform", "gauss", "expovariate", "betavariate", "triangular"):
        raise ValueError("unsupported distribution")
    return [T(getattr(rng, distribution)(*args)) for _ in range(n)]
