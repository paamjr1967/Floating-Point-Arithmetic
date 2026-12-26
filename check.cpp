#include "fpa.hpp"
#include <cassert>
#include <iostream>
using namespace fpa;

template <class T> void test(const char *name) {
  T a("0.1"), b("0.2"), c("0.3"), s = 0;
  for (int i = 0; i < 10; ++i)
    s += a;
  T base = T::radix;
  T h = pow(base, T(1 - T::precision)) / 2;
  assert(1 + h == 1 && (1 + 3 * h) == (1 + 4 * h));
  T tiny = pow(base, T(T::emin - T::precision + 1));
  assert(tiny > 0 && tiny / 2 == 0);
  assert((pow(base, T(T::emax)) * base).isinf());
  assert((T(0) / 0).isnan() && (T(1) / 0).isinf());
  assert(sqrt(T(4)) == 2 && sin(T(0)) == 0);
  assert(floor_div(T(-7), 2) == -4 && T(-7) % 2 == 1);
  assert((T(7).integer() & 3) == 3 && (T(3).integer() << 2) == 12);
  assert((~~a).bits() == a.bits() && T::from_hex(a.hex()) == a);
  assert(matmul<T>({{1, 2}}, {{3}, {4}})[0][0] == 11);
  assert(T(a.str()) == a);
  T x("2.5"), y = 2, z = 3;
  assert(+x == x && y++ == 2 && --y == 2 && ++y == 3 && y-- == 3);
  assert(floor(x) == 2 && ceil(x) == 3 && trunc(x) == 2 && round(x) == 3);
  assert(lround(x) == 3 && llround(x) == 3 && lrint(x) == 2 && llrint(x) == 2);
  assert(nextafter(T(0), T(1)) == tiny && nexttoward(tiny, T(0)) == 0);
  assert(fpclassify(tiny) == FP_SUBNORMAL && !isnormal(tiny) && isnormal(x));
  assert(isfinite(x) && !isnan(x) && !isinf(x) && signbit(-x));
  assert(fma(x, y, z) == 8 && fmin(x, y) == 2 && fmax(x, y) == x &&
         fdim(x, y) == T("0.5"));
  int n = 0;
  assert(remquo(T(7), y, &n) == -1 && n == 4);
  auto m = frexp(x, &n);
  assert(n == 2 && ldexp(m, n) == x && scalbn(T(1), 1) == base);
  assert(logb(base) == 1 && ilogb(base) == 1 && modf(x, &m) == T("0.5") &&
         m == 2);
  assert(hypot(z, T(4)) == 5 && hypot(z, T(4), T(12)) == 13 &&
         atan2(T(0), y) == 0);
  assert(lerp(y, z, T("0.5")) == x && midpoint(y, z) == x);
  assert(legendre(2, T(1)) == 1 && hermite(2, T(1)) == 2 &&
         laguerre(1, T(1)) == 0);
  assert(cyl_bessel_j(0, T(0)) == 1 && tgamma(z) == 2 && lgamma(y) == 0);
  assert(beta(T(1), T(1)) == 1 && riemann_zeta(y) > 1 && exp2(y) == 4);

  std::cout << name << " " << (a + b - c) << " " << s - 1 << " " << tiny
            << "\n";
}
int main() {
  test<binary16>("binary16");
  test<binary32>("binary32");
  test<binary64>("binary64");
  test<binary128>("binary128");
  test<binary256>("binary256");
  test<decimal32>("decimal32");
  test<decimal64>("decimal64");
  test<decimal128>("decimal128");
}
