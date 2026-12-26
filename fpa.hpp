#pragma once
#include <bitset>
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
  range(mpfr_exp_t a, mpfr_exp_t b) {
    mpfr_set_emin(a);
    mpfr_set_emax(b);
  }
  // Widest exponent range of the installed MPFR library, with clear flags.
  range() : range(mpfr_get_emin_min(), mpfr_get_emax_max()) {
    mpfr_clear_flags();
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
 * Use fpa::binary<K> and fpa::decimal<K> to derive P, Min and Max from K.
 * Decimal input is parsed directly. Binary operations apply gradual underflow.
 * Use str() for round trips and fixed(n) for n fractional places.
 */
template <int W, int P, long long Min, long long Max, int Base> class number {
  static_assert(Base == 2 || Max <= MPD_MAX_EMAX,
                "libmpdec cannot represent this exponent range. The Python "
                "module supports decimal896 through decimal1024.");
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
  std::shared_ptr<const std::bitset<W>> raw;
  struct big {
    mpz_t z;
    big() { mpz_init(z); }
    ~big() { mpz_clear(z); }
    big(const big &) = delete;
    big &operator=(const big &) = delete;
  };
  static std::string text(mpz_srcptr n) {
    std::string s(mpz_sizeinbase(n, 10) + 2, '\0');
    mpz_get_str(s.data(), 10, n);
    s.resize(std::char_traits<char>::length(s.c_str()));
    return s;
  }
  // Coefficient of a finite decimal value.
  void digits(mpz_ptr z) const
    requires(!bin)
  {
    const std::string s = str();
    std::string d;
    for (char c : s) {
      if (c == 'e' || c == 'E')
        break;
      if (c >= '0' && c <= '9')
        d += c;
    }
    mpz_set_str(z, d.c_str(), 10);
  }
  static mpd_context_t context() {
    mpd_context_t c{};
    c.prec = P;
    c.emax = Max;
    c.emin = Min;
    c.round = MPD_ROUND_HALF_EVEN;
    c.clamp = 1;
    c.allcr = 1;
    return c;
  }
  template <class F> void apply(F fn) {
    detail::range scope(mpfr_exp_t(Min - P + 2), mpfr_exp_t(Max + 1));
    int t = fn(x.v);
    mpfr_subnormalize(x.v, t, rnd);
  }
  template <class F, class D>
  number calc(const number &y, F f, [[maybe_unused]] D d) const {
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
  static constexpr int width = W, precision = P, radix = Base;
  static constexpr long long emin = Min, emax = Max,
                             bias = bin ? Max : Max + P - 2;
  // Working bits for one evaluation, at least twice the target precision.
  static constexpr int work_bits =
      std::max(512, 2 * (bin ? P : P * 33220 / 10000 + 1) + 38);
  static constexpr int digits10 = bin ? (P - 1) * 30103 / 100000 : P;
  static constexpr int max_digits10 = bin ? 2 + P * 30103 / 100000 : P;
  // Retain low-order phase information when converting large decimal angles.
  int guard_bits(bool phase = true) const {
    if constexpr (bin)
      return work_bits;
    else {
      if (!isfinite() || *this == 0)
        return work_bits;
      const long long e = std::max(0LL, (long long)mpd_adjexp(x.get()));
      if (!phase)
        return work_bits + 4 * int(std::min(64LL, e));
      if (e > (1 << 25))
        throw std::overflow_error("angle too large for argument reduction");
      return work_bits + 4 * int(e);
    }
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
      if (isfinite() && *this != 0 && mpd_adjexp(x.get()) > 100000000)
        throw std::length_error("fixed notation");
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
  number(const number &y) : raw(y.raw) {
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
      raw = tmp.raw;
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
      z.raw.reset();
      detail::range scope(mpfr_exp_t(Min - P + 2), mpfr_exp_t(Max + 1));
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
  // A format with a wider range than MPFR must not report a false infinity.
  static void in_range() {
    if constexpr (!bin)
      if (Max > mpfr_get_emax_max() / 4 &&
          (mpfr_overflow_p() || mpfr_underflow_p()))
        throw std::overflow_error("exponent range of MPFR");
  }
  static number narrow(mpfr_srcptr a) {
    if constexpr (bin) {
      number z;
      z.apply([&](auto r) {
        return mpfr_check_range(r, mpfr_set(r, a, rnd), rnd);
      });
      return z;
    } else {
      in_range();
      return number(detail::print(a, 2 * P + 52));
    }
  }
  template <class F> static number work(const number &a, const number &b, F f) {
    detail::range scope;
    const auto bits = std::max(a.guard_bits(false), b.guard_bits(false));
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
      detail::real t(work_bits);
      c.wide(t.v);
      mpfr_hypot(z, x, y, rnd);
      mpfr_hypot(z, z, t.v, rnd);
    });
  }
  friend number atan2(const number &a, const number &b) {
    if constexpr (bin)
      return a.calc(b, mpfr_atan2, nullptr);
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
      detail::real u(work_bits);
      t.wide(u.v);
      mpfr_sub(z, y, x, rnd);
      mpfr_fma(z, z, u.v, x, rnd);
    });
  }
  friend number midpoint(const number &a, const number &b) {
    number z;
    if constexpr (bin) {
      detail::real u(P), v(P);
      {
        detail::range scope;
        mpfr_div_2ui(u.v, a.x.v, 1, rnd);
        mpfr_div_2ui(v.v, b.x.v, 1, rnd);
      }
      z.apply([&](auto r) {
        return mpfr_check_range(r, mpfr_add(r, u.v, v.v, rnd), rnd);
      });
    } else {
      // Exact halves, followed by one rounded addition.
      number u, v;
      auto c = context(), full = context();
      full.prec = P + 2;
      full.emax = MPD_MAX_EMAX;
      full.emin = MPD_MIN_EMIN;
      full.clamp = 0;
      uint32_t s = 0;
      const number half("0.5");
      mpd_qmul(u.x.get(), a.x.get(), half.x.get(), &full, &s);
      mpd_qmul(v.x.get(), b.x.get(), half.x.get(), &full, &s);
      mpd_qadd(z.x.get(), u.x.get(), v.x.get(), &c, &s);
      detail::check(s);
    }
    return z;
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
      if (!std::in_range<int>(k))
        throw std::overflow_error("exponent type");
      *n = int(k);
    });
  }
  long long exponent() const {
    if constexpr (bin)
      return (long long)mpfr_get_exp(x.v) - 1;
    else
      return mpd_adjexp(x.get());
  }
  friend int ilogb(const number &a) {
    if (a == 0)
      return FP_ILOGB0;
    if (a.isnan())
      return FP_ILOGBNAN;
    if (a.isinf())
      return INT_MAX;
    const auto e = a.exponent();
    if (!std::in_range<int>(e))
      throw std::overflow_error("exponent type");
    return int(e);
  }
  friend number logb(const number &a) {
    if (a == 0)
      return number("-inf");
    return a.isfinite() ? number(a.exponent()) : abs(a);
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
    detail::range scope;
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
        [&](auto z, auto x, auto mode) { return mpfr_jn(z, n, x, mode); }, true);
  }
  friend number cyl_neumann(int n, const number &a) {
    return a.unary(
        [&](auto z, auto x, auto mode) { return mpfr_yn(z, n, x, mode); }, true);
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
    if constexpr (!bin) {
      // Exact cases of IEEE 754-2019, 9.2.1, that libmpdec reports as NaN.
      if (!mpd_issnan(a.x.get()) && !mpd_issnan(b.x.get())) {
        if (b == 0 || a == 1 || (a == -1 && b.isinf()))
          return 1;
        if (b.isinf() && a < 0)
          return pow(-a, b);
      }
    }
    return a.calc(b, mpfr_pow, mpd_qpow);
  }
  // Integer quotient (floor or nearest) and exact remainder, each rounded once.
  // Modular reduction keeps the cost independent of the exponent gap.
  static std::pair<number, number>
  decimal_division(const number &a, const number &b, bool nearest,
                   int *low = nullptr, bool floored = true)
    requires(!bin)
  {
    if (low)
      *low = 0;
    if (a.isnan() || b.isnan() || a.isinf() || b == 0)
      return {a.isnan() || b.isnan() || (b == 0 && (a == 0 || a.isnan()))
                  ? number("nan")
                  : a / b,
              number("nan")};
    if (b.isinf()) {
      const bool down = !nearest && floored && a != 0 && signbit(a) != signbit(b);
      return {number(down ? -1 : 0), a};
    }
    if (a == 0)
      return {a / b, a};
    big m, d, q, r, t;
    a.digits(m.z);
    b.digits(d.z);
    const long long ea = a.x->exp, eb = b.x->exp, n = ea - eb;
    const bool negative = signbit(a) != signbit(b);
    long long tail = 0;
    bool odd = false;
    if (n < 0) {
      // The quotient lies strictly between -1/2 and 1/2.
      if (-n > P + 2)
        return {number(!nearest && floored && negative ? -1 : 0), a};
      mpz_ui_pow_ui(t.z, 10, (unsigned long)-n);
      mpz_mul(d.z, d.z, t.z);
      mpz_fdiv_qr(q.z, r.z, m.z, d.z);
      odd = mpz_odd_p(q.z);
      if (low)
        *low = int(mpz_fdiv_ui(q.z, 8));
    } else {
      // Reduce modulo 8d to keep the low three quotient bits.
      big full, power;
      mpz_mul_2exp(full.z, d.z, 3);
      mpz_set_str(power.z, std::to_string(n).c_str(), 10);
      mpz_set_ui(t.z, 10);
      mpz_powm(t.z, t.z, power.z, full.z);
      mpz_mul(t.z, t.z, m.z);
      mpz_fdiv_r(t.z, t.z, full.z);
      mpz_fdiv_qr(q.z, r.z, t.z, d.z);
      odd = mpz_odd_p(q.z);
      if (low)
        *low = int(mpz_get_ui(q.z));
      const long long kept = std::min<long long>(n, 2 * P + 16);
      mpz_ui_pow_ui(t.z, 10, (unsigned long)kept);
      mpz_mul(t.z, t.z, m.z);
      mpz_fdiv_qr(q.z, t.z, t.z, d.z);
      tail = n - kept;
      if (tail && mpz_sgn(t.z)) {
        // A sticky digit represents the discarded nonzero part.
        mpz_mul_ui(q.z, q.z, 10);
        mpz_add_ui(q.z, q.z, 1);
        --tail;
      }
    }
    bool flip = false;
    if (mpz_sgn(r.z)) {
      mpz_mul_2exp(t.z, r.z, 1);
      const int half = mpz_cmp(t.z, d.z);
      if (nearest ? half > 0 || (half == 0 && odd) : floored && negative) {
        if (!tail)
          mpz_add_ui(q.z, q.z, 1);
        if (low)
          *low = (*low + 1) % 8;
        if (nearest) {
          mpz_sub(r.z, d.z, r.z);
          flip = true;
        }
      }
    }
    if (low && negative)
      *low = -*low;
    const bool sign = signbit(a) != flip;
    return {number((negative ? "-" : "") + text(q.z) + "E" +
                   std::to_string(tail)),
            number((sign ? "-" : "") + text(r.z) + "E" +
                   std::to_string(std::min(ea, eb)))};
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
      return decimal_division(a, b, false, nullptr, false).second;
  }
  friend number operator%(const number &a, const number &b) {
    number r = fmod(a, b);
    return r != 0 && ((r < 0) != (b < 0)) ? r + b : r;
  }
  friend number floor_div(const number &a, const number &b) {
    if constexpr (!bin) {
      return decimal_division(a, b, false).first;
    } else {
      detail::range scope;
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
  using word_type = std::bitset<W>;

private:
  static word_type coefficient(const std::string &text) {
    big n;
    if (mpz_set_str(n.z, text.c_str(), 10))
      throw std::invalid_argument("coefficient");
    word_type a;
    for (int i = 0; i < W; ++i)
      a[i] = mpz_tstbit(n.z, i);
    return a;
  }
  static std::string decimal_text(word_type a) {
    big n;
    for (int i = 0; i < W; ++i)
      if (a[i])
        mpz_setbit(n.z, i);
    char buf[W + 2];
    mpz_get_str(buf, 10, n.z);
    return buf;
  }
  static word_type low(int n) { return (~word_type{}) >> (W - n); }
  static constexpr int k = W - 7 - W / 16;

public:
  /** IEEE interchange word. Decimal formats use binary integer decimal (BID).
   */
  word_type bits() const {
    if (raw)
      return *raw;
    word_type out;
    out[W - 1] = signbit(*this);
    if constexpr (bin) {
      constexpr int f = P - 1;
      if (!isfinite()) {
        out |= low(W - P) << f;
        if (isnan())
          out[f - 1] = true;
        return out;
      }
      if (mpfr_zero_p(x.v))
        return out;
      big m;
      auto e = mpfr_get_z_2exp(m.z, x.v);
      mpz_abs(m.z, m.z);
      int exponent = int(e) + f - Min + 1;
      if (exponent < 1)
        mpz_fdiv_q_2exp(m.z, m.z, 1 - exponent);
      for (int i = 0; i < f; ++i)
        out[i] = mpz_tstbit(m.z, i);
      return out | (word_type(std::max(0, exponent)) << f);
    } else {
      if (isinf())
        return out | (word_type(30) << (W - 6));
      std::string s = str(), digits;
      for (char c : s) {
        if (c == 'e' || c == 'E')
          break;
        if (c >= '0' && c <= '9')
          digits += c;
      }
      auto c = coefficient(digits.empty() ? "0" : digits);
      if (isnan()) {
        out[W - 7] = mpd_issnan(x.get());
        return out | (word_type(31) << (W - 6)) | c;
      }
      word_type q((unsigned long long)(x->exp - Min + P - 1));
      if (!c[k])
        return out | (q << k) | c;
      return out | (word_type(3) << (W - 3)) | (q << (k - 2)) |
             (c & low(k - 2));
    }
  }
  /** Preserve even signalling NaNs and noncanonical BID words until arithmetic.
   */
  static number from_bits(const word_type &w) {
    const std::string sign = w[W - 1] ? "-" : "";
    number z;
    if constexpr (bin) {
      constexpr int f = P - 1;
      auto m = w & low(f);
      int exp = int(((w >> f) & low(W - P)).to_ulong());
      if (exp == (1 << (W - P)) - 1)
        z = number(sign + (m.any() ? "nan" : "inf"));
      else {
        if (exp)
          m[f] = true;
        const auto literal = sign + m.to_string() + "@" +
                             std::to_string(Min + std::max(0, exp - 1) - f);
        detail::range scope(mpfr_exp_t(Min - P + 2), mpfr_exp_t(Max + 1));
        if (mpfr_set_str(z.x.v, literal.c_str(), 2, rnd))
          throw std::invalid_argument("binary field");
      }
    } else {
      int tag = int(((w >> (W - 6)) & low(5)).to_ulong());
      if (tag == 30)
        z = number(sign + "Infinity");
      else if (tag == 31) {
        auto payload = decimal_text(w & low(k - 3));
        if (payload.size() >= P || payload == "0")
          payload = "";
        z = number(sign + (w[W - 7] ? "sNaN" : "NaN") + payload);
      } else {
        int shift = tag >= 24 ? k - 2 : k;
        auto c = w & low(shift);
        if (tag >= 24)
          c[k] = true;
        auto digits = decimal_text(c);
        if (digits.size() > P)
          digits = "0";
        long long q =
            (long long)((w >> shift) & low(W - k - 1)).to_ullong() + Min - P + 1;
        z = number(sign + digits + "E" + std::to_string(q));
      }
    }
    z.raw = std::make_shared<const word_type>(w);
    return z;
  }
  std::string hex() const {
    auto a = bits();
    std::string s(W / 4, '0');
    for (int i = W / 4 - 1; i >= 0; --i) {
      s[i] = "0123456789abcdef"[(a & word_type(15)).to_ulong()];
      a >>= 4;
    }
    return s;
  }
  static number from_hex(const std::string &s) {
    if (s.size() != W / 4)
      throw std::invalid_argument("wrong word width");
    word_type w;
    for (char c : s) {
      int v = (c >= '0' && c <= '9')   ? c - '0'
              : (c >= 'a' && c <= 'f') ? c - 'a' + 10
              : (c >= 'A' && c <= 'F') ? c - 'A' + 10
                                       : -1;
      if (v < 0)
        throw std::invalid_argument("hex digit");
      w = (w << 4) | word_type(v);
    }
    return from_bits(w);
  }
  template <std::integral I> static word_type mask(I value) {
    word_type w(static_cast<unsigned long long>(value));
    if constexpr (std::is_signed_v<I> && W > 64)
      if (value < 0)
        w |= ~low(64);
    return w;
  }
  friend number operator&(const number &a, const number &b) {
    return from_bits(a.bits() & b.bits());
  }
  template <std::integral I> friend number operator&(const number &a, I b) {
    return from_bits(a.bits() & mask(b));
  }
  template <std::integral I> friend number operator&(I a, const number &b) {
    return b & a;
  }
  friend number operator|(const number &a, const number &b) {
    return from_bits(a.bits() | b.bits());
  }
  template <std::integral I> friend number operator|(const number &a, I b) {
    return from_bits(a.bits() | mask(b));
  }
  template <std::integral I> friend number operator|(I a, const number &b) {
    return b | a;
  }
  friend number operator^(const number &a, const number &b) {
    return from_bits(a.bits() ^ b.bits());
  }
  template <std::integral I> friend number operator^(const number &a, I b) {
    return from_bits(a.bits() ^ mask(b));
  }
  template <std::integral I> friend number operator^(I a, const number &b) {
    return b ^ a;
  }
  number operator~() const { return from_bits(~bits()); }
  number operator<<(long long n) const {
    if (n < 0)
      throw std::out_of_range("negative shift");
    return from_bits(n >= W ? word_type{} : bits() << n);
  }
  number operator>>(long long n) const {
    if (n < 0)
      throw std::out_of_range("negative shift");
    return from_bits(n >= W ? word_type{} : bits() >> n);
  }
  number rotl(int n) const {
    int j = (n % W + W) % W;
    auto a = bits();
    return from_bits((a << j) | (a >> (W - j)));
  }
  number rotr(int n) const { return rotl(-(n % W)); }
  number byteswap() const {
    auto a = bits();
    word_type b;
    for (int i = 0; i < W / 8; i++) {
      b = (b << 8) | (a & low(8));
      a >>= 8;
    }
    return from_bits(b);
  }
  std::size_t popcount() const { return bits().count(); }

  template <class F> number unary(F f, bool phase = false) const {
    if constexpr (bin) {
      number z;
      z.apply([&](auto r) { return f(r, x.v, rnd); });
      return z;
    } else {
      detail::range scope;
      detail::real a(guard_bits(phase));
      mpfr_set_str(a.v, str().c_str(), 10, rnd);
      f(a.v, a.v, rnd);
      return narrow(a.v);
    }
  }
  // Correctly rounded decimal function, free of the MPFR exponent range.
  template <class F> number native(F f) const {
    number z;
    auto c = context();
    uint32_t s = 0;
    f(z.x.get(), x.get(), &c, &s);
    detail::check(s);
    return z;
  }
  friend number sqrt(const number &a) {
    if constexpr (bin)
      return a.unary(mpfr_sqrt);
    else {
      return a.native(mpd_qsqrt);
    }
  }
  friend number cbrt(const number &a) { return a.unary(mpfr_cbrt); }
  friend number exp(const number &a) {
    if constexpr (bin)
      return a.unary(mpfr_exp);
    else
      return a.native(mpd_qexp);
  }
  friend number expm1(const number &a) { return a.unary(mpfr_expm1); }
  friend number log(const number &a) {
    if constexpr (bin)
      return a.unary(mpfr_log);
    else
      return a.native(mpd_qln);
  }
  friend number log1p(const number &a) { return a.unary(mpfr_log1p); }
  friend number log2(const number &a) { return a.unary(mpfr_log2); }
  friend number log10(const number &a) {
    if constexpr (bin)
      return a.unary(mpfr_log10);
    else
      return a.native(mpd_qlog10);
  }
  friend number sin(const number &a) { return a.unary(mpfr_sin, true); }
  friend number cos(const number &a) { return a.unary(mpfr_cos, true); }
  friend number tan(const number &a) { return a.unary(mpfr_tan, true); }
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

namespace detail {
// round(4*log2(k)) - 13. The rounded value r is the least integer with
// k**8 < 2**(2r+1). Each power of k is exact in double through k = 1024.
constexpr int exponent_bits(int k) {
  double target = 1, bound = 2;
  for (int i = 0; i < 8; ++i)
    target *= k;
  int r = 0;
  for (; target > bound; ++r)
    bound *= 4;
  return r - 13;
}
template <int K> struct layout {
  static_assert(K == 16 || (K >= 32 && K <= 1024 && K % 32 == 0),
                "width must be 16 or a multiple of 32 through 1024");
  static constexpr int w = K == 16   ? 5
                           : K == 32 ? 8
                                     : exponent_bits(K);
  static constexpr long long bmax = (1LL << (w - 1)) - 1;
  // Clamped for the widths that the static assertion in number rejects.
  static constexpr long long dmax =
      K <= 864 ? 3LL << (K / 16 + 3) : std::numeric_limits<long long>::max();
};
} // namespace detail

/** Interchange formats of IEEE 754-2019, tables 3.5 and 3.6.
 * binary<96> extends the same formula. The standard does not define it.
 */
template <int K>
using binary = number<K, K - detail::layout<K>::w, 1 - detail::layout<K>::bmax,
                      detail::layout<K>::bmax, 2>;
template <int K>
  requires(K >= 32)
using decimal = number<K, 9 * K / 32 - 2, 1 - detail::layout<K>::dmax,
                       detail::layout<K>::dmax, 10>;

using binary16 = binary<16>;
using binary32 = binary<32>;
using binary64 = binary<64>;
using binary128 = binary<128>;
using binary256 = binary<256>;
using binary512 = binary<512>;
using binary1024 = binary<1024>;
using decimal32 = decimal<32>;
using decimal64 = decimal<64>;
using decimal128 = decimal<128>;
using decimal256 = decimal<256>;
using decimal512 = decimal<512>;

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
