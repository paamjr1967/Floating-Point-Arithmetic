// Read format and two fixed-width hexadecimal words. Output raw results and
// numeric re-encoding.
#include "fpa.hpp"
#include <cassert>
#include <iostream>

template <class T>
void exercise(const std::string &left, const std::string &right, int n) {
  T x = T::from_hex(left), y = T::from_hex(right);
  assert(x.hex() == left && y.hex() == right);
  assert((x & -1).hex() == left && (0 ^ x).hex() == left &&
         ((x | 0).hex() == left));
  assert((~~x).hex() == left && x.rotl(n).rotr(n).hex() == left);
  assert((x << T::width).bits().none() && (x >> T::width).bits().none());
  auto copy = x;
  copy = y;
  assert(copy.hex() == right);
  if (x.isfinite() && x != 0)
    assert(T(x.str()).hex() == left);
  std::cout << (x & y).hex() << " " << (x | y).hex() << " " << (x ^ y).hex()
            << " " << (~x).hex() << " " << (x << n).hex() << " "
            << (x >> n).hex() << " " << x.rotl(n).hex() << " "
            << x.rotr(n).hex() << " " << x.byteswap().hex() << " "
            << x.popcount() << " "
            << (x.isnan()   ? "nan"
                : x.isinf() ? signbit(x) ? "-inf" : "inf"
                            : x.str())
            << "\n";
}
int main() {
  std::ios::sync_with_stdio(false);
  std::cin.tie(nullptr);
  std::string fmt, a, b;
  int n;
  while (std::cin >> fmt >> a >> b >> n) {
    if (fmt == "binary16")
      exercise<fpa::binary16>(a, b, n);
    else if (fmt == "binary32")
      exercise<fpa::binary32>(a, b, n);
    else if (fmt == "binary64")
      exercise<fpa::binary64>(a, b, n);
    else if (fmt == "binary128")
      exercise<fpa::binary128>(a, b, n);
    else if (fmt == "binary256")
      exercise<fpa::binary256>(a, b, n);
    else if (fmt == "decimal32")
      exercise<fpa::decimal32>(a, b, n);
    else if (fmt == "decimal64")
      exercise<fpa::decimal64>(a, b, n);
    else if (fmt == "decimal128")
      exercise<fpa::decimal128>(a, b, n);
    else
      return 1;
  }
}
