#!/usr/bin/env python3
"""Apply CAFA-U's cold-run geometry and exact sparse sieve experiments."""

import argparse
from pathlib import Path

from profile import replace_once


OPTIONS = r'''
/* CAFA-U Core V experimental settings. The standalone CLI initializes these
 * before it starts workers. Library callers retain the upstream defaults. */
#include <errno.h>
#ifdef __AVX2__
# include <immintrin.h>
#endif
static int cafa_sparse_avx2;
static uint32_t cafa_sieve_block = SIQS_SIEVE_BLOCK_SIZE;
static double cafa_fb_scale = 1.0, cafa_pair_scale = 1.0;
static uint32_t cafa_poly_cap;

static int cafa_read_setting(const char *name, double low, double high, double *result) {
  const char *text = getenv(name);
  char *end;
  double value;
  if (text == NULL) return 1;
  errno = 0;
  value = strtod(text, &end);
  if (errno || text == end || *end != '\0' || !(value >= low && value <= high)) {
    fprintf(stderr, "Core V: invalid value for %s\n", name);
    return 0;
  }
  *result = value;
  return 1;
}

int cafa_native_settings(int journaling) {
  double sparse = 0.0, block = cafa_sieve_block, cap = 0.0;
  if (!cafa_read_setting("CAFA_NATIVE_SPARSE_AVX2", 0, 1, &sparse) ||
      !cafa_read_setting("CAFA_NATIVE_BLOCK_KIB", 0, 128, &block) ||
      !cafa_read_setting("CAFA_NATIVE_FB_SCALE", 0.75, 1.25, &cafa_fb_scale) ||
      !cafa_read_setting("CAFA_NATIVE_PAIR_SCALE", 1, 8, &cafa_pair_scale) ||
      !cafa_read_setting("CAFA_NATIVE_POLYS", 1, 8000000, &cap))
    return 0;
  if (getenv("CAFA_NATIVE_BLOCK_KIB") != NULL) {
    if (block != (uint32_t)block || (block != 0 && block < 4)) {
      fprintf(stderr, "Core V: block size must be zero or a whole number of KiB from 4 to 128\n");
      return 0;
    }
    cafa_sieve_block = (uint32_t)block * 1024U;
  }
  if (sparse != (int)sparse) {
    fprintf(stderr, "Core V: sparse selector must be 0 or 1\n");
    return 0;
  }
#if !defined(__AVX2__)
  if (sparse) {
    fprintf(stderr, "Core V: this build has no AVX2 sparse sieve\n");
    return 0;
  }
#endif
  cafa_sparse_avx2 = (int)sparse;
  if (cap != (uint32_t)cap) {
    fprintf(stderr, "Core V: polynomial limit must be a whole number\\n");
    return 0;
  }
  cafa_poly_cap = (uint32_t)cap;
  if (journaling && (cafa_pair_scale != 1.0 || cafa_fb_scale != 1.0 || cafa_sparse_avx2 || cafa_poly_cap ||
                     cafa_sieve_block != SIQS_SIEVE_BLOCK_SIZE)) {
    fprintf(stderr, "Core V: experimental settings require a cold run\n");
    return 0;
  }
  if (cafa_fb_scale != 1.0 || cafa_sparse_avx2 || cafa_poly_cap || cafa_sieve_block != SIQS_SIEVE_BLOCK_SIZE)
    printf("# cafa settings block_bytes=%u sparse_avx2=%d fb_scale=%.6f poly_cap=%u\n",
           cafa_sieve_block, cafa_sparse_avx2, cafa_fb_scale, cafa_poly_cap);
  return 1;
}
'''

VECTOR = r'''
#if defined(__AVX2__) && !defined(SIQS_DEBUG)
  if (cafa_sparse_avx2) {
    /* Vectorize the bounds tests, then add only live strikes. At most
     * one strike per distinct root exists in this sparse tier. Bias both
     * sides so signed AVX2 compares implement unsigned index order. */
    const __m256i bias = _mm256_set1_epi32(INT32_MIN);
    const __m256i limit = _mm256_xor_si256(_mm256_set1_epi32((int)length), bias);
    for (; end - i >= 8; i += 8) {
      __m256i a = _mm256_loadu_si256((const __m256i *)(root1 + i));
      __m256i b = _mm256_loadu_si256((const __m256i *)(root2 + i));
      uint32_t left = (uint32_t)_mm256_movemask_ps(_mm256_castsi256_ps(
          _mm256_cmpgt_epi32(limit, _mm256_xor_si256(a, bias))));
      uint32_t right = (uint32_t)_mm256_movemask_ps(_mm256_castsi256_ps(
          _mm256_cmpgt_epi32(limit, _mm256_xor_si256(b, bias))));
      uint32_t hits = left | right;
      while (hits) {
        unsigned lane = siqs_ctz32(hits);
        uint32_t bit = UINT32_C(1) << lane;
        uint8_t weight = logp[i + lane];
        if (left & bit) siqs_sieve_add(sieve + root1[i + lane], weight);
        if (right & bit) siqs_sieve_add(sieve + root2[i + lane], weight);
        hits &= hits - 1U;
      }
    }
    for (; i < end; ++i) {
      if (root1[i] < length) siqs_sieve_add(sieve + root1[i], logp[i]);
      if (root2[i] < length) siqs_sieve_add(sieve + root2[i], logp[i]);
    }
    return;
  }
#endif
'''


