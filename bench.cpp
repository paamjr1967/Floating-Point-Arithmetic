// Windows working-set and steady-clock benchmark. Build with -O2 and no
// fast-math.
#define NOMINMAX
#include "fpa.hpp"
#include <chrono>
#include <iomanip>
#include <iostream>
#include <windows.h>

#include <psapi.h>


PROCESS_MEMORY_COUNTERS memory() {
  PROCESS_MEMORY_COUNTERS m{};
  if (!GetProcessMemoryInfo(GetCurrentProcess(), &m, sizeof(m)))
    throw std::runtime_error("GetProcessMemoryInfo");
  return m;
}
template <class T> void run(const std::string &name) {
  constexpr int count = 100000, n = 2000;
  T a("0.75"), b("1.25");
  std::vector<T> values;
  auto base = memory().WorkingSetSize;
  values.reserve(count);
  for (int i = 0; i < count; ++i)
    values.emplace_back(i % 2 ? a : b);
  auto loaded = memory().WorkingSetSize;
  std::cout << name << " C++ " << base << " " << loaded;
  auto time = [&](auto fn) {
    std::vector<double> elapsed;
    T last;
    for (int j = 0; j < 8; ++j) {
      auto start = std::chrono::steady_clock::now();
      for (int i = 0; i < n; ++i)
        last = fn(values[i]);
      double ns = std::chrono::duration<double, std::nano>(
                      std::chrono::steady_clock::now() - start)
                      .count();
      if (!last.isfinite())
        throw std::runtime_error("nonfinite");
      if (j)
        elapsed.push_back(ns / n);
    }
    std::sort(elapsed.begin(), elapsed.end());
    std::cout << " " << std::fixed << std::setprecision(2) << elapsed[3];
  };
  time([&](const T &v) { return v + a; });
  time([&](const T &v) { return v * b; });
  time([](const T &v) { return sqrt(v); });
  time([](const T &v) { return sin(v); });
  std::cout << " " << memory().PeakWorkingSetSize << "\n";
}
int main(int argc, char **argv) {
  if (argc != 2)
    return 1;
  std::string key = argv[1];
  if (key == "binary16") {
    run<fpa::binary16>(key);
    return 0;
  }
  if (key == "binary32") {
    run<fpa::binary32>(key);
    return 0;
  }
  if (key == "binary64") {
    run<fpa::binary64>(key);
    return 0;
  }
  if (key == "binary128") {
    run<fpa::binary128>(key);
    return 0;
  }
  if (key == "binary256") {
    run<fpa::binary256>(key);
    return 0;
  }
  if (key == "decimal32") {
    run<fpa::decimal32>(key);
    return 0;
  }
  if (key == "decimal64") {
    run<fpa::decimal64>(key);
    return 0;
  }
  if (key == "decimal128") {
    run<fpa::decimal128>(key);
    return 0;
  }
  return 2;
}

