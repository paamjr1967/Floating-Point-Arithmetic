# Floating-Point-Arithmetic

Version 2.1.0 • MIT

See [the routine reference](ROUTINES.md) for signatures, domain restrictions, accuracy and timing commands.

This small Python and C++23 library compares arithmetic in eight bounded formats.
Each name denotes a distinct numeric type. The widths describe the target
arithmetic and interchange word. Object storage includes additional memory.

| Type | Radix | Significant digits | Normal exponents | Smallest subnormal |
|---|---:|---:|---:|---:|
| binary16 | 2 | 11 | −14 to 15 | 2^-24 |
| binary32 | 2 | 24 | −126 to 127 | 2^-149 |
| binary64 | 2 | 53 | −1022 to 1023 | 2^-1074 |
| binary128 | 2 | 113 | −16382 to 16383 | 2^-16494 |
| binary256 | 2 | 237 | −262142 to 262143 | 2^-262378 |
| decimal32 | 10 | 7 | −95 to 96 | 10^-101 |
| decimal64 | 10 | 16 | −383 to 384 | 10^-398 |
| decimal128 | 10 | 34 | −6143 to 6144 | 10^-6176 |

## Formats through 1024 bits

The eight formats above remain the default set, `f.formats`. The width formulas
of IEEE 754-2019 (tables 3.5 and 3.6) also give a type for every multiple of 32.

| Family | Widths | p | emax | Bias |
|---|---|---|---|---|
| binary{k}, k ≥ 128 | 128, 160, ..., 1024 | k − round(4 log2 k) + 13 | 2^(k−p−1) − 1 | emax |
| decimal{k}, k ≥ 32 | 32, 64, ..., 1024 | 9k/32 − 2 | 3 × 2^(k/16+3) | emax + p − 2 |

```python
T = f.binary_format(1024)      # the same type as f.binary1024, p = 997
D = f.decimal_format(1024)     # the same type as f.decimal1024, p = 286
print(T("0.1")+T("0.2")-T("0.3"), D("0.1")+D("0.2"), len(f.all_formats))
```

```cpp
using T = fpa::binary<1024>;
using D = fpa::decimal<864>;
```

* binary96 follows the same formula as an extension. IEEE 754 does not define it,
  and `f.binary96.standard` is False.
* decimal896 through decimal1024 exceed the exponent limit of libmpdec (10^18 − 1).
  Python evaluates them with its pure Python decimal module, which is slower.
  C++ rejects them at compile time.
* gmpy2 evaluates functions such as sinh or cbrt within binary exponents of about
  ±2^30. Beyond that range a wide decimal format raises OverflowError. Core
  arithmetic, sqrt, exp, log, log10 and powers cover the full decimal range.
  C++ has the same coverage. Its MPFR limit is about ±2^30 where long has 32 bits,
  as on Windows, and the library throws std::overflow_error beyond it.
* Exact ratios of extreme values, and sine or cosine of extreme angles, raise
  OverflowError instead of exhausting memory.
* The database adapters, the accuracy audit and the benchmarks use the eight formats.

```sh
# General formats need MPC and FLINT: mingw-w64-ucrt-x86_64-mpc and -flint in MSYS2.
g++ -O2 -std=c++23 general.cpp -lflint -lmpc -lmpfr -lgmp -lmpdec -o general.exe
python test_formats.py ./general.exe --accuracy
```

## New in 2.1

* Every width through 1024 bits, described above.
* Decimal functions with a huge or tiny result, such as sinh of decimal32 1e7,
  return at once. They could previously run without a practical time limit.
* Invalid numeric text raises ValueError in every Python format. Decimal types
  previously returned NaN. Underscores and hexadecimal literals are rejected.
* pow follows IEEE 754-2019, 9.2.1, for x^0, 1^y, (−1)^±inf and powers of −0 and −inf.
* C++ midpoint, and atan2 in the binary formats, round once.

[Worker and database benchmarks](PROBES.md) distinguish local measurements
from SQL Server and Oracle execution. The server scripts await live validation.

## Changes in 2.0

