"""Contract tests. Synthetic accounting fields here are fixtures only."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from core5_review_pair import review
from core5_pair import run

HERE = Path(__file__).resolve().parent


def fixture():
    n = (HERE/'core5_sub100_development.txt').read_text().strip()
    factors = json.loads((HERE/'core5_dev_lucas.json').read_text())['factors']
    limits = dict(affinity=list(range(8)), cpu_max=['800000','100000'],
                  memory_max=str(8 << 30), swap_max='0',cpu='256V')
    power = dict(ac='Online',plan='test',cpu='256V')
    meta = dict(hosted=False, n=n, order=['gnfs','siqs'],threads=8,limits=limits,
                budget_s=1500,power=power)
    rows = [dict(engine=engine, status='verified', eligible=True,returncode=0,exit_code=0,
                 factors=factors, limits=limits.copy(),power_samples=[[0,power]],
                 engine_s=100,wall_s=101,cpu_s=400,cpu_delta={'usage_usec':400000000},
                 memory_peak_bytes=100,peak_method='cgroup') for engine in meta['order']]
    return dict(machine=meta,runs=rows)


class PairTests(unittest.TestCase):
    def test_parser(self):
        f = fixture()
        n = int(f['machine']['n'])
        expected = sorted(map(int, f['runs'][0]['factors']))
        text = ' '.join(map(str,expected))
        self.assertEqual(run.factors('gnfs','diagnostic\n'+text+'\n',n),expected)
        self.assertEqual(run.factors('siqs',str(n)+': '+text,n),expected)
        self.assertEqual(run.factors('gnfs',text+'\nfailed',n),[])
        self.assertEqual(run.factors('siqs',str(n+1)+': '+text,n),[])

    def test_same_limits(self):
        with patch.object(run.os,'getuid',return_value=1000,create=True), \
             patch.object(run.os,'getgid',return_value=1000,create=True):
            commands = [run.container('digest','exe','work','name',8,e,123)
                        for e in ['gnfs','siqs']]
        self.assertEqual(commands[0][:-3],commands[1][:-3])
        self.assertEqual(commands[0][-2:],commands[1][-2:])

    def test_comparison(self):
        f = fixture()
        self.assertEqual(review(f)['gnfs_divided_by_siqs'][0]['wall_s'],1)
        self.assertEqual(review(f)['laptop_sub100'],[])
        self.assertEqual(run.compare(f['runs'][:1],f['machine']['order'])['status'],
                         'incomplete or unmatched')

    def test_reject_ineligible(self):
        for key, value in [('eligible',False), ('factors',['1','2']), ('power_samples',[]),
                           ('exit_code',1), ('status','timeout'), ('cpu_s',1),
                           ('wall_s',1800),('limits',{})]:
            with self.subTest(field=key):
                f=fixture()
                f['runs'][0][key]=value
                with self.assertRaises(ValueError):
                    review(f)


if __name__ == '__main__':
    unittest.main()
