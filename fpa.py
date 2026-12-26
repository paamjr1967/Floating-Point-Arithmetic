"""Format-specific arithmetic. Use strings for decimal literals."""
import cmath as _native_cmath
import decimal
import math
import operator
import random
import re
import statistics
import _pydecimal
from decimal import Decimal, localcontext
from fractions import Fraction
import gmpy2 as g

__version__ = "2.1.0"

# gmpy2 evaluates in the default MPFR range, whatever limits a context requests.
_EMAX = (1 << 30)-1
_EMIN = -_EMAX
_MAX_RATIO_BITS = 1 << 29
_MAX_PHASE_BITS = 1 << 27
_LOG2_10 = math.log2(10)
_NUMERIC = re.compile(r"[+-]?(?:(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?|inf(?:inity)?|(s?nan)(\d*))",
                      re.IGNORECASE | re.ASCII)


def _ratio(x):
    return Fraction(*map(int, x.as_integer_ratio()))


def _literal(text, radix):
    """Accept one decimal literal. Reject text that a backend would turn into NaN."""
    text = text.strip()
    match = _NUMERIC.fullmatch(text)
    if not match or (radix == 2 and match[1] and (match[2] or match[1].lower() == "snan")):
        raise ValueError(f"invalid numeric literal: {text[:80]!r}")
    return text


def _ctx(precision, **options):
    """MPFR work context with the exponent range that gmpy2 evaluates in."""
    return g.context(precision=precision, emin=_EMIN, emax=_EMAX, **options)


def _sign(n): return (n > 0)-(n < 0)


