// MySQL 8.4 loadable functions. Compile against the server's
// udf_registration_types.h.
#include "fpa.hpp"
#include <cstring>
#include <mysql/udf_registration_types.h>
#include <random>
#ifdef _WIN32
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C" __attribute__((visibility("default")))
#endif

namespace {
using namespace fpa;
constexpr auto R = MPFR_RNDN;
struct State {
  std::string out, fmt, op;
  std::vector<std::string> values;
  bool invalid = false;
};
std::string arg(UDF_ARGS *args, int i) {
  if (args->lengths[i] > 4096)
    throw std::length_error("argument");
  return std::string(args->args[i], args->lengths[i]);
}
template <class F> std::string select_type(const std::string &fmt, F fn) {
  if (fmt == "binary16")
    return fn.template operator()<fpa::binary16>();
  if (fmt == "binary32")
    return fn.template operator()<fpa::binary32>();
  if (fmt == "binary64")
    return fn.template operator()<fpa::binary64>();
  if (fmt == "binary128")
    return fn.template operator()<fpa::binary128>();
  if (fmt == "binary256")
    return fn.template operator()<fpa::binary256>();
  if (fmt == "decimal32")
    return fn.template operator()<fpa::decimal32>();
  if (fmt == "decimal64")
    return fn.template operator()<fpa::decimal64>();
  if (fmt == "decimal128")
    return fn.template operator()<fpa::decimal128>();
  throw std::invalid_argument("format");
}
template <class T> T parse(const std::string &s) {
  return s.starts_with("0x") ? T::from_hex(s.substr(2)) : T(s);
}
template <class T> T places(const T &x, int n, bool truncate) {
  if (n < -10000 || n > 10000)
    throw std::invalid_argument("scale");
  if (!x.isfinite() || x == 0)
    return x;
  if constexpr (T::radix == 10) {
    const auto s = x.str();
    auto ep = s.find_first_of("Ee");
    const int e = ep == std::string::npos ? 0 : std::stoi(s.substr(ep + 1));
    std::string digits;
    int offset = 0;
    bool dot = false;
    for (char c : s.substr(0, ep)) {
      if (c == '.')
        dot = true;
      if (c >= '0' && c <= '9') {
        digits += c;
        if (dot)
          ++offset;
      }
    }
    int keep = int(digits.size()) + e - offset + n;
    if (keep >= int(digits.size()))
      return x;
    bool up = !truncate && keep >= 0 && digits[keep] >= '5';
    std::string coeff = keep <= 0 ? "0" : digits.substr(0, keep);
    if (up) {
      int j = int(coeff.size()) - 1;
      while (j >= 0 && coeff[j] == '9') {
        coeff[j] = '0';
        --j;
      }
      if (j < 0)
        coeff = "1" + coeff;
      else
        ++coeff[j];
    }
    return T((signbit(x) ? "-" : "") + coeff + "E" + std::to_string(-n));
  } else {
    detail::range scope(-2000000, 2000000);
    int p = 512 + 4 * std::abs(n);
    detail::real a(p), scale(p);
    x.wide(a.v);
    mpfr_ui_pow_ui(scale.v, 10, std::abs(n), R);
    if (n >= 0)
      mpfr_mul(a.v, a.v, scale.v, R);
    else
      mpfr_div(a.v, a.v, scale.v, R);
    if (truncate)
      mpfr_trunc(a.v, a.v);
    else
      mpfr_round(a.v, a.v);
    if (n >= 0)
      mpfr_div(a.v, a.v, scale.v, R);
    else
      mpfr_mul(a.v, a.v, scale.v, R);
    return T::narrow(a.v);
  }
}
template <class T>
std::string scalar(const std::string &op, const std::string &x,
                   const std::string &y, int count) {
  auto word = [](const T &z) { return "0x" + z.hex(); };
  if (op == "pi" || op == "rand" || op == "random") {
    detail::range scope(-2000000, 2000000);
    detail::real v(512);
    if (op == "pi")
      mpfr_const_pi(v.v, R);
    else {
      std::mt19937_64 rng(count > 2 ? std::stoull(x) : std::random_device{}());
      mpfr_set_zero(v.v, 1);
      for (int j = 0; j < 8; j++) {
        detail::real u(512);
        mpfr_set_uj(u.v, rng(), R);
        mpfr_mul_2ui(v.v, v.v, 64, R);
        mpfr_add(v.v, v.v, u.v, R);
      }
      mpfr_div_2ui(v.v, v.v, 512, R);
      if (T::narrow(v.v) == 1)
        return word(nextafter(T(1), T(0)));
    }
    return word(T::narrow(v.v));
  }
  if (count < 3)
    throw std::invalid_argument("operand");
  T a = parse<T>(x);
  if (op == "cast")
    return word(a);
  if (op == "text")
    return a.str();
  if (op == "neg")
    return word(-a);
  if (op == "sign")
    return word(a.isnan() ? a : T((a > 0) - (a < 0)));
  if (op == "square")
    return word(a * a);
  if (op == "not")
    return word(~a);
  if (op == "ceil" || op == "ceiling")
    return word(ceil(a));
  if (op == "round" || op == "trunc" || op == "truncate")
    return word(places(a, count == 4 ? std::stoi(y) : 0, op != "round"));
  if (op == "ln")
    return word(log(a));
  if (op == "cot")
    return word(a.unary(mpfr_cot));
  if (op == "abs")
    return word(abs(a));
  if (op == "floor")
    return word(floor(a));
  if (op == "sqrt")
    return word(sqrt(a));
  if (op == "exp")
    return word(exp(a));
  if (op == "log")
    return word(log(a));
  if (op == "log10")
    return word(log10(a));
  if (op == "sin")
    return word(sin(a));
  if (op == "cos")
    return word(cos(a));
  if (op == "tan")
    return word(tan(a));
  if (op == "asin")
    return word(asin(a));
  if (op == "acos")
    return word(acos(a));
  if (op == "atan")
    return word(atan(a));
  if (op == "radians" || op == "degrees") {
    detail::range scope(-2000000, 2000000);
    detail::real v(a.guard_bits()), k(a.guard_bits());
    a.wide(v.v);
    mpfr_const_pi(k.v, R);
    if (op == "radians") {
      mpfr_mul(v.v, v.v, k.v, R);
      mpfr_div_ui(v.v, v.v, 180, R);
    } else {
      mpfr_mul_ui(v.v, v.v, 180, R);
      mpfr_div(v.v, v.v, k.v, R);
    }
    return word(T::narrow(v.v));
  }
  if (count != 4)
    throw std::invalid_argument("second operand");
  if (op == "shl")
    return word(a << std::stoi(y));
  if (op == "shr")
    return word(a >> std::stoi(y));
  T b = parse<T>(y);
  if (op == "add")
    return word(a + b);
  if (op == "sub")
    return word(a - b);
  if (op == "mul")
    return word(a * b);
  if (op == "div")
    return word(a / b);
  if (op == "mod")
    return word(fmod(a, b));
  if (op == "pow")
    return word(pow(a, b));
  if (op == "power")
    return word(pow(a, b));
  if (op == "atan2")
    return word(atan2(a, b));
  if (op == "atn2")
    return word(atan2(a, b));
  if (op == "and")
    return word(a & b);
  if (op == "or")
    return word(a | b);
  if (op == "xor")
    return word(a ^ b);
  throw std::invalid_argument("operation");
}
template <class T> std::string reduce(const State &s) {
  const auto &op = s.op;
  if (op == "min" || op == "max") {
    T out = parse<T>(s.values.front());
    for (const auto &v : s.values) {
      T a = parse<T>(v);
      if (a.isnan() || (op == "min" ? a < out : a > out))
        out = a;
    }
    return "0x" + out.hex();
  }
  detail::range scope(-2000000, 2000000);
  detail::real sum(640), avg(640), v(640), m2(640), delta(640), term(640);
  mpfr_set_zero(sum.v, 1);
  mpfr_set_zero(avg.v, 1);
  mpfr_set_zero(m2.v, 1);
  unsigned long n = 0;
  for (const auto &item : s.values) {
    parse<T>(item).wide(v.v);
    mpfr_add(sum.v, sum.v, v.v, R);
    mpfr_sub(delta.v, v.v, avg.v, R);
    mpfr_div_ui(term.v, delta.v, ++n, R);
    mpfr_add(avg.v, avg.v, term.v, R);
    mpfr_sub(term.v, v.v, avg.v, R);
    mpfr_fma(m2.v, delta.v, term.v, m2.v, R);
  }
  if (op == "avg")
    mpfr_div_ui(sum.v, sum.v, n, R);
  else if (op != "sum") {
    if (op != "var" && op != "var_samp" && op != "var_pop" &&
        op != "variance" && op != "stddev" && op != "stddev_pop" &&
        op != "stddev_samp")
      throw std::invalid_argument("aggregate");
    unsigned long d = n - !op.ends_with("_pop");
    if (!d)
      return "";
    mpfr_div_ui(sum.v, m2.v, d, R);
    if (op.starts_with("stddev"))
      mpfr_sqrt(sum.v, sum.v, R);
  }
  return "0x" + T::narrow(sum.v).hex();
}
bool init(UDF_INIT *i, UDF_ARGS *a, char *m, bool aggregate) {
  if (aggregate ? a->arg_count != 3 : (a->arg_count < 2 || a->arg_count > 4)) {
    std::strcpy(m, "Expected format, operation and suitable operands");
    return true;
  }
  for (unsigned j = 0; j < a->arg_count; j++)
    a->arg_type[j] = STRING_RESULT;
  i->maybe_null = true;
  i->const_item = false;
  i->max_length = 256;
  i->ptr = reinterpret_cast<char *>(new (std::nothrow) State);
  return i->ptr == nullptr;
}
} // namespace
API bool fp_eval_init(UDF_INIT *i, UDF_ARGS *a, char *m) {
  return init(i, a, m, false);
}
API void fp_eval_deinit(UDF_INIT *i) {
  delete reinterpret_cast<State *>(i->ptr);
}
API char *fp_eval(UDF_INIT *i, UDF_ARGS *a, char *, unsigned long *len,
                  unsigned char *null, unsigned char *err) {
  *null = 0;
  for (unsigned j = 0; j < a->arg_count; j++)
    if (!a->args[j]) {
      *null = 1;
      return nullptr;
    }
  try {
    auto &s = *reinterpret_cast<State *>(i->ptr);
    s.out = select_type(arg(a, 0), [&]<class T>() {
      return scalar<T>(arg(a, 1), a->arg_count > 2 ? arg(a, 2) : "",
                       a->arg_count > 3 ? arg(a, 3) : "", a->arg_count);
    });
    *len = static_cast<unsigned long>(s.out.size());
    return s.out.data();
  } catch (...) {
    *err = 1;
    *null = 1;
    return nullptr;
  }
}
API bool fp_reduce_init(UDF_INIT *i, UDF_ARGS *a, char *m) {
  return init(i, a, m, true);
}
API void fp_reduce_deinit(UDF_INIT *i) { fp_eval_deinit(i); }
API void fp_reduce_clear(UDF_INIT *i, unsigned char *null, unsigned char *err) {
  auto &s = *reinterpret_cast<State *>(i->ptr);
  s.values.clear();
  s.invalid = false;
  *null = 0;
  *err = 0;
}
API void fp_reduce_add(UDF_INIT *i, UDF_ARGS *a, unsigned char *,
                       unsigned char *err) {
  if (!a->args[0] || !a->args[1] || !a->args[2])
    return;
  auto &s = *reinterpret_cast<State *>(i->ptr);
  try {
    if (s.values.empty()) {
      s.fmt = arg(a, 0);
      s.op = arg(a, 1);
    }
    if (s.fmt != arg(a, 0) || s.op != arg(a, 1) || s.values.size() >= 1000000)
      throw std::invalid_argument("group");
    s.values.push_back(arg(a, 2));
  } catch (...) {
    s.invalid = true;
    *err = 1;
  }
}
API char *fp_reduce(UDF_INIT *i, UDF_ARGS *, char *, unsigned long *len,
                    unsigned char *null, unsigned char *err) {
  auto &s = *reinterpret_cast<State *>(i->ptr);
  *null = 1;
  if (s.invalid || s.values.empty())
    return nullptr;
  try {
    s.out = select_type(s.fmt, [&]<class T>() { return reduce<T>(s); });
    if (s.out.empty())
      return nullptr;
    *len = static_cast<unsigned long>(s.out.size());
    *null = 0;
    return s.out.data();
  } catch (...) {
    *err = 1;
    return nullptr;
  }
}
