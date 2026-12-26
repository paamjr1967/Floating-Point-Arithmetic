# Routine reference and validation protocol

## Numeric types

Throughout this guide T is one of binary16, binary32, binary64, binary128,
binary256, decimal32, decimal64 or decimal128. In Python import fpa as f.
In C++ include fpa.hpp and write, for example, using T = fpa::binary64.
The same interface applies to every width returned by f.binary_format(k),
f.decimal_format(k), fpa::binary<K> and fpa::decimal<K>. See README.md.
Each type exposes radix, width, precision (p in Python), emin, emax and bias.
Use strings such as T("0.1") to compare languages without a host literal conversion.
The format table in README.md gives exponent bounds. The storage is dynamic.

| Format | Significant radix digits | digits10 | max_digits10 |
|---|---:|---:|---:|
| binary16 | 11 | 3 | 5 |
| binary32 | 24 | 6 | 9 |
| binary64 | 53 | 15 | 17 |
| binary128 | 113 | 33 | 36 |
| binary256 | 237 | 71 | 73 |
| decimal32 | 7 | 7 | 7 |
| decimal64 | 16 | 16 | 16 |
| decimal128 | 34 | 34 | 34 |

For normal values within range, digits10 is the conservative count of decimal
significant digits for decimal-to-format-to-decimal recovery. max_digits10 is
sufficient to distinguish stored finite values when printing for re-entry.
Neither is a fixed number of fractional places. Leading zeros and the integer
part matter. Python format(x, ".20f") and C++ x.fixed(20) display 20 places.
Extra printed digits describe the stored approximation. Python x.fraction()
and x.to_decimal() return its exact finite rational and decimal equivalents.
Use str(x) or x.str() for round trips. Nonfinite values have no integer ratio.

## Scalar operations

The first library operand sets the result type. Each arithmetic operation
rounds to nearest with ties to even. Convert between formats explicitly.
C++ math overloads use argument-dependent lookup, so write sqrt(x).
Python calls below use the f. prefix unless marked built-in. Standard Python
math functions may force binary64 when called directly on a library value.

| Operation | Python | C++23 | Result and limits |
|---|---|---|---|
| Arithmetic | +, -, *, /, unary + and - | Same, plus prefix and postfix ++ and -- | T. Division by zero can produce signed infinity or NaN. |
| Floor division, modulo | //, %, divmod | floor_div, %, divmod | Rounded quotient and divisor-signed remainder for finite inputs with nonzero divisor. |
| Power | **, pow(x,y), pow(x,y,m) | pow(x,y) | T for real powers. Modular Python power returns an exact integer for integral arguments. |
| Compound operations | +=, -=, *=, /=, //=, %=, **=, @= | +=, -=, *=, /=, %= | Python rebinds. C++ mutates. |
| Matrix product | Matrix(T, rows) @ Matrix(T, rows) | fpa::matmul<T>(a,b) | Matching inner dimensions. Every product and addition rounds separately. |
| Comparisons | ==, !=, <, >, <=, >= | Same and <=> | NaN is unordered. |
| Bit operators | &, &#124;, ^, ~, <<, >> | Same | Operate on the W-bit word and return T. See below. |
| Magnitude and sign | abs (built-in), fabs, copysign(x,y) | abs, fabs, copysign | T. The sign includes negative zero. |
| Remainders | fmod, remainder | fmod, remainder, remquo(x,y,&q) | Truncated quotient for fmod, nearest-even for remainder. remquo also writes signed low quotient bits. |
| Rounding | ceil, floor, trunc, built-in round(x[,n]) | ceil, floor, trunc, round, lround, llround, nearbyint, rint, lrint, llrint | Python round uses ties to even. C++ round uses ties away. nearbyint and rint follow the active hardware rounding direction. Integer conversions require a fitting result. |
| Decomposition | frexp(x), modf(x), ldexp(x,n) | frexp(x,&n), modf(x,&ip), ldexp, scalbn, ilogb, logb | frexp and ldexp use base 2. scalbn, ilogb and logb use T's radix. modf gives fraction then integer in Python. |
| Neighbours and interpolation | See fraction() for exact comparisons | nextafter, nexttoward, midpoint, lerp(a,b,t) | Both directional operands use T. Interpolate with 0 ≤ t ≤ 1. |
| Fused and extrema | min, max (built-in) | fma(x,y,z), fmin, fmax, fdim | fma rounds once. fdim returns the positive difference or zero. |
| Predicates | isfinite, isinf, isnan, isclose | isfinite, isinf, isnan, fpclassify, isnormal, signbit | Python isclose tests the larger of the absolute and relative tolerances. |

