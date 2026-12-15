#!/usr/bin/env python3
"""Build a standalone Core V 2LP experiment from pinned, instrumented msiqs.

The Gray anchor and emission algorithm are Dana Jacobsen's MIT msiqs code.
CAFA-U adds prime-preserving packets, weight runs and a 2LP resieve.
Apply after core5-native/profile.py and tune.py. No production changes.
"""
from pathlib import Path
import argparse


def patch(source):
    def edit(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError(f"expected one pinned source fragment near {old[:70]!r}")
        source = source.replace(old, new, 1)

    def section(start, end, replacement):
        a = source.index(start)
        b = source.index(end, a)
        edit(source[a:b], replacement)

    edit('int cafa_native_settings(int journaling) {',
         'int cafa_native_settings(int journaling) {\n  if (journaling) return 0;')
    edit('  size_t size, capacity;\n} siqs_window_hits_t;',
         '''  size_t size, capacity;
  /* Up to 256 distinct byte weights plus at most 8 extra splits. */
  uint32_t ends[264];
} siqs_window_hits_t;''')
    edit('  uint32_t first, low_gray;', '''  uint32_t first, low_gray;
  uint32_t runs, start[265];''')
    section('  /* Ordinary resieve needs both explicit roots.', '  while (first < upper) {',
            '''  /* This experimental build only windows ordinary 2LP families.
   * A word holds a 19-bit coordinate and a 13-bit offset inside a run. */
  if (ctx->residual_first || ctx->params.max_large_primes != 2 ||
      ctx->params.bits != 320U || poly->q_count < 5U ||
      !length || length > (1U << 19) || end > 65536U ||
      !ctx->last_single_root_prime || ctx->last_single_root_prime > length)
    return;
  /* p >= 2L ensures that a wrapped second root cannot hide a first hit. */
  uint64_t cutoff = (uint64_t)length * 2U;
''')
    edit('  /* In the suffix, root1 tracks', r'''  window->runs = 0;
  for (uint32_t i = first; i < end; ) {
    if (window->runs == 264U) return;
    window->start[window->runs++] = i;
    uint32_t next = i + 1U;
    while (next < end && next - i < 8192U &&
           ctx->sieve_logp[next] == ctx->sieve_logp[i])
      ++next;
    i = next;
  }
  window->start[window->runs] = end;
  static unsigned seen;
  if (!__atomic_exchange_n(&seen, 1U, __ATOMIC_RELAXED))
    fprintf(stderr, "# cafa window 16 first %u end %u runs %u length %u\n",
            first, end, window->runs, length);
  /* In the suffix, root1 tracks''')

    begin = source.index('static INLINE uint32_t *siqs_window_append')
    finish = source.index('static NOINLINE void siqs_build_window_hits', begin)
    emit = source[begin:finish]
    if emit.count('uint8_t weight') != 2:
        raise ValueError("unexpected hit emitter")
    edit(emit, emit.replace('uint8_t weight', 'uint32_t offset')
         .replace('position << 8U', 'position << 13U').replace('weight', 'offset'))
    section('  uint32_t i = window->first;\n  for (unsigned g', '  window->valid = 1;',
            '''  for (unsigned g = 0; g < SIQS_WINDOW_STATES; ++g)
    window->lists[g].size = 0;
  for (uint32_t k = 0; k < window->runs; ++k) {
    uint32_t base = window->start[k], stop = window->start[k+1];
    uint32_t *out[SIQS_WINDOW_STATES];
    for (unsigned g = 0; g < SIQS_WINDOW_STATES; ++g)
      out[g] = siqs_window_reserve(&window->lists[g], 2U * (stop - base));
    for (uint32_t i = base; i < stop; ++i)
      siqs_window_emit_prime(out, length, primes[i], root1[i], root2[i],
                             c0[i], c1[i], c2[i], c3[i], i - base);
    for (unsigned g = 0; g < SIQS_WINDOW_STATES; ++g) {
      siqs_window_hits_t *list = &window->lists[g];
      list->size = (size_t)(out[g] - list->hits);
      list->ends[k] = (uint32_t)list->size;
    }
  }
''')
    section('  size_t count = list->size;\n  if (ctx->params.sieve_saturating)',
            '\n}\n#endif\n\n/* Bound |Q|', '''  uint32_t j = 0;
  for (uint32_t k = 0; k < window->runs; ++k) {
    uint8_t weight = ctx->sieve_logp[window->start[k]];
    uint32_t stop = list->ends[k];
    if (ctx->params.sieve_saturating) {
      for (; j < stop; ++j)
        siqs_sieve_add_sat(sieve + (hits[j] >> 13U), weight);
    } else {
      for (; j < stop; ++j)
        siqs_sieve_add(sieve + (hits[j] >> 13U), weight);
    }
  }''')
    edit('static int siqs_mpz_to_u64(const mpz_t n, uint64_t *value) {', '''
#if !SIQS_ONE_HIT_WINDOWS
#error "Core V requires the PSIQS window machinery"
#endif
static NOINLINE void cafa_resieve_window(siqs_ctx_t *ctx) {
  if (!ctx->candidate_count) return;
  const siqs_root_window_t *w = &ctx->root_window;
  const siqs_window_hits_t *list = &w->lists[w->low_gray];
  uint32_t j = 0;
  for (uint32_t k = 0; k < w->runs; ++k) {
    uint32_t base = w->start[k];
    for (; j < list->ends[k]; ++j) {
      uint32_t hit = list->hits[j], pos = hit >> 13U;
      uint32_t c = ctx->candidate_wide ? ctx->candidate_at_wide[pos]
                                       : ctx->candidate_at[pos];
      if (c) siqs_add_hit(ctx, c - 1U, base + (hit & 8191U));
    }
  }
}

static int siqs_mpz_to_u64(const mpz_t n, uint64_t *value) {''')
    edit('''  siqs_resieve_candidates(ctx, ctx->params.sieve_start,
                          ctx->params.fb_size);''', '''  uint32_t first = ctx->root_window.first;
  siqs_resieve_candidates(ctx, ctx->params.sieve_start,
                          first ? first : ctx->params.fb_size);
  if (first) cafa_resieve_window(ctx);''')
    return source


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    path = parser.parse_args().source / "siqs.c"
    path.write_text(patch(path.read_text()))
