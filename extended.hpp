#pragma once
#include "fpa.hpp"
#include <bit>
#include <cinttypes>
#include <flint/arb.h>
#include <flint/arb_hypgeom.h>
#include <mpc.h>
#include <numeric>

namespace fpa {
// Each constant is evaluated at 512 bits before conversion to T.
template <class T> struct numbers {
  static T evaluate(char k) {
    detail::range scope(-2000000, 2000000);
    detail::real x(512);
    constexpr auto r = MPFR_RNDN;
    switch (k) {
    case 'u':
      mpfr_const_pi(x.v, r);
      mpfr_mul_2ui(x.v, x.v, 1, r);
      break;
    case 'p':
      mpfr_const_pi(x.v, r);
      break;
    case 'e':
      mpfr_set_ui(x.v, 1, r);
      mpfr_exp(x.v, x.v, r);
      break;
    case 'l':
      mpfr_const_log2(x.v, r);
      break;
    case 't':
      mpfr_set_ui(x.v, 10, r);
      mpfr_log(x.v, x.v, r);
      break;
    case '2':
      mpfr_sqrt_ui(x.v, 2, r);
      break;
    case '3':
      mpfr_sqrt_ui(x.v, 3, r);
      break;
    case 'f':
      mpfr_sqrt_ui(x.v, 5, r);
      mpfr_add_ui(x.v, x.v, 1, r);
      mpfr_div_2ui(x.v, x.v, 1, r);
      break;
    default:
      mpfr_const_euler(x.v, r);
    }
    return T::narrow(x.v);
  }
  inline static const T pi = evaluate('p'), tau = evaluate('u'),
                        e = evaluate('e'), ln2 = evaluate('l'),
                        ln10 = evaluate('t'), sqrt2 = evaluate('2'),
                        sqrt3 = evaluate('3'), phi = evaluate('f'),
                        egamma = evaluate('g');
};

namespace detail {
struct mpc_value {
  mpc_t z;
  explicit mpc_value(int bits) { mpc_init2(z, bits); }
  ~mpc_value() { mpc_clear(z); }
  mpc_value(const mpc_value &) = delete;
  mpc_value &operator=(const mpc_value &) = delete;
};
struct ball {
  arb_t x;
  ball() { arb_init(x); }
  ~ball() { arb_clear(x); }
  ball(const ball &) = delete;
  ball &operator=(const ball &) = delete;
  template <class T> void load(const T &a, int bits) {
    if constexpr (T::radix == 2) {
      real t(bits);
      a.wide(t.v);
      arf_set_mpfr(arb_midref(x), t.v);
    } else if (arb_set_str(x, a.str().c_str(), bits))
      throw std::domain_error("decimal input");
  }
};
template <class T, class F> T bessel(const T &nu, const T &x, F fn) {
  if (!nu.isfinite() || !x.isfinite())
    return T("nan");
  range scope(-2000000, 2000000);
  // Accept a Bessel result only if both enclosure endpoints agree in T.
  for (int k = 1; k <= 8; k *= 2) {
    int bits = k * std::max(nu.guard_bits(), x.guard_bits());
    ball u, v, w;
    u.load(nu, bits);
    v.load(x, bits);
    fn(w.x, u.x, v.x, bits);
    if (!arb_is_finite(w.x))
      continue;
    real lo(bits), hi(bits);
    arb_get_interval_mpfr(lo.v, hi.v, w.x);
    auto a = T::narrow(lo.v), b = T::narrow(hi.v);
    if (a == b)
      return a;
  }
  throw std::domain_error("Bessel domain or unresolved rounding");
}
} // namespace detail
template <class T>
T cyl_bessel_j(const std::type_identity_t<T> &nu, const T &x) {

  return detail::bessel(nu, x, arb_hypgeom_bessel_j);
}
template <class T>
T cyl_neumann(const std::type_identity_t<T> &nu, const T &x) {
  if (x == 0 && nu >= 0)
    return T("-inf");
  return detail::bessel(nu, x, arb_hypgeom_bessel_y);
}
template <class T>
T cyl_bessel_i(const std::type_identity_t<T> &nu, const T &x) {

  return detail::bessel(nu, x, arb_hypgeom_bessel_i);
}
template <class T>
T cyl_bessel_k(const std::type_identity_t<T> &nu, const T &x) {
  if (x == 0 && nu >= 0)
    return T("inf");
  return detail::bessel(nu, x, arb_hypgeom_bessel_k);
}

// MPC intermediates, with each output component rounded to T.
template <class T> struct complex {
  T re, im;
  complex(T a = T(0), T b = T(0)) : re(a), im(b) {}
  T real() const { return re; }
  T imag() const { return im; }
  int bits() const { return std::max(re.guard_bits(), im.guard_bits()); }
  void load(mpc_ptr z) const {
    re.wide(mpc_realref(z));
    im.wide(mpc_imagref(z));
  }
  static complex read(mpc_srcptr z) {
    return {T::narrow(mpc_realref(z)), T::narrow(mpc_imagref(z))};
  }
  template <class F> complex unary(F f) const {
    detail::range scope(-2000000, 2000000);
    detail::mpc_value a(bits()), z(bits());
    load(a.z);
    f(z.z, a.z, MPC_RNDNN);
    return read(z.z);
  }
  template <class F> complex binary(const complex &b, F f) const {
    detail::range scope(-2000000, 2000000);
    int p = std::max(bits(), b.bits());
    detail::mpc_value u(p), v(p), z(p);
    load(u.z);
    b.load(v.z);
    f(z.z, u.z, v.z, MPC_RNDNN);
    return read(z.z);
  }
  template <class F> T scalar(F f) const {
    detail::range scope(-2000000, 2000000);
    detail::mpc_value a(bits());
    detail::real r(bits());
    load(a.z);
    f(r.v, a.z, MPFR_RNDN);
    return T::narrow(r.v);
  }
  bool operator==(const complex &) const = default;
  complex operator-() const { return {-re, -im}; }
  complex operator+() const { return *this; }
  friend complex operator+(const complex &a, const complex &b) {
    return a.binary(b, mpc_add);
  }
  complex &operator+=(const complex &b) { return *this = *this + b; }
  friend complex operator-(const complex &a, const complex &b) {
    return a.binary(b, mpc_sub);
  }
  complex &operator-=(const complex &b) { return *this = *this - b; }
  friend complex operator*(const complex &a, const complex &b) {
    return a.binary(b, mpc_mul);
  }
  complex &operator*=(const complex &b) { return *this = *this * b; }
  friend complex operator/(const complex &a, const complex &b) {
    return a.binary(b, mpc_div);
  }
  complex &operator/=(const complex &b) { return *this = *this / b; }
  friend T real(const complex &a) { return a.re; }
  friend T imag(const complex &a) { return a.im; }
  friend complex pow(const complex &a, const complex &b) {
    return a.binary(b, mpc_pow);
  }
  friend T abs(const complex &a) { return a.scalar(mpc_abs); }
  friend T arg(const complex &a) { return a.scalar(mpc_arg); }
  friend T norm(const complex &a) { return a.scalar(mpc_norm); }
  friend complex conj(const complex &a) { return a.unary(mpc_conj); }
  friend complex proj(const complex &a) { return a.unary(mpc_proj); }
  friend complex sin(const complex &a) { return a.unary(mpc_sin); }
  friend complex cos(const complex &a) { return a.unary(mpc_cos); }
  friend complex exp(const complex &a) { return a.unary(mpc_exp); }
  friend complex log(const complex &a) { return a.unary(mpc_log); }
  friend complex sqrt(const complex &a) { return a.unary(mpc_sqrt); }
  friend complex tan(const complex &a) { return a.unary(mpc_tan); }
  friend complex asin(const complex &a) { return a.unary(mpc_asin); }
  friend complex acos(const complex &a) { return a.unary(mpc_acos); }
  friend complex atan(const complex &a) { return a.unary(mpc_atan); }
  friend complex sinh(const complex &a) { return a.unary(mpc_sinh); }
  friend complex cosh(const complex &a) { return a.unary(mpc_cosh); }
  friend complex tanh(const complex &a) { return a.unary(mpc_tanh); }
  friend complex asinh(const complex &a) { return a.unary(mpc_asinh); }
  friend complex acosh(const complex &a) { return a.unary(mpc_acosh); }
  friend complex atanh(const complex &a) { return a.unary(mpc_atanh); }
  friend complex log10(const complex &a) { return a.unary(mpc_log10); }
};
template <class T> complex<T> polar(const T &r, const T &theta) {
  detail::range scope(-2000000, 2000000);
  auto p = std::max(r.guard_bits(), theta.guard_bits());
  detail::real a(p), b(p), x(p), y(p);
  r.wide(a.v);
  theta.wide(b.v);
  mpfr_sin_cos(y.v, x.v, b.v, MPFR_RNDN);
  mpfr_mul(x.v, x.v, a.v, MPFR_RNDN);
  mpfr_mul(y.v, y.v, a.v, MPFR_RNDN);
  return {T::narrow(x.v), T::narrow(y.v)};
}

// C++ integer algorithms operate on checked integral values, never object
// bytes.
template <class T> struct integers {
  using U = std::uint64_t;
  static U word(const T &a) {
    auto v = a.integer();
    if (v < 0)
      throw std::domain_error("unsigned input required");
    return static_cast<U>(v);
  }
  static U magnitude(const T &a) {
    auto n = a.integer();
    return n < 0 ? U(0) - U(n) : U(n);
  }
  static U gcd(const T &a, const T &b) {
    return std::gcd(magnitude(a), magnitude(b));
  }
  static U lcm(const T &a, const T &b) {
    U x = magnitude(a), y = magnitude(b);
    if (!x || !y)
      return 0;
    if (x / std::gcd(x, y) > std::numeric_limits<U>::max() / y)
      throw std::overflow_error("lcm");
    return std::lcm(x, y);
  }
  template <class I> static auto split(const T &a, const T &b, auto fn) {
    auto x = a.integer(), y = b.integer();
    if (!std::in_range<I>(x) || !std::in_range<I>(y) || y == 0 ||
        (x == std::numeric_limits<I>::min() && y == -1))
      throw std::domain_error("integer division");
    return fn(static_cast<I>(x), static_cast<I>(y));
  }
  static auto div(const T &a, const T &b) {
    return split<int>(a, b, [](auto x, auto y) { return std::div(x, y); });
  }
  static auto ldiv(const T &a, const T &b) {
    return split<long>(a, b, [](auto x, auto y) { return std::ldiv(x, y); });
  }
  static auto lldiv(const T &a, const T &b) {
    return split<long long>(a, b,
                            [](auto x, auto y) { return std::lldiv(x, y); });
  }
  static auto imaxdiv(const T &a, const T &b) {
    return split<std::intmax_t>(
        a, b, [](auto x, auto y) { return std::imaxdiv(x, y); });
  }
  static auto popcount(const T &a) { return std::popcount(word(a)); }
  static auto countl_zero(const T &a) { return std::countl_zero(word(a)); }
  static auto countr_zero(const T &a) { return std::countr_zero(word(a)); }
  static auto countl_one(const T &a) { return std::countl_one(word(a)); }
  static auto countr_one(const T &a) { return std::countr_one(word(a)); }
  static auto has_single_bit(const T &a) {
    return std::has_single_bit(word(a));
  }
  static auto bit_ceil(const T &a) { return std::bit_ceil(word(a)); }
  static auto bit_floor(const T &a) { return std::bit_floor(word(a)); }
  static auto bit_width(const T &a) { return std::bit_width(word(a)); }
  static auto byteswap(const T &a) { return std::byteswap(word(a)); }
  static U rotl(const T &a, int n) { return std::rotl(word(a), n); }
  static U rotr(const T &a, int n) { return std::rotr(word(a), n); }
  template <class V> static V bit_cast(const T &a) {
    return std::bit_cast<V>(word(a));
  }
};
} // namespace fpa