## Interchange words

Version 2 changes &, |, ^, ~, << and >> to operate on the encoding.
Use same-format operands or an integral mask. For the previous numeric
semantics convert integral operands explicitly with operator.index(x) in
Python or x.integer() in C++ before combining them. For a wide C++ mask
use T::from_hex with exactly W/4 hex digits. The top bit is the sign.
Shifts insert zeros and discard outgoing bits. A negative shift is invalid.
A shift by W or more returns the all-zero word.

|Member|Contract|
|---|---|
|bits(), from_bits(word)|Read or construct a W-bit unsigned integer in Python or std::bitset<W> in C++.|
|hex(), from_hex(text)|Fixed-width hexadecimal, most significant digit first, without 0x.|
|to_bytes(), from_bytes(data)|Python big-endian serialization in W/8 bytes by default.|
|rotl(n), rotr(n)|Circular shift modulo W.|
|byteswap(), popcount()|Reverse the byte order or return the count of one bits.|

The decimal layout uses binary integer decimal (BID). The exponent biases
are 101, 398 and 6176, and emax + p − 2 for a general width. The two steering bits select the coefficient layout.
A raw word retains signed zeros, signaling or quiet NaN fields and even
noncanonical encodings. Numerical arithmetic can replace the original word.
Use word equality to test a payload. Floating-point equality treats +0 and
−0 as equal and NaNs as unordered. Densely packed decimal is unsupported.

```python
from fpa import binary16
x = binary16("1.25")
assert x.hex() == "3d00" and (x ^ 0x8000).hex() == "bd00"
```

```cpp
using T = fpa::binary16;
auto x = T("1.25");
auto flipped = x ^ 0x8000;
assert(flipped.hex() == "bd00");
```

```sh
g++ -O2 -std=c++23 words.cpp -lmpfr -lgmp -lmpdec -o words.exe
gcc -std=gnu23 vectors.c -o vectors.exe
python test_words.py ./words.exe ./vectors.exe
```

The optional last argument checks 15 GCC BID fixtures. The word test uses
integer masks as its reference for 72,802 word pairs, including every
binary16 pattern as the first operand. See [SQL access](DATABASES.md)
for database storage and operations.

## Real functions

The following calls return T. Real-domain violations normally yield NaN.
Use the complex interface for nonreal results. Poles may return infinity.
The same names apply in both languages unless indicated.

- sqrt(x) accepts x ≥ 0. cbrt(x) accepts negative values. hypot computes a
  Euclidean norm, with two or three arguments in C++ and variable length in Python.
- exp, expm1, log, log2, log10 and log1p use natural or indicated bases.
  Use log1p for x near zero with x > −1 and expm1 for small exponents.
  C++ adds exp2. Python log(x,base) also accepts a positive base other than one.
- sin, cos, tan, asin, acos, atan and atan2(y,x) use radians.
  asin and acos require inputs in [−1,1]. Python degrees and radians convert units.
- sinh, cosh, tanh, asinh, acosh and atanh use real arguments.
  acosh requires x ≥ 1 and atanh requires |x| < 1 for finite results.
- erf and erfc return the error function and its complement. Python gamma and
  C++ tgamma have poles at nonpositive integers. lgamma gives log of absolute gamma.
- C++ beta(x,y) supports positive arguments. riemann_zeta(x) has a pole at 1.
  legendre(n,x), hermite(n,x) and laguerre(n,x) use three-term recurrences,
  with nonnegative integer degree up to 1,000,000. Large degrees can be ill-conditioned.
- Unqualified C++ cyl_bessel_j(n,x) and cyl_neumann(n,x) use MPFR for integer
  orders. Include extended.hpp for fpa::cyl_bessel_j, fpa::cyl_neumann,
  fpa::cyl_bessel_i and fpa::cyl_bessel_k with order of type T and positive x.
  The FLINT path raises domain_error for unresolved rounding or an invalid domain.

## Complex arithmetic and constants

