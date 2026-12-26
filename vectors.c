/* Optional independent decimal fixtures. GCC on a little-endian BID target. */
#include <stdio.h>
#if !defined(__DECIMAL_BID_FORMAT__) ||                                        \
    __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error "The reference fixture requires a little-endian GCC BID target."
#endif
static void show(const char *name, const char *text, const void *p, int n) {
  const unsigned char *s = p;
  printf("%s %s ", name, text);
  while (n)
    printf("%02x", s[--n]);
  puts("");
}
#define VECTOR(T, L, V)                                                        \
  do {                                                                         \
    T x = V;                                                                   \
    show(#T, L, &x, sizeof(x));                                                \
  } while (0)
int main(void) {
  VECTOR(_Decimal32, "1.25", 1.25DF);
  VECTOR(_Decimal32, "-0.00", -0.00DF);
  VECTOR(_Decimal32, "9.999999e96", 9.999999e96DF);
  VECTOR(_Decimal32, "1e-101", 1.e-101DF);
  VECTOR(_Decimal32, "8388608", 8388608.e0DF);
  VECTOR(_Decimal64, "1.25", 1.25DD);
  VECTOR(_Decimal64, "-0.00", -0.00DD);
  VECTOR(_Decimal64, "9.999999999999999e384", 9.999999999999999e384DD);
  VECTOR(_Decimal64, "1e-398", 1.e-398DD);
  VECTOR(_Decimal64, "9007199254740992", 9007199254740992.e0DD);
  VECTOR(_Decimal128, "1.25", 1.25DL);
  VECTOR(_Decimal128, "-0.00", -0.00DL);
  VECTOR(_Decimal128, "9.999999999999999999999999999999999e6144",
         9.999999999999999999999999999999999e6144DL);
  VECTOR(_Decimal128, "1e-6176", 1.e-6176DL);
  VECTOR(_Decimal128, "1234567890123456789012345678901234",
         1234567890123456789012345678901234.e0DL);
}
