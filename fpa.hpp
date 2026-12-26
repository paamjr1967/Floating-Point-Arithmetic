#pragma once
#include <cfenv>
#include <climits>
#include <cstdint>
#define MPFR_USE_INTMAX_T
#include <algorithm>
#include <cmath>
#include <compare>
#include <concepts>
#include <cstdint>
#include <limits>
#include <memory>
#include <mpdecimal.h>
#include <mpfr.h>
#include <mutex>
#include <ostream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace fpa {
namespace detail {
inline std::recursive_mutex lock;
// Restore the caller's MPFR exponent limits and sticky flags on every exit.
// The mutex serializes range changes made through this header.
struct range {
  std::lock_guard<std::recursive_mutex> guard{lock};
  mpfr_exp_t lo = mpfr_get_emin(), hi = mpfr_get_emax();
  mpfr_flags_t flags = mpfr_flags_save();
  range(int a, int b) {
    mpfr_set_emin(a);
    mpfr_set_emax(b);
  }
  ~range() {
    mpfr_set_emin(lo);
    mpfr_set_emax(hi);
    mpfr_flags_restore(flags, MPFR_FLAGS_ALL);
  }
};
struct real {
  mpfr_t v;
  explicit real(int p) { mpfr_init2(v, p); }
  real(const real &x) : real(mpfr_get_prec(x.v)) {
    mpfr_set(v, x.v, MPFR_RNDN);
  }
  ~real() { mpfr_clear(v); }
  real &operator=(const real &) = delete;
};
inline std::string print(mpfr_srcptr x, int digits) {
  char *s = nullptr;
  if (mpfr_asprintf(&s, "%.*Rg", digits, x) < 0)
    throw std::bad_alloc();
  std::string out(s);
  mpfr_free_str(s);
  return out;
}
inline void check(uint32_t status) {
  if (status & MPD_Malloc_error)
    throw std::bad_alloc();
  if (status & MPD_Conversion_syntax)
    throw std::invalid_argument("invalid decimal");
}
} // namespace detail

/** Bounded precision arithmetic. W is a format identifier in bits.
 * P counts radix digits. Min and Max are inclusive normal exponent bounds.
 * Decimal input is parsed directly. Binary operations apply gradual underflow.
 * Use str() for round trips and fixed(n) for n fractional places.
 */