Python f.Complex(T,re,im) and C++ fpa::complex<T>(re,im) hold two T components.
C++ requires extended.hpp, MPC and FLINT. Both support +, -, *, / and powers.
Python uses **, abs(z), z.real, z.imag and z.conjugate(). C++ supplies pow,
real, imag, abs, arg, norm, conj, proj and fpa::polar(radius,angle).
Python f.cmath.phase, polar and rect convert coordinates. f.cmath.isfinite,
isinf, isnan and isclose classify or compare complex values. Use f.cmath.sqrt,
exp, log, log10, sin, cos, tan, asin, acos, atan, sinh, cosh, tanh, asinh,
acosh and atanh on typed arguments. C++ uses the same unqualified functions.
Native Python complex inputs still use standard cmath precision.

```python
import fpa as f
T = f.binary256
z = f.Complex(T, "0.1", "0.25")
print(f.cmath.exp(z), format(f.constant(T, "pi"), ".72f"))
```

```cpp
#include "extended.hpp"
#include <iostream>
int main() {
    using T = fpa::decimal128;
    fpa::complex<T> z(T("0.1"), T("0.25"));
    std::cout << real(exp(z)) << '\n' << fpa::numbers<T>::pi.fixed(33) << '\n';
}
```

Use f.constant(T,name) or fpa::numbers<T>::name for pi, e, tau, ln2, ln10,
sqrt2, sqrt3, phi (golden ratio) and egamma (Euler–Mascheroni constant).
Construct T("inf") and T("nan") for special values. These have no decimal places.

## Python collections and distributions

- Built-in sum adds in order. f.fsum accumulates exact finite ratios and rounds
  once. f.prod multiplies in order. f.dist accepts two equal-length vectors.
- factorial, comb, perm, gcd and lcm consume integral values via __index__ and
  return Python integers. For exact inputs use f.Fraction or f.Decimal.
- mean, median, mode, variance and stdev accept a nonempty homogeneous sample.
  Variance and deviation use n−1 and require two observations. mode takes the
  first tied value. describe returns all five. regression(xs,ys) returns slope
  and intercept for paired observations with a nonconstant predictor.
- sample(T,n,seed,distribution,*args) returns n target values. Supported names
  are random, uniform(a,b), gauss(mu,sigma), normalvariate(mu,sigma),
  expovariate(rate), betavariate(alpha,beta) and triangular(a,b[,mode]).
  Use positive beta shapes and a nonzero exponential rate. Generation uses
  seeded pseudorandom bits, Box–Muller normal variates and gamma rejection
  sampling for beta variates. The seed reproduces this implementation's
  sequence. The test checks range and repeatability, not distribution quality.

## C++ standard library integration

audit.cpp instantiates std::accumulate, reduce, inner_product, transform_reduce,
partial_sum, inclusive_scan, exclusive_scan, adjacent_difference, iota and
std::mdspan with all eight T. Unordered reductions may change the last digits.
mdspan borrows memory and must not outlive its storage.

Use I = fpa::integers<T> via a C++ using declaration. I::gcd and I::lcm use
magnitudes. I::div, ldiv, lldiv and imaxdiv return standard quotient/remainder
structures with truncation toward zero. Operands must fit the selected signed
integer domain. Zero divisors and overflowing signed division are rejected.
For integral values from 0 through INT64_MAX, I::word returns a uint64_t.
Use I::popcount, countl_zero, countr_zero, countl_one, countr_one, has_single_bit,
bit_ceil, bit_floor, bit_width, rotl, rotr, byteswap and bit_cast<V> on this
value through the corresponding wrapper. bit_cast requires a compatible
eight-byte destination. This is a conversion of an integer value. It does
not expose an IEEE interchange encoding of the dynamic object.

## Accuracy and resource measurements

Follow README.md for the build. accuracy.py rounds both endpoints of an Arb
enclosure with rational arithmetic. It rejects ambiguous intervals. The base
reference precision is 640 bits, increased by four bits per positive adjusted
decimal exponent for large inputs. Its 9,670 comparisons count complex components
separately. FLINT is shared with the real-order Bessel implementation, so those
comparisons check integration and rounding with a common algorithm.
Only the pass decision uses exact fractions. The CSV error bound is displayed
as a binary64 approximation in units of local spacing.

For each constant, the audit checks the formatted value at 90 fractional
places against exact rounding of the stored ratio. It reports the common
fractional prefix and the largest tested place count giving the same rounded
decimal as the reference. Matching at one place count does not imply matching
at every shorter count. The tests do not prove universal correct rounding.

On Windows, in an MSYS2 UCRT64 shell, run the following after installing the
core dependencies. Keep the machine idle and record the compiler and CPU.

```sh
g++ -O2 -std=c++23 bench.cpp -lmpfr -lgmp -lmpdec -lpsapi -o bench.exe
python bench.py ./bench.exe > measurements.csv
```

