"""Check C++ and Python values against Arb enclosures, with independent grid rounding.

Usage: python accuracy.py ./audit.exe [--csv results.csv]
The optional CSV records each real component separately. No binary64 conversion
is involved in deciding whether a value passed.
"""
import argparse
import csv
from collections import Counter
from fractions import Fraction as Q
from functools import lru_cache
from pathlib import Path
import subprocess
from flint import arb, acb, ctx
import fpa as f


def ratio(endpoint):
    mantissa, exponent = endpoint.man_exp()
    return int(mantissa)*Q(2)**int(exponent)


def nearest(q, T):
    """Nearest grid value and local unit, including the subnormal interval."""
    b = T.radix
    if not q:
        return Q(0), Q(b)**(T.emin+1-T.p)
    e = abs(q).numerator.bit_length()-q.denominator.bit_length()
    if b == 10:
        e = e*30103//100000
    scale = Q(b)**e
    while abs(q) < scale:
        scale /= b
        e -= 1
    while abs(q) >= scale*b:
        scale *= b
        e += 1
    step = Q(b)**(max(e, T.emin)+1-T.p)
    return round(q/step)*step, step


@lru_cache(None)
def reference_constant(name):
    return {"pi": arb.pi, "tau": lambda: 2*arb.pi(), "e": arb.const_e,
            "ln2": arb.const_log2, "ln10": lambda: arb(10).log(),
            "sqrt2": lambda: arb(2).sqrt(), "sqrt3": lambda: arb(3).sqrt(),
            "phi": lambda: (1+arb(5).sqrt())/2, "egamma": arb.const_euler}[name]()


def function(name, x):
    if name.startswith("c_"):
        z = acb(x, arb(1)/4)
        op = name[2:-3]
        if op == "pow":
            w = z**(arb(5)/4)
        elif op == "log10":
            w = z.log()/arb(10).log()
        else:
            w = getattr(z, op)()
        return w.real if name.endswith("_re") else w.imag
    if name.startswith("bessel_"):
        return getattr(x, name[:8])(arb(1)/2 if name.endswith("_half") else 1)
    custom = {
        "cbrt": lambda: x.root(3), "exp2": lambda: arb(2)**x,
        "log10": lambda: x.log()/arb(10).log(), "log2": lambda: x.log()/arb.const_log2(),
        "tgamma": x.gamma, "riemann_zeta": x.zeta, "pow": lambda: x**(arb(5)/4),
        "hypot": lambda: (x*x+arb(9)/16).sqrt(), "atan2": lambda: arb.atan2(x, arb(3)/4),
        "beta": lambda: x.gamma()*(arb(5)/4).gamma()/(x+arb(5)/4).gamma(),
        "legendre": lambda: x.legendre_p(3), "hermite": lambda: x.hermite_h(3),
        "laguerre": lambda: x.laguerre_l(3), "degrees": lambda: 180*x/arb.pi(),
        "radians": lambda: x*arb.pi()/180,
    }
    return custom[name]() if name in custom else getattr(x, name)()


def python_result(name, x):
    if name.startswith("c_"):
        z = f.Complex(type(x), x, "0.25")
        op = name[2:-3]
        w = z**type(x)("1.25") if op == "pow" else getattr(f.cmath, op)(z)
        return w.real if name.endswith("_re") else w.imag
    if name in ("beta", "riemann_zeta", "legendre", "hermite", "laguerre", "exp2") or name.startswith("bessel_"):
        return None
    if name in ("atan2", "hypot"): return getattr(f, name)(x, type(x)("0.75"))
    if name == "pow": return x**type(x)("1.25")
    return getattr(f, "gamma" if name == "tgamma" else name)(x)


def positions(q, lo, hi):
    """Count identical fractional prefix and maximum matching rounded places."""
    prefix, last = 0, 0
    for n in range(1, 91):
        m = 10**n
        assert int(lo*m) == int(hi*m) and round(lo*m) == round(hi*m)
        if int(q*m) == int(lo*m):
            prefix = n
        if round(q*m) == round(lo*m):
            last = n
    assert last < 90
    return prefix, last


def run(exe, output=None):
    if not __debug__:
        raise RuntimeError("keep assertions enabled")
    rows, errors = [], []
    counts = Counter()
    maxima = {}
    constants = {}

    def compare(T, name, token, target, values, fixed=None):
        lo, hi = ratio(target.lower()), ratio(target.upper())
        expected, unit = nearest(lo, T)
        assert expected == nearest(hi, T)[0], (T, name, token, "increase reference precision")
        for language, value in values.items():
            if value is None:
                continue
            assert type(value) is T
            q = value.fraction()
            ok = q == expected
            bound = max(abs(q-lo), abs(q-hi))/unit
            key = (T.__name__, language, "constant" if fixed else "complex" if name.startswith("c_") else "real")
            counts[key] += 1
            maxima[key] = max(maxima.get(key, Q(0)), bound)
            if not ok: errors.append((key, name, token, str(value), float(bound)))
            prefix = last = ""
            if fixed:
                assert format(value, ".90f") == fixed and Q(fixed) == Q(round(q*10**90), 10**90)
                prefix, last = positions(q, lo, hi)
                constants.setdefault(T.__name__, {})[name] = (prefix, last)
            rows.append([*key, name, token, str(value), ok, float(bound), prefix, last])

    with ctx.workprec(640):
        lines = subprocess.check_output([str(Path(exe).resolve())], text=True).splitlines()
        assert len(lines) == 8*(9+9*(26+13+34)-17)+3, len(lines)
        assert len(set(tuple(line.split()[:3]) for line in lines)) == len(lines)
        for line in lines:
            fmt, op, token, value, *tail = line.split()
            T = getattr(f, fmt)
            cpp = T(value)
            if op == "constant":
                compare(T, token, "-", reference_constant(token),
                        {"C++": cpp, "Python": f.constant(T, token)}, tail[0])
                continue
            x = T(token)
            with ctx.workprec(640 + (4*max(0, x._v.adjusted()) if T.radix == 10 else 0)):
                if T.radix == 10:
                    arg = arb(str(x))
                else:
                    a, b = x.as_integer_ratio()
                    arg = arb(a)/b
                compare(T, op, token, function(op, arg), {"C++": cpp, "Python": python_result(op, x)})
                if op == "sqrt":
                    for unit in ("degrees", "radians"):
                        compare(T, unit, token, function(unit, arg), {"Python": python_result(unit, x)})
    if output:
        with open(output, "w", newline="", encoding="utf8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["format","language","family","operation","input","value","nearest",
                             "ulp_bound_approx","matching_prefix","last_matching_places"])
            writer.writerows(rows)
    print("Constant places (common prefix / last matching rounded place)")
    print("Format", *next(iter(constants.values())))
    for T, digits in constants.items():
        print(T, *(f"{a}/{b}" for a,b in digits.values()))
    for language in ("Python", "C++"):
        for family in ("constant", "real", "complex"):
            keys = [k for k in counts if k[1:] == (language, family)]
            print(language, family, sum(counts[k] for k in keys), "worst ULP bound ~",
                  format(float(max(maxima[k] for k in keys)), ".10g"))
    if errors:
        for case in errors[:15]: print(case)
        raise AssertionError(f"{len(errors)} differences out of {len(rows)}")
    print(len(rows), "nearest-value matches")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable")
    parser.add_argument("--csv")
    args = parser.parse_args()
    run(args.executable, args.csv)