class Number:
    """Base class for immutable-style scalar arithmetic.

    Construct through a concrete format. Strings retain the decimal input.
    Conversion between two library formats must be explicit. Read the exact
    stored value with fraction() or to_decimal(). Nonfinite ratios are invalid.
    """
    __slots__ = ("_v", "_raw")

    @classmethod
    def context(cls):
        if cls.radix == 2:
            if cls.width == 96:
                return g.context(precision=cls.p, emin=cls.emin-cls.p+2, emax=cls.emax+1,
                                 subnormalize=True)
            return g.ieee(cls.width)
        dm = cls._decimal
        return dm.localcontext(dm.Context(prec=cls.p, Emin=cls.emin, Emax=cls.emax,
                                          clamp=1, rounding=dm.ROUND_HALF_EVEN, traps=[]))

    def __init__(self, value=0):
        self._raw = None
        if isinstance(value, Number):
            if type(self) is type(value):
                self._v, self._raw = value._v, value._raw
                return
            value = value._v if value.radix == 2 and value.isfinite() and value else str(value)
        if isinstance(value, (decimal.Decimal, _pydecimal.Decimal)):
            value = str(value)
        if isinstance(value, str):
            value = _literal(value, self.radix)
        elif self.radix == 10 and isinstance(value, _MPFR):
            value = _decimal_text(value, self.p) if value and g.is_finite(value) else str(value)
        with self.context() as ctx:
            if self.radix == 2:
                if isinstance(value, Fraction):
                    value = g.mpq(value.numerator, value.denominator)
                self._v = g.mpfr(value)
            elif isinstance(value, Fraction):
                self._v = ctx.divide(self._integer(value.numerator), self._integer(value.denominator))
            elif isinstance(value, str):
                self._v = ctx.create_decimal(value)
            else:
                self._v = ctx.create_decimal(self._integer(value) if isinstance(value, int)
                                             else self._decimal.Decimal(value))

    @classmethod
    def _integer(cls, n):
        """Exact Decimal from an integer of any size in the backend of this format."""
        n = decimal.Decimal(n)
        return n if cls._decimal is decimal else cls._decimal.Decimal(str(n))

    def _parts(self):
        """Signed integer c and exponent e with a finite value equal to c*radix**e."""
        if not self.isfinite():
            raise OverflowError("finite value required")
        if self.radix == 2:
            c, e = self._v.as_mantissa_exp() if self._v else (0, 0)
            return int(c), int(e)
        sign, digits, e = self._v.as_tuple()
        c = int("".join(map(str, digits)))
        return (-c if sign else c), e

    @classmethod
    def _make(cls, c, e):
        """Round the exact value c*radix**e once."""
        if not c:
            return cls()
        if cls.radix == 10:
            with cls.context() as ctx:
                return cls._stored(ctx.create_decimal(f"{c}E{e}"))
        with _ctx(max(2, abs(c).bit_length())):
            return cls(g.mul_2exp(g.mpfr(c), e))

    @classmethod
    def _stored(cls, v):
        """Wrap a backend value that already carries the precision of this format."""
        x = object.__new__(cls)
        x._v, x._raw = v, None
        return x

    def _signum(self): return 0 if not self else -1 if self._v.is_signed() else 1

    def _magnitude(self):
        """Approximate base-two logarithm of a finite nonzero value."""
        if self.radix == 2:
            return int(g.frexp(self._v)[0])
        return self._v.adjusted()*_LOG2_10

    def fraction(self):
        if self.isfinite() and self and abs(self._magnitude()) > _MAX_RATIO_BITS:
            raise OverflowError("the exact ratio of this value is too large to build")
        return _ratio(self._v)

    def as_integer_ratio(self): return self.fraction().as_integer_ratio()
    def isfinite(self): return self._v.is_finite()
    def isinf(self): return self._v.is_infinite()
    def isnan(self): return self._v.is_nan()
    def __bool__(self): return bool(self._v)
    def __str__(self): return str(self._v)
    def __format__(self, spec):
        if not spec:
            return str(self)
        with self.context():
            return format(self._v, spec)

    def to_decimal(self):
        """Exact finite conversion, including subnormals."""
        if self.radix == 10:
            return self._v
        if not self or not self.isfinite():
            return Decimal(str(self))
        a, b = self.as_integer_ratio()
        with localcontext() as ctx:
            ctx.prec = abs(a).bit_length() + b.bit_length() + 4
            ctx.Emin, ctx.Emax = decimal.MIN_EMIN, decimal.MAX_EMAX
            return Decimal(a) / Decimal(b)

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
        if not self or (n >= 0 and self.isfinite() and self._parts()[1] >= 0):
            return self
        value = type(self)(round(self.fraction(), n))
        return value if value else copysign(value, self)

    def _cast(self, x):
        if isinstance(x, Number) and type(x) is not type(self):
            raise TypeError("convert formats explicitly")
        return type(self)(x)

    def _op(self, x, op):
        if isinstance(x, Complex):
            return NotImplemented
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
        if isinstance(x, Complex) and mod is None:
            return NotImplemented
        if mod is not None:
            return pow(operator.index(self), operator.index(x), operator.index(mod))
        if self > 0 and self._cast(x) == type(self)("0.5"):
            return sqrt(self)
        if self.radix == 10:
            # Exact cases of IEEE 754-2019, 9.2.1, that the decimal backend reports as NaN.
            y = self._cast(x)
            signaling = self._v.is_snan() or y._v.is_snan()
            if not signaling and (y == 0 or self == 1 or self == -1 and y.isinf()):
                return type(self)(1)
            if y.isinf():
                return abs(self)._op(y, operator.pow)
        return self._op(x, operator.pow)

    def __rpow__(self, x): return self._cast(x) ** self

    def __divmod__(self, x):
        return _divide(self, self._cast(x), "floor")

    def __rdivmod__(self, x): return divmod(self._cast(x), self)
    def __floordiv__(self, x): return divmod(self, x)[0]
    def __mod__(self, x): return divmod(self, x)[1]
    def __rfloordiv__(self, x): return divmod(x, self)[0]
    def __rmod__(self, x): return divmod(x, self)[1]
    def bits(self):
        """Unsigned interchange word, including the original payload after from_bits."""
        if self._raw is not None:
            return self._raw
        w, p = self.width, self.p
        sign = int(self._v.is_signed()) << (w-1)
        if self.radix == 2:
            f = p-1
            if not self.isfinite():
                return sign | (((1 << (w-p))-1) << f) | (int(self.isnan()) << (f-1))
            if not self:
                return sign
            c, e = self._parts()
            c = abs(c)
            top = e+c.bit_length()-1
            shift = e-max(top, self.emin)+f
            m = c << shift if shift >= 0 else c >> -shift
            exp = max(0, top-self.emin+1)
            return sign | (exp << f) | (m & ((1 << f)-1))
        if not self.isfinite():
            if self.isinf():
                return sign | (30 << (w-6))
            payload = int("".join(map(str, self._v.as_tuple().digits)) or "0")
            return sign | (31 << (w-6)) | (int(self._v.is_snan()) << (w-7)) | payload
        _, digits, quantum = self._v.as_tuple()
        c = int("".join(map(str, digits)))
        q = quantum - self.emin + p-1
        k = w-7-w//16
        if c < 1 << k:
            return sign | (q << k) | c
        return sign | (3 << (w-3)) | (q << (k-2)) | (c & ((1 << (k-2))-1))

    @classmethod
    def from_bits(cls, word):
        """Decode one word. Noncanonical BID coefficients have numeric value zero."""
        word = operator.index(word)
        w, p = cls.width, cls.p
        k = w-7-w//16  # Lowest exponent bit of a decimal word.
        if not 0 <= word < 1 << w:
            raise ValueError("word outside format width")
        sign = "-" if word >> (w-1) else ""
        if cls.radix == 2:
            f = p-1
            exp = (word >> f) & ((1 << (w-p))-1)
            m = word & ((1 << f)-1)
            if exp == (1 << (w-p))-1:
                result = cls(sign+("nan" if m else "inf"))
            elif not (exp or m):
                result = cls(sign+"0")
            else:
                if exp:
                    m |= 1 << f
                power = cls.emin + max(0, exp-1) - f
                with cls.context():
                    v = g.mul_2exp(g.mpfr(m), power)
                    result = cls(-v if sign else v)
        else:
            tag = (word >> (w-6)) & 31
            if tag == 30:
                result = cls(sign+"Infinity")
            elif tag == 31:
                payload = word & ((1 << (k-3))-1)
                if payload >= 10**(p-1):
                    payload = 0
                kind = "sNaN" if word & (1 << (w-7)) else "NaN"
                result = cls(sign+kind+(str(payload) if payload else ""))
            else:
                shift = k-2 if tag >= 24 else k
                q = (word >> shift) & ((1 << (w-k-1))-1)
                c = (word & ((1 << shift)-1)) | ((1 << k) if tag >= 24 else 0)
                if c >= 10**p:
                    c = 0
                result = cls(f"{sign}{c}e{q+cls.emin-p+1}")
        result._raw = word
        return result

    def hex(self):
        return format(self.bits(), f"0{self.width//4}x")

    @classmethod
    def from_hex(cls, text):
        if len(text) != cls.width//4 or any(ch not in "0123456789abcdefABCDEF" for ch in text):
            raise ValueError("exact-width hexadecimal string required")
        return cls.from_bits(int(text, 16))

    def to_bytes(self, byteorder="big"):
        return self.bits().to_bytes(self.width//8, byteorder)

    @classmethod
    def from_bytes(cls, data, byteorder="big"):
        if len(data) != cls.width//8:
            raise ValueError("wrong byte count")
        return cls.from_bits(int.from_bytes(data, byteorder))

    def _mask(self, y):
        if isinstance(y, Number):
            if type(y) is not type(self):
                raise TypeError("different formats")
            return y.bits()
        return operator.index(y) & ((1 << self.width)-1)

    def __and__(self, y): return self.from_bits(self.bits() & self._mask(y))
    def __or__(self, y): return self.from_bits(self.bits() | self._mask(y))
    def __xor__(self, y): return self.from_bits(self.bits() ^ self._mask(y))
    def __invert__(self): return self.from_bits(self.bits() ^ ((1 << self.width)-1))
    __rand__, __ror__, __rxor__ = __and__, __or__, __xor__

    def _shift(self, n, left):
        n = operator.index(n)
        if n < 0:
            raise ValueError("negative shift")
        word = self.bits()
        if n >= self.width:
            return self.from_bits(0)
        return self.from_bits((word << n) & ((1 << self.width)-1) if left else word >> n)

    def __lshift__(self, n): return self._shift(n, True)
    def __rshift__(self, n): return self._shift(n, False)
    def rotl(self, n):
        n = operator.index(n) % self.width
        return (self << n) | (self >> (self.width-n))

    def rotr(self, n): return self.rotl(-operator.index(n))
    def byteswap(self): return self.from_bytes(self.to_bytes(), "little")
    def popcount(self): return self.bits().bit_count()



    def _cmp(self, x, op):
        if not isinstance(x, (Number, int, float, Decimal, Fraction)):
            return NotImplemented
        if self.isnan() or (x.isnan() if isinstance(x, Number) else x != x):
            return op(math.nan, 0.0)
        return op(_compare(self, x), 0)


def _compare(a, b):
    """Exact order of two values that are not NaN, as -1, 0 or 1."""
    if isinstance(b, Number) and a.radix == b.radix:
        u, v = a._v, b._v
        if a.radix == 10 and a._decimal is not b._decimal:
            u, v = (_pydecimal.Decimal(str(z)) for z in (u, v))
        return (u > v)-(u < v)
    if isinstance(b, Decimal) and a.radix == 10:
        return _sign(_pydecimal.Decimal(str(a._v)).compare(_pydecimal.Decimal(str(b))))
    if isinstance(b, Number):
        infinite, sign = b.isinf(), b._signum()
    else:
        infinite, sign = isinstance(b, (float, Decimal)) and abs(b) == math.inf, _sign(b)
    left = a._signum()
    if left != sign or not sign:
        return _sign(left-sign)
    if infinite or a.isinf():
        return 0 if infinite and a.isinf() else -sign if infinite else sign
    if isinstance(b, Number):
        size = b._magnitude()
    elif isinstance(b, Decimal):
        size = b.adjusted()*_LOG2_10
    else:
        q = Fraction(b)
        size = abs(q.numerator).bit_length()-q.denominator.bit_length()
    gap = a._magnitude()-size
    if abs(gap) > 16+abs(size)*1e-12:
        return sign if gap > 0 else -sign
    b = b.fraction() if isinstance(b, Number) else Fraction(b)
    a = a.fraction()
    return (a > b)-(a < b)


def _divide(a, b, mode):
    """Quotient and exact remainder, each rounded once.

    mode selects the integer quotient: floor, trunc or near (ties to even).
    Modular reduction keeps the cost independent of the exponent gap.
    """
    T = type(a)
    if not (a.isfinite() and b.isfinite()):
        raise OverflowError("finite operands required")
    if not b:
        raise ZeroDivisionError("division by zero")
    (ca, ea), (cb, eb) = a._parts(), b._parts()
    if not ca:
        return T(), T()
    m, d, n = abs(ca), abs(cb), ea-eb
    e = min(ea, eb)
    sa, sign = _sign(ca), _sign(ca)*_sign(cb)
    tail = 0
    if n < 0:
        if -n > m.bit_length()+2:
            # The quotient lies strictly between -1/2 and 1/2.
            if mode == "floor" and sign < 0:
                return T(-1), a+b
            return T(), a
        d *= T.radix**-n
        q, r = divmod(m, d)
        odd = q & 1
    else:
        r = m*pow(T.radix, n, 2*d) % (2*d)
        odd = r >= d
        r -= d if odd else 0
        kept = min(n, 2*T.p+16)
        q, rest = divmod(m*T.radix**kept, d)
        tail = n-kept
        if tail and rest:
            # A sticky digit represents the discarded nonzero part.
            q, tail = q*T.radix+1, tail-1
    r *= sa
    if r and (mode == "floor" and sign < 0 or
              mode == "near" and (2*abs(r) > d or 2*abs(r) == d and odd)):
        q += not tail
        r -= sa*d
    return T._make(sign*q, tail), T._make(r, e)


def _operators():
    for name in ("add", "sub", "mul", "truediv"):
        op = getattr(operator, name)
        setattr(Number, f"__{name}__", lambda a, b, f=op: a._op(b, f))
        setattr(Number, f"__r{name}__", lambda a, b, f=op: a._cast(b)._op(a, f))
    for name in ("lt", "le", "gt", "ge", "eq", "ne"):
        setattr(Number, f"__{name}__", lambda a, b, f=getattr(operator, name): a._cmp(b, f))
    Number.__hash__ = None


_operators()


def _format(radix, width):
    """Create one interchange format from the width formulas of IEEE 754-2019."""
    if radix == 2:
        w = {16: 5, 32: 8, 64: 11}.get(width) or round(4*math.log2(width))-13
        p, emax = width-w, (1 << (w-1))-1
        bias, name = emax, f"binary{width}"
    else:
        p, emax = 9*width//32-2, 3 << (width//16+3)
        bias, name = emax+p-2, f"decimal{width}"
    # libmpdec stops at an exponent of 10**18-1. The pure Python module has no limit.
    backend = decimal if emax <= decimal.MAX_EMAX else _pydecimal
    return type(name, (Number,), {
        "__slots__": (), "__module__": __name__, "radix": radix, "width": width, "p": p,
        "emin": 1-emax, "emax": emax, "bias": bias, "_decimal": backend,
        # IEEE 754 defines no 96-bit binary format. The same formula extends it here.
        "standard": (radix, width) != (2, 96)})


_FORMATS = {(2, _k): _format(2, _k) for _k in (16, *range(32, 1025, 32))} | {
    (10, _k): _format(10, _k) for _k in range(32, 1025, 32)}
globals().update((_T.__name__, _T) for _T in _FORMATS.values())

# The eight formats of the database adapters, the audit and the benchmarks.
formats = (binary16, binary32, binary64, binary128, binary256, decimal32, decimal64, decimal128)
# Every width through 1024 bits, binary first.
all_formats = tuple(_FORMATS.values())


def binary_format(width):
    """Return the binary type for 16 or a multiple of 32 through 1024 bits."""
    return _select(2, width)


def decimal_format(width):
    """Return the decimal type for a multiple of 32 through 1024 bits."""
    return _select(10, width)


def _select(radix, width):
    try:
        return _FORMATS[radix, operator.index(width)]
    except KeyError:
        raise ValueError("width must be a multiple of 32 through 1024 (or binary 16)") from None


for _T in all_formats:
    _T.digits10 = _T.p if _T.radix == 10 else (_T.p-1)*30103//100000
    _T.max_digits10 = _T.p if _T.radix == 10 else 2+_T.p*30103//100000


class Matrix:
    """Rectangular, nonempty rows converted to T. @ uses rounded dot products."""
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


_MPFR = type(g.mpfr(0))


def _wide(x):
    return g.mpfr(str(x._v) if x.radix == 10 else x._v)


def _precision(T):
    """Working bits for one evaluation. At least twice the target precision."""
    return max(512, 2*(T.p if T.radix == 2 else math.ceil(T.p*_LOG2_10))+38)


def _bits(*xs, phase=()):
    """Working bits, plus those that retain the phase of large decimal angles."""
    def exponent(v):
        return max(0, v._v.adjusted()) if v.radix == 10 and v.isfinite() and v else 0
    base = max(_precision(type(v)) for v in xs)
    extra = max([min(64, exponent(v)) for v in xs]+[exponent(v) for v in phase])
    if 4*extra > _MAX_PHASE_BITS:
        raise OverflowError("the angle is too large for argument reduction")
    return base+4*extra


def _decimal_text(v, p):
    """Decimal digits of a finite nonzero MPFR value, enough to round once to p digits."""
    ends = []
    for mode in (g.RoundToZero, g.RoundAwayZero):
        with _ctx(v.precision, round=mode):
            ends.append(v.digits(10, p+20)[:2])
    digits, e = ends[0]
    sign, digits = ("-", digits[1:]) if digits[0] == "-" else ("", digits)
    # One sticky digit keeps an inexact value off every rounding boundary.
    return f"{sign}0.{digits}{'' if ends[0] == ends[1] else '1'}E{e}"


def _rounded(T, v):
    return T(v)


def _in_range(T, ctx):
    """Reject a result that left the exponent range of MPFR but not that of T."""
    limit = T.emax if T.radix == 2 else T.emax*4
    if (ctx.overflow or ctx.underflow) and limit > _EMAX:
        raise OverflowError(f"{T.__name__} exceeds the exponent range of MPFR in this function")


_PHASE = {"sin", "cos", "tan", "cot"}


def _real(name, x, *args):
    if not isinstance(x, Number):
        return getattr(math, name)(x, *args)
    T = type(x)
    values = [x] + [x._cast(y) for y in args]
    if name in ("fmod", "remainder"):
        y = values[1]
        if not y or x.isinf() or x.isnan() or y.isnan():
            return T("nan")
        if y.isinf():
            return x
        result = _divide(x, y, "trunc" if name == "fmod" else "near")[1]
        return result if result else copysign(result, x)
    if x.radix == 10 and name in ("sqrt", "exp", "log", "log10") and not args:
        with T.context() as ctx:
            return T._stored(getattr(ctx, "ln" if name == "log" else name)(x._v))
    wide = x.radix == 10 or name in ("degrees", "radians") or (name == "log" and args)
    with _ctx(_bits(*values, phase=values[:1] if name in _PHASE else ())) if wide else T.context() as ctx:
        vs = [_wide(y) if x.radix == 10 else y._v for y in values]
        if name == "lgamma":
            z = g.lgamma(vs[0])[0]
        elif name == "log" and args:
            z = g.log(vs[0]) / g.log(vs[1])
        else:
            z = getattr(g, name)(*vs)
        if wide:
            _in_range(T, ctx)
            z = _rounded(T, z)
        return z if wide else T(z)


def _function(name):
    def evaluate(x, *args):
        return _real(name, x, *args)
    evaluate.__name__ = name
    evaluate.__doc__ = (f"Evaluate {name} in the first argument’s format. "
                        "Angles use radians except for degrees/radians. "
                        "See ROUTINES.md for argument order and domains.")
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
def ldexp(x, n):
    """Return x times two to the integer n, rounded once for |n| through 10000."""
    n = operator.index(n)
    if not x or not isfinite(x):
        return x
    T = type(x)
    c, e = x._parts()
    if T.radix == 2:
        return T._make(c, e+n)
    if 0 <= n <= 10000:
        return T._make(c << n, e)
    if -10000 <= n < 0:
        return T._make(c*5**-n, e+n)
    with _ctx(_precision(T)) as ctx:
        z = g.mul_2exp(_wide(x), n)
        _in_range(T, ctx)
        return _rounded(T, z)


def pow(x, y, mod=None): return x ** y if mod is None else _builtin_pow(x, y, mod)


from builtins import pow as _builtin_pow
from math import ceil, floor, trunc, factorial, comb, perm, gcd, lcm, prod, inf, nan, pi, e, tau


def constant(T, name):
    """Evaluate each constant before rounding once to the selected type."""
    with _ctx(_precision(T)):
        values = {"pi": g.const_pi, "e": lambda: g.exp(1), "tau": lambda: 2*g.const_pi(),
                  "ln2": g.const_log2, "ln10": lambda: g.log(10), "sqrt2": lambda: g.sqrt(2),
                  "sqrt3": lambda: g.sqrt(3), "phi": lambda: (1+g.sqrt(5))/2,
                  "egamma": g.const_euler, "inf": lambda: g.mpfr("inf"),
                  "nan": lambda: g.mpfr("nan")}
        return _rounded(T, values[name]())


def modf(x):
    """Return fractional and integral components with the input sign."""
    if not isfinite(x):
        return (x if isnan(x) else copysign(type(x)(), x)), x
    if not x or x._parts()[1] >= 0:
        return copysign(type(x)(), x), x
    whole = type(x)(int(x) if x._magnitude() > -8 else 0)
    return copysign(x-whole, x), copysign(whole, x)


def frexp(x):
    """Return the target mantissa and integer exponent for a power-of-two decomposition."""
    if not x or not isfinite(x):
        return x, 0
    c, e = x._parts()
    if x.radix == 2:
        n = abs(c).bit_length()
        return x._make(c, -n), e+n
    if abs(e) > 2000:
        with _ctx(_precision(type(x))) as ctx:
            n, m = g.frexp(_wide(x))
            _in_range(type(x), ctx)
            return _rounded(type(x), m), int(n)
    a, b = abs(x).as_integer_ratio()
    k = a.bit_length() - b.bit_length()
    n = k + (Fraction(a, b) >= Fraction(2)**k)
    return ldexp(x, -n), n


def fsum(xs):
    """Accumulate finite stored values as exact fractions, then round once."""
    xs = list(xs)
    if not xs or not isinstance(xs[0], Number):
        return math.fsum(xs)
    a = xs[0]
    vals = [a._cast(v) for v in xs]
    if not all(map(isfinite, vals)):
        return sum(vals, type(a)())
    return type(a)(sum((v.fraction() for v in vals), Fraction()))


def hypot(*xs):
    """Euclidean norm with extended intermediate precision and target-type output."""
    if not xs or not isinstance(xs[0], Number):
        return math.hypot(*xs)
    T = type(xs[0])
    vals = [xs[0]._cast(v) for v in xs]
    if any(map(isinf, vals)): return T("inf")
    if any(map(isnan, vals)): return T("nan")
    with _ctx(_precision(T)) as ctx:
        z = g.sqrt(sum(_wide(v)**2 for v in vals))
        _in_range(T, ctx)
        return _rounded(T, z)


def dist(a, b): return hypot(*(x-y for x, y in zip(a, b, strict=True)))


def isclose(a, b, *, rel_tol=1e-9, abs_tol=0):
    """Compare exact finite ratios using relative and absolute tolerances."""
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
        "stdev": stdev(xs)}


