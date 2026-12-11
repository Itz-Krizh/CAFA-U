#!/usr/bin/env python3
"""Add Windows clocks and live collection counters to the pinned MIT SIQS source."""

import argparse
from pathlib import Path


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"unexpected upstream source near {old[:60]!r}")
    return text.replace(old, new, 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    path = args.source / "siqs.c"
    text = path.read_text()
    wall = """#ifdef _WIN32
# define WIN32_LEAN_AND_MEAN
# include <windows.h>

static INIT_ONCE cafa_timer_once = INIT_ONCE_STATIC_INIT;
static LARGE_INTEGER cafa_frequency;

static BOOL CALLBACK cafa_init_timer(PINIT_ONCE once, PVOID parameter, PVOID *context) {
  (void)once;
  (void)parameter;
  (void)context;
  return QueryPerformanceFrequency(&cafa_frequency);
}

static uint64_t siqs_timing_now(void) {
  LARGE_INTEGER frequency;
  LARGE_INTEGER counter;
  if (!InitOnceExecuteOnce(&cafa_timer_once, cafa_init_timer, NULL, NULL))
    croak("SIQS timing: QueryPerformanceFrequency failed\\n");
  frequency = cafa_frequency;
  if (!QueryPerformanceCounter(&counter))
    croak("SIQS timing: QueryPerformanceCounter failed\\n");
  return (uint64_t)(counter.QuadPart / frequency.QuadPart) * UINT64_C(1000000)
       + (uint64_t)((counter.QuadPart % frequency.QuadPart) * UINT64_C(1000000)
                    / frequency.QuadPart);
}
#else
"""
    text = replace_once(text, "static uint64_t siqs_timing_now(void) {", wall + "static uint64_t siqs_timing_now(void) {")
    text = replace_once(text, "static uint64_t siqs_timing_elapsed(uint64_t start) {",
                        "#endif\nstatic uint64_t siqs_timing_elapsed(uint64_t start) {")
    cpu = """#ifdef _WIN32
static uint64_t siqs_timing_cpu_now(void) {
  FILETIME creation, exit, kernel, user;
  if (!GetThreadTimes(GetCurrentThread(), &creation, &exit, &kernel, &user))
    croak("SIQS timing: GetThreadTimes failed\\n");
  return ((((uint64_t)kernel.dwHighDateTime << 32) | kernel.dwLowDateTime)
        + (((uint64_t)user.dwHighDateTime << 32) | user.dwLowDateTime)) / 10U;
}
#else
"""
    text = replace_once(text, "static uint64_t siqs_timing_cpu_now(void) {", cpu + "static uint64_t siqs_timing_cpu_now(void) {")
    text = replace_once(text, "static void siqs_timing_stage(uint64_t *start, uint64_t *total) {",
                        "#endif\nstatic void siqs_timing_stage(uint64_t *start, uint64_t *total) {")
    where = '  printf("# siqs ");\n  siqs_print_progress_time(elapsed);'
    profile = r"""
#ifdef SIQS_TIMING
  if (ctx->params.bits >= SIQS_TIMING_MIN_BITS) {
    const siqs_profile_t *p = &ctx->result->profile;
    printf("# cafa profile %.3f %llu %llu %u %u", elapsed,
           (unsigned long long)poly_count, (unsigned long long)originals, full, target);
#define CAFA_PRINT_FIELD(name) printf(" " #name "=%llu", (unsigned long long)p->name);
    SIQS_PROFILE_FIELDS(CAFA_PRINT_FIELD)
#undef CAFA_PRINT_FIELD
    printf(" splitter_us=%llu primality_us=%llu\n",
           (unsigned long long)ctx->result->cofactor_time,
           (unsigned long long)ctx->result->primality_time);
    fflush(stdout);
  }
#endif
"""
    text = replace_once(text, where, profile + where)
    path.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
