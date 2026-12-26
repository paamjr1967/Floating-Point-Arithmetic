// Read format and two fixed-width words. Output words for test_formats.py.
#include "extended.hpp"
#include <cassert>
#include <iostream>
#include <utility>

template <class T> void run(const std::string &left, const std::string &right) {
  const T a = T::from_hex(left), b = T::from_hex(right), x = abs(a);
  assert(a.hex() == left && b.hex() == right);
  auto show = [](const T &v) { std::cout << v.hex() << ' '; };
  for (const T &v : {a + b, a - b, a * b, a / b, floor_div(a, b), a % b,
                     fmod(a, b), remainder(a, b), sqrt(x), T(a.str()),
                     midpoint(a, b), nextafter(a, b)})
    show(v);
  // The same magnitude limit as abs(a._magnitude()) < 200 in Python.
  const double scale = T::radix == 2 ? 1 : 3.321928094887362;
  const auto e = double(a.exponent() + (T::radix == 2)) * scale;
  const T z = e < 200 && e > -200 ? a : T("0.5");
  for (const T &v : {exp(z), log(fabs(z)), sin(z), atan2(z, T("0.75")), erf(z),
                     fpa::numbers<T>::pi})
    show(v);
  std::cout << '\n';
}
template <int K>
bool select(const std::string &f, const std::string &a, const std::string &b) {
  const auto width = std::to_string(K);
  if (f == "binary" + width)
    return run<fpa::binary<K>>(a, b), true;
  if constexpr (K >= 32 && K <= 864)
    if (f == "decimal" + width)
      return run<fpa::decimal<K>>(a, b), true;
  return false;
}
int main() {
  std::string f, a, b;
  while (std::cin >> f >> a >> b) {
    const bool found = [&]<int... I>(std::integer_sequence<int, I...>) {
      return select<16>(f, a, b) || (select<32 * (I + 1)>(f, a, b) || ...);
    }(std::make_integer_sequence<int, 32>{});
    if (!found)
      return 1;
  }
}