def update(source, name, edit):
    path = source / name
    path.write_text(edit(path.read_text()), encoding="utf-8", newline="\n")


def siqs(text):
    anchor = "/* M1 Pro measurements with 64 KiB blocks"
    text = replace_once(text, anchor, OPTIONS + "\n" + anchor)
    # Admit a wider strip of two-prime products, keeping each endpoint
    # bounded by the same LP cutoff. No widening of the graph's label set.
    text = replace_once(text, "  p->r2_scale = policy.r2_scale;",
        """  p->r2_scale = policy.r2_scale;
  if (p->bits == 320U && policy.max_large_primes == 2 && cafa_pair_scale > 1.0) {
    p->r2_scale = cafa_pair_scale;
  }""")
    text = replace_once(text, "  p->fb_scale = policy.fb_scale;",
        """  p->fb_scale = policy.fb_scale;
  if (p->bits >= 311U && p->bits <= 330U && policy.max_large_primes == 2)
    p->fb_scale *= cafa_fb_scale;""")
    text = replace_once(text,
        """  uint32_t maximum = SIQS_SIEVE_BLOCK_SIZE, blocks;
  if (maximum == 0 || ctx->sieve_length <= maximum ||
      ctx->sieve_length < SIQS_SIEVE_BLOCK_MIN_LENGTH)""",
        """  uint32_t maximum = cafa_sieve_block, blocks;
  uint32_t minimum = maximum == SIQS_SIEVE_BLOCK_SIZE
                   ? SIQS_SIEVE_BLOCK_MIN_LENGTH : 5U * maximum / 2U;
  if (maximum == 0 || ctx->sieve_length <= maximum || ctx->sieve_length < minimum)""")
    text = replace_once(text, "ctx->block_length, (unsigned)SIQS_SIEVE_BLOCK_SIZE);",
                        "ctx->block_length, (unsigned)cafa_sieve_block);")
    text = replace_once(text, " X(worker_polynomials) X(poly_sieve_us) X(poly_search_us) X(poly_filter_us)",
                        " X(worker_polynomials) X(poly_sieve_us) X(poly_dense_us) X(poly_sparse_us) X(poly_search_us) X(poly_filter_us)")
    text = replace_once(text,
        "  uint8_t initial = siqs_sieve_byte_initial(ctx);\n  memcpy(ctx->block_root1",
        """  uint8_t initial = siqs_sieve_byte_initial(ctx);
#ifdef SIQS_TIMING
  uint64_t cafa_mark = ctx->params.bits >= SIQS_TIMING_MIN_BITS ? siqs_timing_now() : 0;
#endif
  memcpy(ctx->block_root1""")
    text = replace_once(text, "  size_t sparse_first = first + count;",
        """#ifdef SIQS_TIMING
  siqs_timing_stage(&cafa_mark, &ctx->result->profile.poly_dense_us);
#endif
  size_t sparse_first = first + count;""")
    text = replace_once(text, "\n}\n\nstatic NOINLINE void siqs_run_blocked_sieve(",
        """
#ifdef SIQS_TIMING
  siqs_timing_stage(&cafa_mark, &ctx->result->profile.poly_sparse_us);
#endif
}

static NOINLINE void siqs_run_blocked_sieve(""")
    text = replace_once(text,
        "static uint64_t siqs_polynomial_limit(const siqs_parameters_t *p) {\n  uint64_t limit;",
        """static uint64_t siqs_polynomial_limit(const siqs_parameters_t *p) {
  uint64_t limit;
  if (cafa_poly_cap != 0 && p->bits >= 311U && p->bits <= 330U && p->max_large_primes == 2)
    return cafa_poly_cap;""")
    text = replace_once(text,
        """  while (!factor_found
#ifdef DMSIQS
         && (result.distributed == NULL || !result.distributed->failed)""",
        """  while (!factor_found
         && !(cafa_poly_cap != 0 && bits >= 311U && bits <= 330U &&
              (options & SIQS_OPTION_3LP) == 0)
#ifdef DMSIQS
         && (result.distributed == NULL || !result.distributed->failed)""")
    text = replace_once(text,
        "      siqs_collection_end(ctx, target,\n                          ctx->factor_found",
        """      if (cafa_poly_cap && poly_count >= cafa_poly_cap && verbose > 1) {
        siqs_print_relation_report(ctx, target, poly_count);
        printf("# cafa prefix %llu %llu %u %u\\n", (unsigned long long)poly_count,
               (unsigned long long)siqs_accepted_originals(ctx), siqs_relation_count(ctx), target);
      }
      siqs_collection_end(ctx, target,
                          ctx->factor_found""")
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    update(args.source, "siqs.c", siqs)
    update(args.source, "siqs_sieve_kernel_inc.c", lambda text: replace_once(
        text, "  const size_t group_end = end - 3U;\n#ifdef SIQS_DEBUG",
        VECTOR + "  const size_t group_end = end - 3U;\n#ifdef SIQS_DEBUG"))
    update(args.source, "msiqs.c", lambda text: replace_once(text,
        '\n  if (journal_path != NULL) {\n    if (argc - argument > 1)',
        '\n  extern int cafa_native_settings(int journaling);\n'
        '  if (!cafa_native_settings(journal_path != NULL)) return 2;\n'
        '  if (journal_path != NULL) {\n    if (argc - argument > 1)'))


if __name__ == "__main__":
    main()
