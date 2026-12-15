"""Instrument only the synthetic 320-bit 2LP prefix build of Dana Jacobsen's msiqs.

Record the LP graph and the pilot boundary at the coordinator. No factor-base
exponents, polynomial coefficients or square roots are exported.
"""
import argparse
from pathlib import Path


def edit(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f"unexpected msiqs source near {before!r}")
    return text.replace(before, after)


def instrument(directory):
    source = directory / 'siqs.c'
    text = edit(source.read_text(), 'int cafa_native_settings(int journaling) {',
                '''int cafa_native_settings(int journaling) {
  if (journaling || !getenv("CAFA_NATIVE_POLYS")) return 0;''')
    source.write_text(text)
    source = directory / 'psiqs_inc.c'
    text = edit(source.read_text(), '  uint32_t family_polynomials;',
                '''  uint32_t pilot_count;
  uint32_t family_polynomials;''')
    text = edit(text, '    worker->family_polynomials++;', '''    worker->family_polynomials++;
    if (worker->family_polynomials == 256U)
      worker->pilot_count = ctx->raw_count;''')
    text = edit(text, '  master->total_candidates += ctx->total_candidates;',
                r'''  /* Only the coordinator emits data. Capture a whole family while
   * its owner is parked, before any relations are merged or recycled. */
  if (ctx->params.bits == 320U && ctx->params.max_large_primes == 2) {
    if (worker->polynomials != 2048U || worker->family_polynomials != 2048U ||
        worker->pilot_count > ctx->raw_count)
      croak("CAFA pilot requires complete q=12 families");
    printf("# pilot %u %u\n", worker->pilot_count, ctx->raw_count);
    for (uint32_t j = 0; j < ctx->raw_count; ++j) {
      const siqs_raw_relation_t *edge = ctx->raw[j];
      printf("# edge %llu %llu\n", (unsigned long long)edge->lp1,
             (unsigned long long)edge->lp2);
    }
  }
  master->total_candidates += ctx->total_candidates;''')
    source.write_text(text)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    instrument(parser.parse_args().directory)