def regression(xs, ys):
    """Return slope and intercept from paired finite samples with distinct predictors."""
    x, y = list(xs), list(ys)
    if len(x) != len(y) or len(x) < 2: raise ValueError("paired data required")
    T = type(x[0])
    u, v = [t.fraction() for t in x], [t.fraction() for t in y]
    a, b = statistics.mean(u), statistics.mean(v)
    m = sum((i-a)*(j-b) for i, j in zip(u, v))/sum((i-a)**2 for i in u)
    return T(m), T(b-m*a)


def _stat(xs, op):
    xs = list(xs)
    if not xs:
        raise statistics.StatisticsError("empty sample")
    first = xs[0]
    return type(first)(op([first._cast(x).fraction() for x in xs]))


def mean(xs): return _stat(xs, statistics.mean)
def median(xs): return _stat(xs, statistics.median)
def mode(xs): return _stat(xs, statistics.mode)
def variance(xs): return _stat(xs, statistics.variance)


def stdev(xs):
    """Sample deviation. Take the square root before conversion to the destination type."""
    xs = list(xs)
    q = statistics.variance([xs[0]._cast(x).fraction() for x in xs])
    with _ctx(_precision(type(xs[0]))+128):
        return _rounded(type(xs[0]), g.sqrt(g.mpfr(g.mpq(q.numerator, q.denominator))))