Each fresh worker holds 100,000 distinct numbers alternating between 0.75
and 1.25. The driver records the process working set before and after allocation
and its peak through the last kernel, in bytes. Subtract base_B from loaded_B
for the resident increment. Divide by 1,048,576 for MiB. The peak includes
the runtime and shared pages. Timings in ns per call include loop, dispatch,
assignment and allocation overhead. Each kernel uses the median of seven
2,000-call batches after one warm-up batch. Inputs are v + 0.75, v × 1.25,
sqrt(v) and sin(v). Compilation, imports and initial data construction are
excluded from the timer. Scheduling, caches and power settings affect results.

### Recorded run

Windows x64, Intel Core i5-12600HX, CPython 3.15.2, gmpy2 2.3.2 and
GCC 16.1.0 with -O2. Resident growth and peak are in MiB.
All four time columns give median microseconds per call.

|Format|Language|Growth|Peak|Add|Multiply|Square root|Sine|
|---|---|---:|---:|---:|---:|---:|---:|
|binary16|Python|16.16|39.91|1.527|1.525|1.730|2.259|
|binary16|C++|6.96|12.44|0.277|0.189|0.190|0.652|
|binary32|Python|14.86|38.63|1.542|1.560|1.743|2.384|
|binary32|C++|6.97|12.44|0.200|0.255|0.214|0.762|
|binary64|Python|14.94|38.74|1.546|1.499|1.753|2.446|
|binary64|C++|6.96|12.43|0.206|0.188|0.206|0.781|
|binary128|Python|16.24|40.01|1.535|1.523|1.783|2.739|
|binary128|C++|6.96|12.43|0.191|0.188|0.198|0.960|
|binary256|Python|16.80|40.53|1.564|1.590|1.875|3.397|
|binary256|C++|8.48|13.98|0.199|0.216|0.288|1.574|
|decimal32|Python|19.09|43.04|2.833|2.868|1.567|11.663|
|decimal32|C++|12.45|18.13|0.123|0.134|0.416|4.878|
|decimal64|Python|17.67|41.57|2.845|2.943|1.644|11.628|
|decimal64|C++|12.44|18.14|0.124|0.140|0.492|5.160|
|decimal128|Python|18.36|42.25|2.825|2.935|2.346|11.898|
|decimal128|C++|12.45|18.13|0.130|0.140|1.220|5.302|
|binary16|SQLite|1.59|26.97|8.721|8.928|6.308|6.761|
|binary32|SQLite|1.78|27.08|8.833|8.963|6.598|7.042|
|binary64|SQLite|2.28|27.63|9.976|9.912|6.832|7.671|
|binary128|SQLite|3.12|28.61|10.225|10.002|7.005|8.263|
|binary256|SQLite|4.94|30.32|10.324|10.705|7.258|8.931|
|decimal32|SQLite|1.84|27.32|11.157|11.741|7.027|20.989|
|decimal64|SQLite|2.26|27.75|11.828|11.901|7.591|21.289|
|decimal128|SQLite|3.13|28.73|11.721|12.030|9.622|22.541|

SQLite rows use bench_sql.py. Growth covers insertion of 100,000 tagged
values into an in-memory table. Timing includes query execution, Python
callbacks and retrieval. The median excludes one warm-up batch. Server
database costs were not measured.

### Decimal places in constants

Each cell gives identical fractional digits before rounding / largest matching
rounded place count. Both language implementations gave the same results.

|Format|π|e|τ|ln 2|ln 10|√2|√3|φ|γ|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|binary16|2/2|3/2|2/2|3/3|3/3|3/3|3/3|3/3|3/3|
|binary32|6/7|6/6|6/6|8/8|6/7|7/6|6/7|5/7|7/7|
|binary64|15/15|15/15|15/15|15/16|15/15|15/15|15/15|15/15|17/16|
|binary128|33/33|33/33|33/33|34/34|33/34|32/33|34/33|34/33|34/33|
|binary256|69/70|71/70|69/70|71/71|72/71|71/70|71/70|71/71|71/71|
|decimal32|5/6|5/6|6/6|6/7|7/6|5/6|5/6|5/7|6/7|
|decimal64|15/15|15/15|15/15|17/16|14/15|16/16|15/15|14/15|15/16|
|decimal128|32/33|33/33|32/33|33/34|33/33|34/33|33/33|33/33|34/34|