template <int W, int P, int Min, int Max, int Base> class number {
  static constexpr bool bin = Base == 2;
  static constexpr auto rnd = MPFR_RNDN;
  using dec = std::unique_ptr<mpd_t, decltype(&mpd_del)>;
  using storage = std::conditional_t<bin, detail::real, dec>;
  static storage init() {
    if constexpr (bin)
      return detail::real(P);
    else {
      dec x(mpd_qnew(), mpd_del);
      if (!x)
        throw std::bad_alloc();
      return x;
    }
  }
  storage x = init();
  static mpd_context_t context() {
    mpd_context_t c{};
    mpd_ieee_context(&c, W);
    return c;
  }
  template <class F> void apply(F fn) {
    detail::range scope(Min - P + 2, Max + 1);
    int t = fn(x.v);
    mpfr_subnormalize(x.v, t, rnd);
  }
  template <class F, class D> number calc(const number &y, F f, D d) const {
    number z;
    if constexpr (bin)
      z.apply([&](auto r) { return f(r, x.v, y.x.v, rnd); });
    else {
      auto c = context();
      uint32_t s = 0;
      d(z.x.get(), x.get(), y.x.get(), &c, &s);
      detail::check(s);
    }
    return z;
  }

public:
  static constexpr int width = W, precision = P, emin = Min, emax = Max,
                       radix = Base;
  static constexpr int digits10 = bin ? (P - 1) * 30103 / 100000 : P;
  static constexpr int max_digits10 = bin ? 2 + P * 30103 / 100000 : P;
  // Retain low-order phase information when converting large decimal angles.
  int guard_bits() const {
    if constexpr (bin)
      return 512;
    else
      return 512 + (isfinite() ? 4 * std::max(0, int(mpd_adjexp(x.get()))) : 0);
  }
  std::string fixed(int places) const {
    if (places < 0 || places > 100000)
      throw std::out_of_range("decimal places");
    char *s = nullptr;
    if constexpr (bin) {
      if (mpfr_asprintf(&s, "%.*Rf", places, x.v) < 0)
        throw std::bad_alloc();
    } else {
      auto c = context();
      uint32_t status = 0;
      auto spec = "." + std::to_string(places) + "f";
      s = mpd_qformat(x.get(), spec.c_str(), &c, &status);
      detail::check(status);
      if (!s)
        throw std::invalid_argument("decimal format");
    }
    std::string out(s);
    if constexpr (bin)
      mpfr_free_str(s);
    else
      mpd_free(s);
    return out;
  }
  explicit number(const std::string &s) {
    if constexpr (bin) {
      apply([&](auto r) {
        char *end = nullptr;
        int t = mpfr_strtofr(r, s.c_str(), &end, 10, rnd);
        if (end == s.c_str() || *end)
          throw std::invalid_argument("invalid binary literal");
        return t;
      });
    } else {
      auto c = context();
      uint32_t status = 0;
      mpd_qset_string(x.get(), s.c_str(), &c, &status);
      detail::check(status);
    }
  }
  number() : number("0") {}
  template <std::integral I> number(I i) : number(std::to_string(i)) {}
  number(const number &y) {
    if constexpr (bin)
      apply([&](auto r) { return mpfr_set(r, y.x.v, rnd); });
    else {
      uint32_t s = 0;
      mpd_qcopy(x.get(), y.x.get(), &s);
      detail::check(s);
    }
  }
  number &operator=(const number &y) {
    if (this != &y) {
      number tmp(y);
      if constexpr (bin)
        mpfr_swap(x.v, tmp.x.v);
      else
        x.swap(tmp.x);
    }
    return *this;
  }
  std::string str() const {
    if constexpr (bin)
      return detail::print(x.v, 2 + P * 30103 / 100000);
    else {
      char *s = mpd_to_sci(x.get(), 1);
      if (!s)
        throw std::bad_alloc();
      std::string out(s);
      mpd_free(s);
      return out;
    }
  }
  friend std::ostream &operator<<(std::ostream &o, const number &a) {
    return o << a.str();
  }
  bool isnan() const {
    if constexpr (bin)
      return mpfr_nan_p(x.v);
    else
      return mpd_isnan(x.get());
  }
  bool isinf() const {
    if constexpr (bin)
      return mpfr_inf_p(x.v);
    else
      return mpd_isinfinite(x.get());
  }
  bool isfinite() const { return !isnan() && !isinf(); }
  std::partial_ordering operator<=>(const number &y) const {
    if (isnan() || y.isnan())
      return std::partial_ordering::unordered;
    uint32_t s = 0;
    if constexpr (bin)
      return mpfr_cmp(x.v, y.x.v) <=> 0;
    else
      return mpd_qcmp(x.get(), y.x.get(), &s) <=> 0;
  }
  bool operator==(const number &y) const { return (*this <=> y) == 0; }
  number operator+() const { return *this; }
  number &operator++() { return *this += 1; }
  number &operator--() { return *this -= 1; }
  number operator++(int) {
    auto a = *this;
    ++*this;
    return a;
  }
  number operator--(int) {
    auto a = *this;
    --*this;
    return a;
  }
  friend bool isnan(const number &a) { return a.isnan(); }
  friend bool isinf(const number &a) { return a.isinf(); }
  friend bool isfinite(const number &a) { return a.isfinite(); }
  friend bool signbit(const number &a) {
    if constexpr (bin)
      return mpfr_signbit(a.x.v);
    else
      return mpd_isnegative(a.x.get());
  }
  friend bool isnormal(const number &a) {
    if constexpr (bin)
      return a.isfinite() && a != 0 && mpfr_get_exp(a.x.v) > Min;
    else {
      auto c = context();
      return mpd_isnormal(a.x.get(), &c);
    }
  }
  friend int fpclassify(const number &a) {
    return a.isnan()     ? FP_NAN
           : a.isinf()   ? FP_INFINITE
           : a == 0      ? FP_ZERO
           : isnormal(a) ? FP_NORMAL
                         : FP_SUBNORMAL;
  }
  friend number fabs(const number &a) { return abs(a); }
  friend number copysign(const number &a, const number &b) {
    return signbit(a) == signbit(b) ? a : -a;
  }
  friend number fmax(const number &a, const number &b) {
    return a.isnan() || b > a || (a == b && signbit(a)) ? b : a;
  }
  friend number fmin(const number &a, const number &b) {
    return a.isnan() || b < a || (a == b && signbit(b)) ? b : a;
  }
  friend number fdim(const number &a, const number &b) {
    return a <= b ? number(0) : a - b;
  }
  friend number fma(const number &a, const number &b, const number &c) {
    number z;
    if constexpr (bin)
      z.apply([&](auto r) { return mpfr_fma(r, a.x.v, b.x.v, c.x.v, rnd); });
    else {
      auto ctx = context();
      uint32_t s = 0;
      mpd_qfma(z.x.get(), a.x.get(), b.x.get(), c.x.get(), &ctx, &s);
      detail::check(s);
    }
    return z;
  }
  // Below the normal range the binary lattice has constant spacing.
  friend number nextafter(const number &a, const number &b) {
    if (a.isnan() || b.isnan())
      return number("nan");
    if (a == b)
      return b;
    if constexpr (bin) {
      number z(a);
      detail::range scope(Min - P + 2, Max + 1);
      if (abs(a) <= pow(number(2), Min) && abs(a) < 1 &&
          (abs(a) < pow(number(2), Min) || (a > 0) == (a > b))) {
        number step = pow(number(2), Min - P + 1);
        auto t = a < b ? a + step : a - step;
        return t == 0 ? copysign(t, a) : t;
      }
      mpfr_nexttoward(z.x.v, b.x.v);
      return z;
    } else {
      auto c = context();
      uint32_t s = 0;
      number z;
      mpd_qnext_toward(z.x.get(), a.x.get(), b.x.get(), &c, &s);
      detail::check(s);
      return z;
    }
  }
  friend number nexttoward(const number &a, const number &b) {
    return nextafter(a, b);
  }
  void wide(mpfr_ptr z) const {
    if constexpr (bin)
      mpfr_set(z, x.v, rnd);
    else
      mpfr_set_str(z, str().c_str(), 10, rnd);
  }
  static number narrow(mpfr_srcptr a) {
    if constexpr (bin) {
      number z;
      z.apply([&](auto r) {
        return mpfr_check_range(r, mpfr_set(r, a, rnd), rnd);
      });
      return z;
    } else
      return number(detail::print(a, 100));
  }
  template <class F> static number work(const number &a, const number &b, F f) {
    detail::range scope(-2000000, 2000000);
    const auto bits = std::max(a.guard_bits(), b.guard_bits());
    detail::real u(bits), v(bits), z(bits);
    a.wide(u.v);
    b.wide(v.v);
    f(z.v, u.v, v.v);
    return narrow(z.v);
  }
  friend number hypot(const number &a, const number &b) {
    return work(a, b, [](auto z, auto x, auto y) { mpfr_hypot(z, x, y, rnd); });
  }
  friend number hypot(const number &a, const number &b, const number &c) {
    return work(a, b, [&](auto z, auto x, auto y) {
      detail::real t(512);
      c.wide(t.v);
      mpfr_hypot(z, x, y, rnd);
      mpfr_hypot(z, z, t.v, rnd);
    });
  }
  friend number atan2(const number &a, const number &b) {
    return work(a, b, [](auto z, auto x, auto y) { mpfr_atan2(z, x, y, rnd); });
  }
  friend number remquo(const number &a, const number &b, int *q) {
    if constexpr (!bin)
      return decimal_division(a, b, true, q).second;
    work(a, b, [&](auto z, auto x, auto y) {
      long v = 0;
      mpfr_remquo(z, &v, x, y, rnd);
      *q = int(v % 8);
    });
    return remainder(a, b);
  }
  friend number lerp(const number &a, const number &b, const number &t) {
    if (t == 0)
      return a;
    if (t == 1)
      return b;
    return work(a, b, [&](auto z, auto x, auto y) {
      detail::real u(512);
      t.wide(u.v);
      mpfr_sub(z, y, x, rnd);
      mpfr_fma(z, z, u.v, x, rnd);
    });
  }
  friend number midpoint(const number &a, const number &b) {
    return lerp(a, b, number("0.5"));
  }
  friend number ldexp(const number &a, int n) {
    return work(a, 0,
                [&](auto z, auto x, auto) { mpfr_mul_2si(z, x, n, rnd); });
  }
  friend number scalbn(const number &a, int n) {
    if constexpr (bin)
      return ldexp(a, n);
    else {
      auto c = context();
      uint32_t s = 0;
      number z, y(n);
      mpd_qscaleb(z.x.get(), a.x.get(), y.x.get(), &c, &s);
      detail::check(s);
      return z;
    }
  }
  friend number frexp(const number &a, int *n) {
    *n = 0;
    if (!a.isfinite() || a == 0)
      return a;
    return work(a, 0, [&](auto z, auto x, auto) {
      mpfr_exp_t k;
      mpfr_frexp(&k, z, x, rnd);
      *n = int(k);
    });
  }
  friend int ilogb(const number &a) {
    if (a == 0)
      return FP_ILOGB0;
    if (a.isnan())
      return FP_ILOGBNAN;
    if (a.isinf())
      return INT_MAX;
    if constexpr (bin)
      return int(mpfr_get_exp(a.x.v)) - 1;
    else
      return int(mpd_adjexp(a.x.get()));
  }
  friend number logb(const number &a) {
    if (a == 0)
      return number("-inf");
    return a.isfinite() ? number(ilogb(a)) : abs(a);
  }
  number integral(int mode) const {
    if constexpr (bin) {
      number z;
      z.apply([&](auto r) {
        return mpfr_rint(r, x.v, static_cast<mpfr_rnd_t>(mode));
      });
      return z;
    } else {
      auto c = context();
      c.round = mode;
      number z;
      uint32_t s = 0;
      mpd_qround_to_int(z.x.get(), x.get(), &c, &s);
      detail::check(s);
      return z;
    }
  }
  friend number floor(const number &a) {
    return a.integral(bin ? int(MPFR_RNDD) : MPD_ROUND_FLOOR);
  }
  friend number ceil(const number &a) {
    return a.integral(bin ? int(MPFR_RNDU) : MPD_ROUND_CEILING);
  }
  friend number trunc(const number &a) {
    return a.integral(bin ? int(MPFR_RNDZ) : MPD_ROUND_DOWN);
  }
  friend number round(const number &a) {
    if constexpr (bin) {
      number z;
      z.apply([&](auto r) { return mpfr_round(r, a.x.v); });
      return z;
    } else
      return a.integral(MPD_ROUND_HALF_UP);
  }
  friend number nearbyint(const number &a) {
    switch (std::fegetround()) {
    case FE_DOWNWARD:
      return floor(a);
    case FE_UPWARD:
      return ceil(a);
    case FE_TOWARDZERO:
      return trunc(a);
    default:
      return a.integral(bin ? int(MPFR_RNDN) : MPD_ROUND_HALF_EVEN);
    }
  }
  friend number rint(const number &a) { return nearbyint(a); }
  friend long long llround(const number &a) { return round(a).integer(); }
  friend long long llrint(const number &a) { return rint(a).integer(); }
  static long checked(long long n) {
    if (!std::in_range<long>(n))
      throw std::overflow_error("long");
    return static_cast<long>(n);
  }
  friend long lround(const number &a) { return checked(llround(a)); }
  friend long lrint(const number &a) { return checked(llrint(a)); }
  friend number modf(const number &a, number *ip) {
    *ip = trunc(a);
    return copysign(a.isinf() ? number(0) : a - *ip, a);
  }
  friend number exp2(const number &a) { return a.unary(mpfr_exp2); }
  friend number tgamma(const number &a) { return gamma(a); }
  friend number lgamma(const number &a) {
    return a.unary([](auto z, auto x, auto mode) {
      int s;
      return mpfr_lgamma(z, &s, x, mode);
    });
  }
  friend number riemann_zeta(const number &a) { return a.unary(mpfr_zeta); }
  friend number beta(const number &a, const number &b) {
    return work(a, b, [](auto z, auto x, auto y) { mpfr_beta(z, x, y, rnd); });
  }
  // Three-term recurrence with a wider accumulator and one final narrowing.
  static number polynomial(unsigned n, const number &x, char family) {
    if (n == 0)
      return 1;
    if (n > 1000000)
      throw std::out_of_range("polynomial degree");
    detail::range scope(-2000000, 2000000);
    const auto bits = x.guard_bits();
    detail::real a(bits), b(bits), z(bits), u(bits), v(bits);
    x.wide(z.v);
    mpfr_set_ui(a.v, 1, rnd);
    if (family == 'H')
      mpfr_mul_ui(b.v, z.v, 2, rnd);
    else if (family == 'L')
      mpfr_ui_sub(b.v, 1, z.v, rnd);
    else
      mpfr_set(b.v, z.v, rnd);
    for (unsigned long k = 2; k <= n; ++k) {
      if (family == 'L')
        mpfr_ui_sub(u.v, 2 * k - 1, z.v, rnd);
      else
        mpfr_mul_ui(u.v, z.v, family == 'H' ? 2 : 2 * k - 1, rnd);
      mpfr_mul_ui(v.v, a.v, (family == 'H' ? 2 : 1) * (k - 1), rnd);
      mpfr_fms(u.v, u.v, b.v, v.v, rnd);
      if (family != 'H')
        mpfr_div_ui(u.v, u.v, k, rnd);
      mpfr_swap(a.v, b.v);
      mpfr_swap(b.v, u.v);
    }
    return narrow(b.v);
  }
  friend number legendre(unsigned n, const number &x) {
    return polynomial(n, x, 'P');
  }
  friend number hermite(unsigned n, const number &x) {
    return polynomial(n, x, 'H');
  }
  friend number laguerre(unsigned n, const number &x) {
    return polynomial(n, x, 'L');
  }
  friend number cyl_bessel_j(int n, const number &a) {
    return a.unary(
        [&](auto z, auto x, auto mode) { return mpfr_jn(z, n, x, mode); });
  }
  friend number cyl_neumann(int n, const number &a) {
    return a.unary(
        [&](auto z, auto x, auto mode) { return mpfr_yn(z, n, x, mode); });
  }

  number operator-() const {
    number z;
    if constexpr (bin)
      z.apply([&](auto r) { return mpfr_neg(r, x.v, rnd); });
    else {
      uint32_t s = 0;
      mpd_qcopy_negate(z.x.get(), x.get(), &s);
      detail::check(s);
    }
    return z;
  }
  friend number abs(const number &a) {
    return a == 0 ? number(0) : a < 0 ? -a : a;
  }
  friend number operator+(const number &a, const number &b) {
    return a.calc(b, mpfr_add, mpd_qadd);
  }
  friend number operator-(const number &a, const number &b) {
    return a.calc(b, mpfr_sub, mpd_qsub);
  }
  friend number operator*(const number &a, const number &b) {
    return a.calc(b, mpfr_mul, mpd_qmul);
  }
  friend number operator/(const number &a, const number &b) {
    return a.calc(b, mpfr_div, mpd_qdiv);
  }
  friend number pow(const number &a, const number &b) {
    return a.calc(b, mpfr_pow, mpd_qpow);
  }
  // Extended decimal quotient prevents Division_impossible for large ratios.
  static std::pair<number, number>
  decimal_division(const number &a, const number &b, bool nearest,
                   int *low = nullptr)
    requires(!bin)
  {
    auto c = context();
    c.prec = Max - Min + 2 * P + 8;
    c.emax = 100000;
    c.emin = -100000;
    c.clamp = 0;
    uint32_t status = 0;
    number q, r, tmp, eight(8);
    mpd_qdivmod(q.x.get(), r.x.get(), a.x.get(), b.x.get(), &c, &status);
    if (nearest && a.isfinite() && b.isfinite() && b != 0) {
      mpd_qrem_near(r.x.get(), a.x.get(), b.x.get(), &c, &status);
      mpd_qsub(tmp.x.get(), a.x.get(), r.x.get(), &c, &status);
      mpd_qdivint(q.x.get(), tmp.x.get(), b.x.get(), &c, &status);
    } else if (!nearest && r != 0 && (a < 0) != (b < 0)) {
      number one(1);
      mpd_qsub(q.x.get(), q.x.get(), one.x.get(), &c, &status);
    }
    if (low) {
      mpd_qrem(tmp.x.get(), q.x.get(), eight.x.get(), &c, &status);
      *low = tmp.isfinite() ? int(tmp.integer()) : 0;
    }
    detail::check(status);
    return {number(q.str()), number(r.str())};
  }
  friend number remainder(const number &a, const number &b) {
    if constexpr (bin)
      return a.calc(b, mpfr_remainder, mpd_qrem_near);
    else
      return decimal_division(a, b, true).second;
  }
  friend number fmod(const number &a, const number &b) {
    if constexpr (bin)
      return a.calc(b, mpfr_fmod, mpd_qrem);
    else
      return decimal_division(a, b, false).second;
  }
  friend number operator%(const number &a, const number &b) {
    number r = fmod(a, b);
    return r != 0 && ((r < 0) != (b < 0)) ? r + b : r;
  }
  friend number floor_div(const number &a, const number &b) {
    if constexpr (!bin) {
      return decimal_division(a, b, false).first;
    } else {
      detail::range scope(-1000000, 1000000);
      detail::real q(2 * P + 2);
      mpfr_div(q.v, a.x.v, b.x.v, MPFR_RNDD);
      mpfr_floor(q.v, q.v);
      number result;
      result.apply([&](auto r) {
        return mpfr_check_range(r, mpfr_set(r, q.v, rnd), rnd);
      });
      return result;
    }
  }
  friend auto divmod(const number &a, const number &b) {
    return std::pair{floor_div(a, b), a % b};
  }
  number &operator+=(const number &y) { return *this = *this + y; }
  number &operator-=(const number &y) { return *this = *this - y; }
  number &operator*=(const number &y) { return *this = *this * y; }
  number &operator/=(const number &y) { return *this = *this / y; }
  number &operator%=(const number &y) { return *this = *this % y; }
  long long integer() const {
    if constexpr (bin) {
      if (!mpfr_integer_p(x.v) || !mpfr_fits_intmax_p(x.v, rnd))
        throw std::domain_error("signed integer required");
      return mpfr_get_sj(x.v, rnd);
    } else {
      uint32_t s = 0;
      auto n = mpd_qget_i64(x.get(), &s);
      if (s)
        throw std::domain_error("signed integer required");
      return n;
    }
  }
  friend auto operator&(const number &a, const number &b) {
    return a.integer() & b.integer();
  }
  friend auto operator|(const number &a, const number &b) {
    return a.integer() | b.integer();
  }
  friend auto operator^(const number &a, const number &b) {
    return a.integer() ^ b.integer();
  }
  auto operator~() const { return ~integer(); }
  auto operator<<(int n) const {
    if (n < 0 || n >= 64)
      throw std::out_of_range("shift");
    return integer() << n;
  }
  auto operator>>(int n) const {
    if (n < 0 || n >= 64)
      throw std::out_of_range("shift");
    return integer() >> n;
  }
  template <class F> number unary(F f) const {
    if constexpr (bin) {
      number z;
      z.apply([&](auto r) { return f(r, x.v, rnd); });
      return z;
    } else {
      detail::range scope(-1000000, 1000000);
      detail::real a(guard_bits());
      mpfr_set_str(a.v, str().c_str(), 10, rnd);
      f(a.v, a.v, rnd);
      return number(detail::print(a.v, 120));
    }
  }
  friend number sqrt(const number &a) {
    if constexpr (bin)
      return a.unary(mpfr_sqrt);
    else {
      number z;
      auto c = context();
      uint32_t s = 0;
      mpd_qsqrt(z.x.get(), a.x.get(), &c, &s);
      detail::check(s);
      return z;
    }
  }
  friend number cbrt(const number &a) { return a.unary(mpfr_cbrt); }
  friend number exp(const number &a) { return a.unary(mpfr_exp); }
  friend number expm1(const number &a) { return a.unary(mpfr_expm1); }
  friend number log(const number &a) { return a.unary(mpfr_log); }
  friend number log1p(const number &a) { return a.unary(mpfr_log1p); }
  friend number log2(const number &a) { return a.unary(mpfr_log2); }
  friend number log10(const number &a) { return a.unary(mpfr_log10); }
  friend number sin(const number &a) { return a.unary(mpfr_sin); }
  friend number cos(const number &a) { return a.unary(mpfr_cos); }
  friend number tan(const number &a) { return a.unary(mpfr_tan); }
  friend number asin(const number &a) { return a.unary(mpfr_asin); }
  friend number acos(const number &a) { return a.unary(mpfr_acos); }
  friend number atan(const number &a) { return a.unary(mpfr_atan); }
  friend number sinh(const number &a) { return a.unary(mpfr_sinh); }
  friend number cosh(const number &a) { return a.unary(mpfr_cosh); }
  friend number tanh(const number &a) { return a.unary(mpfr_tanh); }
  friend number asinh(const number &a) { return a.unary(mpfr_asinh); }
  friend number acosh(const number &a) { return a.unary(mpfr_acosh); }
  friend number atanh(const number &a) { return a.unary(mpfr_atanh); }
  friend number erf(const number &a) { return a.unary(mpfr_erf); }
  friend number erfc(const number &a) { return a.unary(mpfr_erfc); }
  friend number gamma(const number &a) { return a.unary(mpfr_gamma); }
  friend number lngamma(const number &a) { return a.unary(mpfr_lngamma); }
};

