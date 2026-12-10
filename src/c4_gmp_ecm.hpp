#pragma once

#include <atomic>
extern "C" {
#include <ecm.h>
}

namespace c4 {

inline bool gmp_curves_explicit = false;
inline constexpr Stage gmp_schedule[] = {
    {2500, 400000}, {11000, 1500000}, {40000, 8000000}
};

struct GmpEcmParams {
    ecm_params params;

    GmpEcmParams() { ecm_init(params); }
    ~GmpEcmParams() { ecm_clear(params); }
    GmpEcmParams(const GmpEcmParams&) = delete;
    GmpEcmParams& operator=(const GmpEcmParams&) = delete;
};

inline Z gmp_campaign(const Z& n, Stage stage, unsigned count,
                      unsigned offset, unsigned threads, Stats& s) {
    const auto start = std::chrono::steady_clock::now();
    ++campaigns;
    gmp_randclass rng(gmp_randinit_mt);
    rng.seed(n + 20261204);
    for (unsigned i = 0; i < offset; ++i) rng.get_z_range(n - 6);
    std::vector<Z> sigmas(count), factors(count);
    for (Z& sigma : sigmas) sigma = rng.get_z_range(n - 6) + 6;
    std::vector<int> results(count);
    std::atomic<bool> stop{false};

    // GMP-ECM owns its curve state. Each call uses separate parameters,
    // mutable input storage, and a pre-generated sigma.
    #pragma omp parallel for schedule(dynamic, 1) num_threads(threads) if(threads > 1)
    for (int i = 0; i < int(count); ++i) {
        if (stop.load(std::memory_order_relaxed)) continue;
        GmpEcmParams curve;
        curve.params->param = ECM_PARAM_SUYAMA;
        mpz_set(curve.params->sigma, sigmas[i].get_mpz_t());
        mpz_set_ui(curve.params->B2, stage.b2);
        Z input = n;
        const int rc = ecm_factor(factors[i].get_mpz_t(), input.get_mpz_t(),
                                  stage.b1, curve.params);
        if (rc > 0 && proper(factors[i], n) && n % factors[i] == 0) {
            results[i] = rc + 1;
            stop.store(true, std::memory_order_relaxed);
        } else {
            results[i] = rc < 0 ? rc : 1;
        }
    }

    Z divisor = 0;
    for (unsigned i = 0; i < count; ++i) {
        if (results[i] < 0) throw std::runtime_error("GMP-ECM curve failed");
        if (results[i] == 0) continue;
        ++s.curves;
        ++curves_completed;
        if (results[i] == 3) {
            ++s.stage2_hits;
            ++stage2_success;
        }
        if (results[i] > 1 && divisor == 0) divisor = std::move(factors[i]);
    }
    ecm_ns += std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::steady_clock::now() - start).count();
    return divisor;
}
}