See [SQL installation and examples](DATABASES.md) for SQLite, PostgreSQL,
MySQL, SQL Server and Oracle. See [word operations](ROUTINES.md#interchange-words)
for the breaking change to bit operators. For example, binary16('1.25') XOR
0x8000 yields binary16('−1.25') with word bd00.

## Quick start in Python

Use Python 3.12 or newer. Run these commands in the source directory.

```sh
python -m pip install -r requirements.txt
python verify.py
python test_formats.py
```

Pass strings to preserve the original decimal input. A Python float has
already been rounded. Convert between formats explicitly with the target constructor.

```python
import fpa as f
from fractions import Fraction
for T in f.formats:
    a, b, c = map(T, ["0.1", "0.2", "0.3"])
    print(T.__name__, a+b-c, sum([a]*10)-1, f.fsum([a]*10)-1)

x = f.binary128(Fraction(1, 3))
print(x.fraction(), f.sqrt(x), f.sin(f.constant(type(x), "pi")))
T = f.decimal64
m = f.Matrix(T, [[1, 2]])
m @= f.Matrix(T, [[3], [4]])
print(m.rows[0][0])  # 11
print(f.describe(f.sample(T, 12, 42, "gauss", 0, 1)))
print(f.regression([T(1), T(2)], [T(3), T(5)]))  # slope, intercept
```

Use +, -, *, /, //, %, ** and their augmented forms. Scalar augmented
assignment rebinds the variable. Matrix multiplication rounds every product
and addition. Use abs, round, min, max, sum, divmod and pow directly.
Three-argument pow requires integral operands. Bit operators act on IEEE words.
Use f.sqrt, f.frexp, f.remainder, f.hypot and other fpa functions in place
of math calls that would convert to float. f.constant(T, name) accepts pi,
e, tau, ln2, ln10, sqrt2, sqrt3, phi, egamma, inf and nan.
Use f.Complex(T, 3, 4) and f.cmath.sqrt for typed complex arithmetic.
Native f.pi, f.e and f.tau remain binary64. The sample generator uses seeded
integer bits and extended-precision transformations. Sample variance
requires two values. The regression model requires a nonconstant predictor.

## Quick start in C++23

Install a C++23 compiler with mdspan support for the standard library example,
plus GMP, MPFR and libmpdec development headers and libraries. In an MSYS2
UCRT64 shell the packages are mingw-w64-ucrt-x86_64-gcc,
mingw-w64-ucrt-x86_64-gmp, mingw-w64-ucrt-x86_64-mpfr and
mingw-w64-ucrt-x86_64-mpdecimal. Run from the repository root.

```sh
g++ -std=c++23 check.cpp -lmpfr -lgmp -lmpdec -o check.exe
g++ -std=c++23 standard.cpp -lmpfr -lgmp -lmpdec -o standard.exe
./check.exe
./standard.exe
python verify.py ./check.exe
```

Keep assertions enabled. The last command compares the three printed values
per format after parsing each field in its target type. The columns are
the addition residual, the ten-term sum error and the least positive subnormal.
The standard example exits silently on success.

```cpp
#include "fpa.hpp"
#include <iostream>
int main() {
    using T = fpa::binary128;
    T a("0.1"), b("0.2"), c("0.3");
    std::cout << a+b-c << '\n' << fma(a,b,c) << '\n';
    auto [q,r] = divmod(T(-7), T(2));
    std::cout << q << ' ' << r << '\n';
}
```

Use unqualified math calls for argument-dependent lookup. Use pow, floor_div
and fpa::matmul for exponentiation, floor division and matrix products.
See check.cpp for numerical examples and standard.cpp for reductions, scans,
mdspan, bit operations, constants, complex functions and integer division.
The custom types allocate storage at runtime. Only applicable native operations
are constexpr. Use the default C numeric locale for text conversion.

## Accuracy and scope

Binary operations use MPFR with subnormal handling and nearest-even rounding.
Python uses gmpy2. Decimal operations use Python decimal or libmpdec.
Core operations support signed zero, infinities and quiet NaNs. The library
preserves raw NaN payloads during word manipulation. Arithmetic can change
them. The public API omits flags and some IEEE rounding directions. It is not a conformance suite.
Use a thread-local build of MPFR if other threads also change exponent bounds.

Decimal transcendental functions without a native backend use an intermediate
MPFR approximation. The unary fallback starts at 512 bits and adds four bits per positive
adjusted decimal exponent for large arguments. Large arguments and cancellation can
amplify error. Composite functions and polynomial recurrences can round
more than once. No universal correct-rounding claim applies to these paths.
The optional extended.hpp adds FLINT real-order Bessel routines,
MPC complex functions, typed constants and checked integer adapters. Python floor division and modulo require finite inputs and a nonzero
divisor. Prefer sequential accumulation for reproducible ordering.

## Reproduction

verify.py checks every binary16 conversion pattern using Python struct,
classifying NaNs without comparing their payloads. The finite arithmetic
test uses seed 754, 250 pairs for each format and four operations. It compares
stored operands with Fraction arithmetic independently rounded on a normal
grid. It also checks selected boundary and mathematical cases. For the extended tests install MPC and FLINT development packages plus
python-flint 0.9.0. The core checks above do not require them.

```sh
python -m pip install python-flint==0.9.0
g++ -std=c++23 audit.cpp -lflint -lmpc -lmpfr -lgmp -lmpdec -o audit.exe
python accuracy.py ./audit.exe --csv results.csv
```

The extended audit compares constants, real functions and complex components
against Arb enclosures. See [ROUTINES.md](ROUTINES.md) for the 90-place check,
Windows memory and timing measurements, and limitations.

References: [IEEE 754-2019](https://standards.ieee.org/ieee/754/6210/),
[MPFR](https://www.mpfr.org/), [libmpdec](https://www.bytereef.org/mpdecimal/),
[gmpy2](https://gmpy2.readthedocs.io/), [Python decimal](https://docs.python.org/3/library/decimal.html).

The MIT licence covers the project source. Dependencies retain their own licences.
