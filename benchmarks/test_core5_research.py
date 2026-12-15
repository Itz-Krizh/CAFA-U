"""Offline regression checks for the 320-bit development screens. No solver calls."""
import importlib.util
import itertools
import json
from pathlib import Path
import unittest

from core5_window_screen import summarize

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location(
    'core5_replay', HERE.parent/'experiments'/'core5-pilot'/'replay.py')
rp = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rp)


def data(stem):
    return json.loads((HERE / ('core5_' + stem + '.json')).read_text())


class ResearchTests(unittest.TestCase):
    def test_reference(self):
        evidence = data('laptop_phases')
        qs = evidence['siqs']
        self.assertEqual(qs['originals'] - qs['rank'], qs['lp_free'])
        self.assertEqual(qs['smooth']+qs['one_lp']+qs['two_lp'], qs['originals'])
        self.assertEqual(len(qs['progress']), 27)
        self.assertEqual(qs['collection_s'], 408.8)
        self.assertEqual(len(evidence['gnfs']['purges']), 7)

    def test_window_review(self):
        result = data('window_laptop')
        rows = result['trials']
        self.assertEqual(summarize(rows), result)
        self.assertFalse(result['advance_to_full'])
        rows[1]['counts']['smooth'] += 1
        with self.assertRaises(ValueError):
            summarize(rows)

    def test_power_gate(self):
        rows = data('window_laptop')['trials']
        for row in rows[1:3]:
            row.update(wall_s=1, cpu_s=1)
        self.assertTrue(summarize(rows)['advance_to_full'])
        rows[0]['ac_without_saver'] = False
        self.assertFalse(summarize(rows)['advance_to_full'])

    def test_graph_against_independent_binary_elimination(self):
        # Loops, duplicate edges, a triangle, dangling paths and two components.
        pieces = [[(1, 1), (1, 11)], [(11, 13)], [(1, 13), (11, 13)],
                  [(13, 17)], [(19, 23)], [(23, 29), (29, 19)]]
        groups = [(pieces[i], pieces[i+1]) for i in range(0, 6, 2)]
        full = [part for f in sorted(groups, key=rp.pilot_key) for part in f]
        small = [part for f in rp.compact(groups, 7) for part in f]
        for mask in range(1 << len(full)):
            selected = [i for i in range(len(full)) if (mask >> i) & 1]
            edges = [e for i in selected for e in full[i]]
            pivots = {}
            for a, b in edges:
                row = (1 << a) ^ (1 << b)
                while row:
                    k = row.bit_length()
                    if k not in pivots:
                        pivots[k] = row
                        break
                    row ^= pivots[k]
            self.assertEqual(rp.eliminate(edges)['rank'], len(pivots))
            self.assertEqual(rp.measure(small[i] for i in selected), rp.eliminate(edges))

    def test_upper_bound_by_exhaustion(self):
        block = data('pilot_graph')['families'][:rp.GROUP]
        upper = rp.optimistic_bound([block])
        pilots = [f[0] for f in block]
        exact = max(rp.measure(pilots + list(extra))['lp_free'] for extra in
                    itertools.combinations([f[1] for f in block], rp.GROUP//2))
        self.assertLessEqual(exact, upper)

    def test_replay(self):
        observed = rp.replay(data('pilot_graph'))
        saved = data('pilot_laptop')
        self.assertTrue(observed['exploratory'])
        self.assertFalse(observed['advance_to_online'])
        for a, b in zip(observed['halves'], saved['halves']):
            self.assertAlmostEqual(a.pop('pilot_tail_correlation'), b.pop('pilot_tail_correlation'))
        self.assertEqual(observed, saved)

    def test_reject_incomplete_or_mislabeled_checkpoint(self):
        header = '# siqs 2-LP, policy [311-330], q 12, FB 62334, M 135936\n# siqs mult 1, pmax 7\n'
        progress = '# siqs 15s of est 9m. 1/62431 LP-free, 1 orig, 2048 polys.\n'
        with self.assertRaisesRegex(ValueError, 'boundary'):
            rp.parse(header + '# pilot 1 2\n# edge 1 1\n' + progress, True)
        with self.assertRaisesRegex(ValueError, 'disagrees'):
            rp.parse(header + '# pilot 1 1\n# edge 1 11\n' + progress, True)


if __name__ == '__main__':
    unittest.main()