def sample(T, n, seed=0, distribution="random", *args):
    """Use seeded integer bits, then transform in extended precision."""
    rng = random.Random(seed)
    bits = _precision(T)
    with _ctx(bits):
        def u():
            return g.mpfr(2*rng.getrandbits(bits-1)+1) / (1 << bits)

        def normal():
            return g.sqrt(-2*g.log(u())) * g.cos(2*g.const_pi()*u())

        def gamma_sample(shape):
            if shape < 1:
                return gamma_sample(shape+1)*u()**(1/shape)
            d = shape-g.mpfr(1)/3
            c = 1/g.sqrt(9*d)
            while True:
                z = normal()
                if 1+c*z <= 0:
                    continue
                v = (1+c*z)**3
                if g.log(u()) < z*z/2+d*(1-v+g.log(v)):
                    return d*v

        def draw():
            if distribution == "random" and not params:
                return u()
            if distribution == "uniform":
                a, b = params
                return a+(b-a)*u()
            if distribution in ("gauss", "normalvariate"):
                mu, sigma = params or (0, 1)
                return mu+sigma*normal()
            if distribution == "expovariate":
                rate, = params or (1,)
                if not rate:
                    raise ValueError("zero rate")
                return -g.log(u())/rate
            if distribution == "betavariate":
                a, b = params
                if min(a, b) <= 0:
                    raise ValueError("positive shape required")
                x, y = gamma_sample(a), gamma_sample(b)
                if not x+y:
                    raise ArithmeticError("beta samples underflowed")
                return x/(x+y)
            if distribution == "triangular":
                a, b, *m = params or (g.mpfr(0), g.mpfr(1))
                mid = m[0] if m else (a+b)/2
                if not a <= mid <= b or len(m) > 1:
                    raise ValueError("invalid triangular parameters")
                if a == b:
                    return a
                v = u()
                if v < (mid-a)/(b-a):
                    return a+g.sqrt(v*(b-a)*(mid-a))
                return b-g.sqrt((1-v)*(b-a)*(b-mid))
            raise ValueError("unsupported distribution or parameters")

        params = [_wide(T(x)) for x in args]
        if not all(g.is_finite(v) for v in params):
            raise ValueError("finite parameters required")
        out = []
        for _ in range(n):
            value = _rounded(T, draw())
            if distribution == "random" and value == 1:
                value = T(1)-T(T.radix)**(-T.p)
            out.append(value)
        return out