using binary16 = number<16, 11, -14, 15, 2>;
using binary32 = number<32, 24, -126, 127, 2>;
using binary64 = number<64, 53, -1022, 1023, 2>;
using binary128 = number<128, 113, -16382, 16383, 2>;
using binary256 = number<256, 237, -262142, 262143, 2>;
using decimal32 = number<32, 7, -95, 96, 10>;
using decimal64 = number<64, 16, -383, 384, 10>;
using decimal128 = number<128, 34, -6143, 6144, 10>;

template <class T> using matrix = std::vector<std::vector<T>>;
template <class T> matrix<T> matmul(const matrix<T> &a, const matrix<T> &b) {
  if (a.empty() || b.empty() || b.front().empty())
    throw std::invalid_argument("empty matrix");
  const auto n = b.front().size();
  for (auto &r : b)
    if (r.size() != n)
      throw std::invalid_argument("ragged matrix");
  matrix<T> c(a.size(), std::vector<T>(n));
  for (std::size_t i = 0; i < a.size(); ++i) {
    if (a[i].size() != b.size())
      throw std::invalid_argument("shape mismatch");
    for (std::size_t k = 0; k < b.size(); ++k)
      for (std::size_t j = 0; j < n; ++j)
        c[i][j] += a[i][k] * b[k][j];
  }
  return c;
}
} // namespace fpa
