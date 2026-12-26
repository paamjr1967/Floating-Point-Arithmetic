"""python test_words.py ./words.exe [./vectors.exe]. No test needs a network connection."""
import math
import random
import struct
import subprocess
import sys
from pathlib import Path
from fractions import Fraction
import fpa


def fixtures(exe):
    rows = subprocess.check_output([str(Path(exe).resolve())], text=True).splitlines()
    assert len(rows) == 15
    for line in rows:
        name, text, expected = line.split()
        T = getattr(fpa, name[1:].lower())
        assert T(text).hex() == expected, (line, T(text).hex())
        assert T.from_hex(expected) == T(text)
    print(len(rows), "native GCC BID fixtures passed")


def patterns(T, rng):
    w = T.width
    if w == 16:
        yield from range(65536)
        return
    for word in (0, 1, 1 << (w-1), (1 << w)-1, T("inf").bits(), T("-inf").bits(),
                 T("nan").bits() | 37, T("1.25").bits(), T("-0.00").bits()):
        yield word
    if T.radix == 2:
        f = T.p-1
        assert T(1).bits() == T.emax << f
        for word in ((1 << f)-1, 1 << f, (T.emax << f)+1, T("inf").bits()-1, T("inf").bits()+1):
            yield word
    else:
        for tag in (24, 28, 29, 30, 31):
            yield (tag << (w-6)) | ((1 << (w-6))-1)
    for _ in range(1024):
        yield rng.getrandbits(w)


def verify(T, exe):
    rng = random.Random(754+T.width)
    w = T.width
    mask = (1 << w)-1
    cases = []
    for a in patterns(T, rng):
        b = rng.getrandbits(w)
        n = len(cases) % (w+2)
        cases.append((a,b,n))
    data = "".join(f"{T.__name__} {a:0{w//4}x} {b:0{w//4}x} {n}\n" for a,b,n in cases)
    lines = subprocess.check_output([exe], text=True, input=data).splitlines()
    assert len(lines) == len(cases)
    for (a,b,n), line in zip(cases, lines):
        x, y = T.from_bits(a), T.from_bits(b)
        assert x.bits() == a and T.from_bytes(x.to_bytes()).bits() == a
        assert T.from_hex(x.hex()).bits() == a and (x&-1).bits() == a
        assert (x ^ (1 << (w-1))).bits() == a ^ (1 << (w-1))
        if T.radix == 2 and w <= 64:
            native = struct.unpack({16:">e",32:">f",64:">d"}[w], a.to_bytes(w//8,"big"))[0]
            if math.isnan(native):
                assert x.isnan()
            else:
                assert x == native and x._v.is_signed() == (math.copysign(1,native)<0)
        if T.radix == 2 and x.isfinite():
            f = T.p-1
            e = (a >> f) & ((1 << (w-T.p))-1)
            mantissa = (a & ((1 << f)-1)) + ((1 << f) if e else 0)
            exact = (-1 if a >> (w-1) else 1)*mantissa*Fraction(2)**(max(e,1)-T.emax-f)
            assert x.fraction() == exact
        if x.isfinite() and x:
            assert T(str(x)).bits() == a
        r = n % w
        expected = [a&b,a|b,a^b,a^mask,(a<<n)&mask,a>>n,
                    ((a<<r)|(a>>(w-r)))&mask,((a>>r)|(a<<(w-r)))&mask,
                    int.from_bytes(a.to_bytes(w//8,"big"),"little")]
        got = [z.bits() for z in (x&y,x|y,x^y,~x,x<<n,x>>n,x.rotl(n),x.rotr(n),x.byteswap())]
        fields = line.split()
        assert got == expected == [int(s,16) for s in fields[:9]], (T,a,b,n)
        assert x.popcount() == int(fields[9]) == a.bit_count()
        z = T(fields[10])
        if x.isnan():
            assert z.isnan()
        else:
            assert z == x and z._v.is_signed() == x._v.is_signed(), (T,a,x,z)
    print(T.__name__, len(cases), "word pairs passed")
    return len(cases)


if __name__ == "__main__":
    if not __debug__: raise RuntimeError("enable assertions")
    if len(sys.argv) > 2: fixtures(sys.argv[2])
    print(sum(verify(T, str(Path(sys.argv[1]).resolve())) for T in fpa.formats), "total pairs")

