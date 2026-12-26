#include "fpa.hpp"
#include <array>
#include <bit>
#include <cassert>
#include <cinttypes>
#include <complex>
#include <cstdlib>
#include <mdspan>
#include <numbers>
#include <numeric>

int main() {
  using T = fpa::binary128;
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
  static_assert(std::gcd(6, 8) == 2 && std::lcm(6, 8) == 24 &&
                std::midpoint(6, 8) == 7);
  constexpr std::uint32_t u = 8;
  static_assert(std::popcount(u) == 1 && std::countl_zero(u) == 28 &&
                std::countr_zero(u) == 3);
  static_assert(std::countl_one(u) == 0 && std::countr_one(u) == 0 &&
                std::has_single_bit(u));
  static_assert(std::bit_ceil(u + 1) == 16 && std::bit_floor(u + 1) == 8 &&
                std::bit_width(u) == 4);
  static_assert(std::rotl(u, 1) == 16 && std::rotr(u, 1) == 4 &&
                std::byteswap(u) == 0x08000000u);
  static_assert(std::bit_cast<std::uint32_t>(1.0f) == 0x3f800000u);
  using namespace std::numbers;
  constexpr auto k = pi + e + ln2 + ln10 + sqrt2 + sqrt3 + phi + egamma;
  static_assert(k > 10);
  std::complex<double> z(3, 4);
  assert(real(z) == 3 && imag(z) == 4 && abs(z) == 5 && norm(z) == 25 &&
         conj(z) * z == 25.);
  assert(abs(std::polar(abs(z), arg(z)) - proj(z)) < 1e-12);
  assert(abs(exp(log(z)) - z) < 1e-12 && abs(pow(sqrt(z), 2) - z) < 1e-12);
  assert(abs(pow(sin(z), 2) + pow(cos(z), 2) - 1.) < 1e-10);
  assert(std::div(7, 2).quot == 3 && std::ldiv(7, 2).rem == 1 &&
         std::lldiv(7, 2).quot == 3);
  assert(std::imaxdiv(7, 2).rem == 1);
  assert(std::cyl_bessel_i(0., 1.) > 0 && std::cyl_bessel_k(0., 1.) > 0);
}
