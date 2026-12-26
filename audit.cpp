// Numerical audit producer. Keep assertions enabled.
#ifdef NDEBUG
#error "Build the audit with assertions enabled"
#endif
#include "extended.hpp"
#include <array>
#include <cassert>
#include <iostream>
#include <mdspan>
#include <string>
#include <type_traits>

template <class T> void run(const char *name) {
  using I = fpa::integers<T>;
  using C = fpa::complex<T>;
  using K = fpa::numbers<T>;
  T x = 7, y = 2;
  assert(x + y == 9 && x - y == 5 && x * y == 14 && x / y == T("3.5") &&
         x % y == 1);
  assert(x != y && x > y && x >= y && y < x && y <= x && (x <=> y) > 0);
  assert((x <=> T("nan")) == std::partial_ordering::unordered);
  T u = 7;
  u += y;
  u -= y;
  u *= y;
  u /= y;
  u %= y;
  assert(u == 1);
  assert((x & y).bits() == (x.bits() & y.bits()) &&
         (x | y).bits() == (x.bits() | y.bits()));
  assert((x ^ y).bits() == (x.bits() ^ y.bits()) && (~x).bits() == ~x.bits());
  assert((x << 1).bits() == (x.bits() << 1) &&
         (x >> 1).bits() == (x.bits() >> 1));
  assert(I::gcd(6, 8) == 2 && I::lcm(6, 8) == 24 && I::div(x, y).quot == 3 &&
         I::ldiv(x, y).rem == 1 && I::lldiv(x, y).quot == 3 &&
         I::imaxdiv(x, y).rem == 1);
  assert(I::countl_zero(x) == 61 && I::countr_zero(x) == 0 &&
         I::countl_one(x) == 0 && I::countr_one(x) == 3);
  assert(I::popcount(x) == 3 && I::has_single_bit(y) && I::bit_ceil(x) == 8 &&
         I::bit_floor(x) == 4 && I::bit_width(x) == 3);
  assert(I::rotl(x, 1) == 14 && I::rotr(y, 1) == 1 &&
         I::byteswap(1) == (std::uint64_t(1) << 56));
  assert(I::template bit_cast<std::int64_t>(x) == 7);
  std::array<T, 4> v{}, s{};
  std::iota(v.begin(), v.end(), T(1));
  auto a = v.begin(), b = v.end();
  assert(std::accumulate(a, b, T(0)) == 10 && std::reduce(a, b, T(0)) == 10);
  assert(std::inner_product(a, b, a, T(0)) == 30 &&
         std::transform_reduce(a, b, a, T(0)) == 30);
  std::partial_sum(a, b, s.begin());
  assert(s.back() == 10);
  std::inclusive_scan(a, b, s.begin());
  assert(s.back() == 10);
  std::exclusive_scan(a, b, s.begin(), T(0));
  assert(s.back() == 6);
  std::adjacent_difference(a, b, s.begin());
  assert(s.back() == 1);
  std::mdspan view(v.data(), 2, 2);
  assert((view[1, 0] == 3));
  C z(3, 4);
  assert(real(z) == 3 && imag(z) == 4 && abs(z) == 5 && arg(C(1)) == 0 &&
         norm(z) == 25);
  assert(proj(z) == z && conj(z) * z == C(25) && z / z == C(1) &&
         pow(z, C(2)) == C(-7, 24));
  assert(fpa::polar(T(1), T(0)) == C(1));
  auto t = z;
  t += z;
  t -= z;
  t *= C(2);
  t /= C(2);
  assert(t == z);
  assert(fabs(-x) == 7 && signbit(copysign(x, T("-0"))));
  assert(pow(T(2), T(3)) == 8 && nearbyint(T("2.5")) == 2 &&
         rint(T("3.5")) == 4);
  assert((T("1.25")).fixed(4) == "1.2500");
  if constexpr (T::radix == 10) {
    assert(fmod(T("0.3"), T("0.1")) == 0 && remainder(T("0.3"), T("0.1")) == 0);
    assert(fmod(T("1e80"), T(3)) == 1);
    int q;
    assert(remquo(T("0.35"), T("0.1"), &q) == T("-0.05") && q == 4);
  }
  auto constant = [&](const char *id, const T &val) {
    std::cout << name << " constant " << id << " " << val << " "
              << val.fixed(90) << "\n";
  };
  constant("pi", K::pi);
  constant("e", K::e);
  constant("tau", K::tau);
  constant("ln2", K::ln2);
  constant("ln10", K::ln10);
  constant("sqrt2", K::sqrt2);
  constant("sqrt3", K::sqrt3);
  constant("phi", K::phi);
  constant("egamma", K::egamma);
  for (std::string input :
       {"0.01", "0.1", "0.3", "0.5", "0.9", "1.25", "2.5", "3.75", "5.125"}) {
    T x(input);
    auto emit = [&](std::string id, T result) {
      std::cout << name << " " << id << " " << input << " " << result << "\n";
    };
    emit("sqrt", sqrt(x));
    emit("cbrt", cbrt(x));
    emit("exp", exp(x));
    emit("exp2", exp2(x));
    emit("expm1", expm1(x));
    emit("log", log(x));
    emit("log10", log10(x));
    emit("log2", log2(x));
    emit("log1p", log1p(x));
    emit("sin", sin(x));
    emit("cos", cos(x));
    emit("tan", tan(x));
    if (x < 1)
      emit("asin", asin(x));
    if (x < 1)
      emit("acos", acos(x));
    emit("atan", atan(x));
    emit("sinh", sinh(x));
    emit("cosh", cosh(x));
    emit("tanh", tanh(x));
    emit("asinh", asinh(x));
    if (x > 1)
      emit("acosh", acosh(x));
    if (x < 1)
      emit("atanh", atanh(x));
    emit("erf", erf(x));
    emit("erfc", erfc(x));
    emit("tgamma", tgamma(x));
    emit("lgamma", lgamma(x));
    emit("riemann_zeta", riemann_zeta(x));
    emit("pow", pow(x, T("1.25")));
    emit("atan2", atan2(x, T("0.75")));
    emit("hypot", hypot(x, T("0.75")));
    emit("beta", beta(x, T("1.25")));
    emit("legendre", legendre(3, x));
    emit("laguerre", laguerre(3, x));
    emit("hermite", hermite(3, x));
    emit("bessel_j", cyl_bessel_j(1, x));
    emit("bessel_y", cyl_neumann(1, x));
    emit("bessel_i", fpa::cyl_bessel_i(1, x));
    emit("bessel_k", fpa::cyl_bessel_k(1, x));
    emit("bessel_j_half", fpa::cyl_bessel_j(T("0.5"), x));
    emit("bessel_y_half", fpa::cyl_neumann(T("0.5"), x));
    C w(x, T("0.25"));
    auto pair = [&](std::string id, C r) {
      emit("c_" + id + "_re", r.re);
      emit("c_" + id + "_im", r.im);
    };
    pair("sin", sin(w));
    pair("cos", cos(w));
    pair("tan", tan(w));
    pair("asin", asin(w));
    pair("acos", acos(w));
    pair("atan", atan(w));
    pair("sinh", sinh(w));
    pair("cosh", cosh(w));
    pair("tanh", tanh(w));
    pair("asinh", asinh(w));
    pair("acosh", acosh(w));
    pair("atanh", atanh(w));
    pair("exp", exp(w));
    pair("log", log(w));
    pair("log10", log10(w));
    pair("sqrt", sqrt(w));
    pair("pow", pow(w, C(T("1.25"))));
  }
  if constexpr (T::radix == 10) {
    auto input = T::width == 32   ? "1.234567e96"
                 : T::width == 64 ? "1e380"
                                  : "1e6100";
    std::cout << name << " sin " << input << " " << sin(T(input)) << "\n";
  }
}
int main() {
  run<fpa::binary16>("binary16");
  run<fpa::binary32>("binary32");
  run<fpa::binary64>("binary64");
  run<fpa::binary128>("binary128");
  run<fpa::binary256>("binary256");
  run<fpa::decimal32>("decimal32");
  run<fpa::decimal64>("decimal64");
  run<fpa::decimal128>("decimal128");
}
