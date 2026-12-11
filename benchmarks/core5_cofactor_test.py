import math
import unittest

from core5_opencl_relations import PRIME_WITNESS_LIMIT, is_prime
from core5_opencl_polynomial import factor_base, polynomial_from_roots, polynomial_prime_target, polynomial_terms
from core5_relation_yield import (analyze_matrix, batch_divisors, batch_prime_product, cofactor_screen,
                                 peel_singletons, single_large_prime_screen, try_dependency_split)
from core5_siqs_sprint import N


class CofactorTests(unittest.TestCase):
    def test_batch_residue_filter_preserves_divisors_of_norms(self):
        for modulus in (143, 5 * 143):
            bound, ceiling = 5, 41
            values = [abs(x * x - modulus) for x in range(1, 80)]
            all_primes = batch_prime_product(modulus, bound, ceiling, False)
            residues = batch_prime_product(modulus, bound, ceiling, True)
            self.assertLess(residues, all_primes)
            self.assertEqual(batch_divisors(values, residues), batch_divisors(values, all_primes))

    def test_prime_prefilter_preserves_splits_and_hit_counts(self):
        values = {0: 1, 1: 97, 2: 101 * 103, 3: 101 * 103 * 107, 4: 101 * 211, 5: 211}
        prime_product = math.prod((97, 101, 103))
        exponent = math.lcm(*range(1, 64))
        reference = cofactor_screen(values, 89, prime_product, exponent)
        filtered = cofactor_screen(values, 89, prime_product, exponent, prime_filter_above=103)
        self.assertEqual(filtered, reference)
        self.assertEqual(set(filtered[0]), set(values))

    def test_prime_range_and_wide_single_prime(self):
        self.assertFalse(is_prime(318665857834031151167461))
        with self.assertRaises(ValueError):
            is_prime(PRIME_WITNESS_LIMIT)
        self.assertEqual(single_large_prime_screen({0: 1, 1: 101, 2: 121, 3: 10009}, 100),
                         {0: (), 1: (101,)})

    def test_filter_and_independent_square_dependency(self):
        partials = [(23,), (23,), (53,)]
        relations = [(10, {23: 1}), (32, {23: 1}), (19, {53: 1})]
        survivors = peel_singletons(partials)
        self.assertEqual(survivors, [0, 1])
        self.assertEqual(try_dependency_split(77, [relations[i] for i in survivors]), ([7, 11], 1))
        factors, stats = analyze_matrix(77, relations, partials)
        self.assertEqual(factors, [7, 11])
        self.assertEqual(stats["active_columns"], 1)
        self.assertEqual(stats["after_all_column_peel"], 2)

    def test_factor_base_singletons_supply_independent_pivots(self):
        relations = [(10, {23: 1}), (19, {53: 1})]
        factors, stats = analyze_matrix(77, relations, [(), ()])
        self.assertEqual(factors, [])
        self.assertEqual(stats, {"after_singleton_peel": 2, "active_columns": 2,
                                 "after_all_column_peel": 0, "square_dependencies": 0, "rank": 2})

    def test_centered_polynomial_families_are_disjoint_and_certified(self):
        size = 262144
        target = polynomial_prime_target(size, 12)
        base = factor_base(70000)
        families = []
        for offset in (0, 12):
            a, terms = polynomial_terms(base, offset, target, 12)
            families.append({p for p, _ in terms})
            (_, twice_b, c), entries = polynomial_from_roots(base, size, 511, offset, target, 12)
            b = twice_b // 2
            self.assertEqual(a * c, b * b - N)
            for p, first, second, _ in entries:
                for pos in (first, second):
                    x = pos - size // 2
                    self.assertEqual(((a * x + twice_b) * x + c) % p, 0)
        self.assertFalse(families[0] & families[1])


if __name__ == "__main__":
    unittest.main()
