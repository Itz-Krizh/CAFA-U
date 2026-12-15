/* Differential test for the pinned msiqs emitter with CAFA-U 2LP packets. */
#include "siqs.c"

static uint32_t rng = 123456789U;
static uint32_t pick(uint32_t m) {
  rng = rng * 1664525U + 1013904223U;
  return rng % m;
}

int main(void) {
  const uint32_t lengths[] = {1, 17, 271872, 524288};
  for (unsigned t = 0; t < 50000; ++t) {
    uint32_t L = lengths[t % 4];
    uint32_t p = 2 * L + 1 + 2 * pick(1000000);
    uint32_t gap = 1 + pick(p/2);
    uint32_t a = pick(p), c[4], tag = pick(8192);
    if (t % 7 == 0) gap = L;
    if (t % 11 == 0) gap = L > 1 ? L-1 : 1;
    if (t % 13 == 0) a = p-gap;
    if (t % 17 == 0) a = L-1;
    if (t % 19 == 0) tag = 8191;
    for (unsigned j = 0; j < 4; ++j) c[j] = pick(p);
    uint32_t hits[16][2], *out[16];
    for (unsigned g = 0; g < 16; ++g) out[g] = hits[g];
    siqs_window_emit_prime(out, L, p, a, p-gap, c[0], c[1], c[2], c[3], tag);
    for (unsigned g = 0; g < 16; ++g) {
      uint64_t r = a;
      for (unsigned j = 0; j < 4; ++j)
        if ((g >> j) & 1U) r += c[j];
      unsigned n = 0;
      for (unsigned j = 0; j < 2; ++j) {
        uint32_t x = (uint32_t)((r + j*gap) % p);
        if (x < L) {
          if (hits[g]+n >= out[g] || hits[g][n] != ((x << 13) | tag)) return 1;
          ++n;
        }
      }
      if (out[g] != hits[g]+n) return 2;
    }
  }
  puts("800000 window states match direct modular arithmetic");
  return 0;
}
