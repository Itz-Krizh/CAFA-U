/* Exact lane and score regression for the CAFA-U sparse path. */
#include "siqs.c"

int main(void) {
  enum { LENGTH = 271872, ROOTS = 62003, OFFSET = 1, PAD = 4096 };
  static uint32_t first[ROOTS], second[ROOTS];
  static uint8_t weights[ROOTS], direct[LENGTH + PAD], vector[LENGTH + PAD], expected[LENGTH + PAD];
  uint32_t random = 111U;
  for (uint32_t i = OFFSET; i < ROOTS; ++i) {
    random = random * 1664525U + 1013904223U;
    first[i] = i % 29 ? random % 1646641U : random | (UINT32_C(1) << 31);
    random = random * 1664525U + 1013904223U;
    second[i] = random % 1646641U;
    if (second[i] == first[i]) second[i]++;
    weights[i] = (uint8_t)(1U + i % 61U);
  }
  cafa_sparse_avx2 = 0;
  siqs_sieve_one_hit_distinct(direct, LENGTH, first, second, weights, OFFSET, ROOTS, NULL);
  cafa_sparse_avx2 = 1;
  siqs_sieve_one_hit_distinct(vector, LENGTH, first, second, weights, OFFSET, ROOTS, NULL);
  for (uint32_t i = OFFSET; i < ROOTS; ++i) {
    if (first[i] < LENGTH) expected[first[i]] += weights[i];
    if (second[i] < LENGTH) expected[second[i]] += weights[i];
  }
  if (memcmp(direct, expected, LENGTH) || memcmp(vector, expected, LENGTH)) return 1;
  memset(vector, 0, sizeof(vector));
  memset(direct, 0, sizeof(direct));
  cafa_sparse_avx2 = 0;
  siqs_sieve_one_hit_distinct_sat(direct, LENGTH, first, second, weights, OFFSET, ROOTS, NULL);
  cafa_sparse_avx2 = 1;
  siqs_sieve_one_hit_distinct_sat(vector, LENGTH, first, second, weights, OFFSET, ROOTS, NULL);
  if (memcmp(direct, vector, LENGTH)) return 2;
  for (uint32_t i = LENGTH; i < sizeof(vector); ++i)
    if (vector[i]) return 3;
  puts("CAFA-U sparse scores agree in ordinary and saturated byte modes");
  return 0;
}