class Complex:
    """Pair of target-format components. Operations use MPC guard precision."""
    __slots__ = ("T", "real", "imag")

    def __init__(self, T, real=0, imag=0):
        self.T = T
        self.real, self.imag = T(real), T(imag)

    def __repr__(self):
        return f"Complex({self.T.__name__}, '{self.real}', '{self.imag}')"

    def _cast(self, v):
        if isinstance(v, Complex):
            if v.T != self.T:
                raise TypeError("convert components explicitly")
            return v
        return Complex(self.T, v)

    def _evaluate(self, fn, *others, phase=()):
        zs = [self] + [self._cast(o) for o in others]
        with _ctx(_bits(*(v for z in zs for v in (z.real, z.imag)), phase=phase)) as ctx:
            w = fn(*(g.mpc(_wide(z.real), _wide(z.imag)) for z in zs))
            _in_range(self.T, ctx)
            if isinstance(w, g.mpc):
                return Complex(self.T, _rounded(self.T, w.real), _rounded(self.T, w.imag))
            return _rounded(self.T, w)

    def __eq__(self, v):
        if not isinstance(v, (Complex, Number, int, float, Decimal, Fraction)):
            return NotImplemented
        z = self._cast(v)
        return self.real == z.real and self.imag == z.imag

    def __add__(self, v): return self._evaluate(operator.add, v)
    def __sub__(self, v): return self._evaluate(operator.sub, v)
    def __mul__(self, v): return self._evaluate(operator.mul, v)
    def __truediv__(self, v): return self._evaluate(operator.truediv, v)
    def __pow__(self, v):
        z = self._cast(v)
        return self._evaluate(operator.pow, z, phase=(z.real, z.imag))
    def __rsub__(self, v): return self._cast(v)-self
    def __rtruediv__(self, v): return self._cast(v)/self
    def __rpow__(self, v): return self._cast(v)**self
    __radd__ = __add__
    __rmul__ = __mul__

    def __neg__(self): return Complex(self.T, -self.real, -self.imag)
    def __abs__(self): return self._evaluate(abs)
    def conjugate(self): return Complex(self.T, self.real, -self.imag)


