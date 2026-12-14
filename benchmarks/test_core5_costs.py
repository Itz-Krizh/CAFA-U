"""Exercise offline analysis of the accepted and rejected Core V evidence."""
import json
from pathlib import Path
import tempfile
import unittest

from core5_costs import audit, gnfs_trace

HERE = Path(__file__).resolve().parent


def record(name):
    return json.loads((HERE / f'core5_pair_{name}.json').read_text())


class CostTests(unittest.TestCase):
    def test_distinct_environments(self):
        laptop = audit(record('laptop'))
        hosted = audit(record('hosted'))
        self.assertEqual(laptop['verified']['environment'], 'laptop')
        self.assertEqual(hosted['verified']['environment'], 'hosted')
        self.assertNotIn('phases', laptop)
        self.assertAlmostEqual(laptop['inner_ratio'],
                               laptop['cpu_ratio'] * laptop['occupancy_ratio_siqs_over_gnfs'])
        self.assertAlmostEqual(laptop['gnfs_minus_siqs']['wall_s'], 240.6533383)
        with self.assertRaises(ValueError):
            audit(record('laptop_preliminary'))

    def test_tampered_fields(self):
        for field in ['core_equivalents', 'system_usec', 'power_samples', 'wall_ratio']:
            data = record('laptop')
            r = data['runs'][0]
            if field == 'system_usec':
                r['cpu_delta'][field] += 100
            elif field == 'power_samples':
                r[field].pop()
            elif field == 'wall_ratio':
                data['comparison']['gnfs_over_siqs'][0]['wall_s'] = 1
            else:
                r[field] = 8
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit(data)

    def test_mixed_logs_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            (path/'summary.json').write_text(json.dumps(record('hosted')))
            with self.assertRaisesRegex(ValueError, 'different summary'):
                audit(record('laptop'), path)

    def test_cumulative_trace(self):
        saved = json.loads((HERE/'core5_hosted_phases.json').read_text())['gnfs']
        lines = []
        for p in saved['purges']:
            lines.extend([f"Lattice Sieving: Total number of relations: {p['raw']}",
                          f"{p['unique']} unique relations remain in total",
                          f"After purge, {p['rows']} relations with {p['primes']} primes remain with excess {p['excess']}"])
        lines += ['Merged matrix has 156774 rows and total weight 13542162',
                  'Total cpu/real time for bwc: 142.48/42.37',
                  'Total cpu/real time for bwc: 142.48/42.37',
                  'Total cpu/real time for sqrt: 8.86/3.24848']
        result = gnfs_trace('\n'.join(lines))
        self.assertEqual(result['purges'], saved['purges'])
        self.assertEqual(result['cumulative_timers']['bwc']['real_s'], 42.37)
        with self.assertRaises(ValueError):
            gnfs_trace('\n'.join(lines).replace('excess -61916', 'excess 0'))


if __name__ == '__main__':
    unittest.main()
