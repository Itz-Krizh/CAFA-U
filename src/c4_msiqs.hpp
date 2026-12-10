#pragma once

extern "C" {
#include <siqs.h>
}

namespace c4 {
inline bool use_msiqs = false;

inline Z msiqs_split(const Z& n, unsigned threads) {
    struct Partition {
        uint32_t count = 0;
        mpz_t* factors = nullptr;

        ~Partition() {
            if (factors) gmp_siqs_free(factors, count);
        }
    } partition;
    partition.factors = gmp_siqs(n.get_mpz_t(), &partition.count, 0, 0, threads, 0);
    if (!partition.factors || !partition.count) {
        throw std::runtime_error("msiqs returned an empty partition");
    }

    Z product = 1;
    Z divisor = 0;
    for (uint32_t i = 0; i < partition.count; ++i) {
        Z factor(partition.factors[i]);
        if (factor <= 1 || factor > n) {
            throw std::runtime_error("msiqs returned an invalid factor");
        }
        product *= factor;
        if (divisor == 0 && factor < n) divisor = factor;
    }
    if (product != n) {
        throw std::runtime_error("msiqs partition does not reconstruct the input");
    }
    return divisor;
}
}