class _ComplexMath:
    def __getattr__(self, name):
        native = getattr(_native_cmath, name)
        if name not in ("exp sqrt log log10 sin cos tan asin acos atan sinh cosh tanh "
                        "asinh acosh atanh phase polar rect isfinite isinf isnan isclose").split():
            return native

        def apply(z, *args, **kwargs):
            if name == "rect" and isinstance(z, Number):
                angle, = args
                theta = z._cast(angle)
                with _ctx(_bits(z, theta, phase=(theta,))) as ctx:
                    w = g.rect(_wide(z), _wide(theta))
                    _in_range(type(z), ctx)
                    return Complex(type(z), _rounded(type(z), w.real), _rounded(type(z), w.imag))
            if isinstance(z, Number):
                z = Complex(type(z), z)
            if not isinstance(z, Complex):
                return native(z, *args, **kwargs)
            if name == "polar": return abs(z), z._evaluate(g.phase)
            if name == "isfinite": return isfinite(z.real) and isfinite(z.imag)
            if name == "isinf": return isinf(z.real) or isinf(z.imag)
            if name == "isnan": return isnan(z.real) or isnan(z.imag)
            if name == "isclose":
                other = z._cast(args[0])
                if z == other: return True
                if not self.isfinite(z) or not self.isfinite(other): return False
                rt, at = kwargs.get("rel_tol", 1e-9), kwargs.get("abs_tol", 0)
                if min(rt, at) < 0: raise ValueError("negative tolerance")
                return abs(z-other) <= max(max(abs(z), abs(other))*rt, at)
            if name == "log" and args:
                return z._evaluate(lambda a, b: g.log(a)/g.log(b), *args)
            phase = {"sin": (z.real,), "cos": (z.real,), "exp": (z.imag,), "sinh": (z.imag,),
                     "cosh": (z.imag,), "tan": (z.real,), "tanh": (z.imag,)}.get(name, ())
            return z._evaluate(getattr(g, name), *args, phase=phase)
        return apply


cmath = _ComplexMath()
