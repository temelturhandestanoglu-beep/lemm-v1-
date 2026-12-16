import io
import unittest
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

import timing


def row(mode='classic', count=4):
    prep = 1200 if mode in ('staged','partial','filtered','indexed') else 0
    return (f'PGP_RUN mode={mode} count={count} prep_ns={prep} first_ns=500 '
            'live_ns=1900 cpu_cycles=24588').encode('ascii')


class Timing(unittest.TestCase):
    def test_indexed_sampling(self):
        orders=timing.orders(timing.INDEX)
        self.assertEqual(timing.INDEX,('classic','filtered','indexed'))
        self.assertEqual(len(orders),12)
        for position in zip(*orders):
            self.assertEqual(Counter(position),dict.fromkeys(timing.INDEX,4))
        self.assertEqual(timing.parse(row('indexed'),'indexed',4).total_ns,3100)
        with self.assertRaises(ValueError):
            timing.parse(row('classic').replace(b'classic',b'indexed'),'indexed',4)
        a=timing.Reading(0,400,1000,4000)
        b=timing.Reading(1000,100,200,2400)
        c=timing.Reading(900,40,80,1800)
        trials=[dict(classic=a,filtered=b,indexed=c) for _ in orders]
        out=timing.stats(trials,'indexed',timing.INDEX,baseline='filtered')
        self.assertAlmostEqual(out['paired_live_delta_pct'],-60)
        self.assertAlmostEqual(out['paired_cycles_delta_pct'],-25)
        with self.assertRaises(ValueError):
            timing.stats(trials,'indexed',timing.INDEX,baseline='partial')

    def test_filtered_does_not_hide_preparation(self):
        self.assertEqual(len(timing.orders(timing.FILTER)),12)
        self.assertEqual(timing.parse(row('filtered'),'filtered',4).total_ns,3100)
        with self.assertRaises(ValueError):
            timing.parse(row('classic').replace(b'classic',b'filtered'),'filtered',4)

    def test_staged_control(self):
        modes=('classic','partial','staged')
        self.assertEqual(len(timing.orders(modes)),12)
        self.assertEqual(timing.parse(row('staged'),'staged',4).total_ns,3100)
        with self.assertRaises(ValueError):
            timing.parse(row('staged').replace(b'prep_ns=1200',b'prep_ns=0'),'staged',4)
        trials=[dict(classic=timing.Reading(0,200,1000,3000),
                     staged=timing.Reading(800,100,200,2900),
                     partial=timing.Reading(600,100,100,1000)) for _ in timing.orders(modes)]
        self.assertEqual(timing.stats(trials,'staged',modes)['paired_total_delta_pct'],0)
        with self.assertRaises(ValueError):
            timing.stats(trials,'staged')
    def test_balanced_pairs(self):
        orders = timing.orders()
        self.assertEqual(orders[:6], orders[6:][::-1])
        self.assertEqual(len(set(orders)), 6)
        for position in zip(*orders):
            self.assertEqual(Counter(position), dict.fromkeys(timing.MODES, 4))

    def test_one_row_only_with_diagnostics(self):
        data = b'PGP_DEVICE tier=10\r\n' + row() + b'\r\nDone\r\n'
        self.assertEqual(timing.parse(data, 'classic', 4).total_ns, 1900)
        self.assertEqual(timing.parse(row('partial'), 'partial', 4).total_ns, 3100)
        for bad in (b'', row('generic'), row(count=7), row() + b'\n' + row(),
                    row() + b' ignored', row() + b'\nPGP_RUN broken',
                    row().replace(b'500', b'1901'), row().replace(b'500', b'0'),
                    row().replace(b'1900', b'-1'), row().replace(b'24588', b'0'),
                    row().replace(b'24588', str(2**64).encode()),
                    row().replace(b'prep_ns=0', b'prep_ns=10')):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                timing.parse(bad, 'classic', 4)
        with self.assertRaises(ValueError):
            timing.parse(row('partial').replace(b'1200', b'0'), 'partial', 4)

    def test_paired_percentages_and_totals(self):
        # First PGP request is faster, yet prep can make PGP slower overall.
        # The paired median must not be computed as a ratio of medians.
        samples = []
        for live in [4000] * 6 + [8000] * 6:
            samples.append(dict(classic=timing.Reading(0, 2000, live, 3000),
                                generic=timing.Reading(0, 2000, live, 3000),
                                partial=timing.Reading(5000, 1000, 1400, 4500)))
        result = timing.stats(samples, 'partial')
        self.assertEqual(result['total_us'], 6.4)
        self.assertEqual(result['total_wins'], 6)
        self.assertAlmostEqual(result['paired_total_delta_pct'], 20)
        self.assertAlmostEqual(result['paired_live_delta_pct'], -73.75)
        self.assertAlmostEqual(result['paired_first_delta_pct'], -50)
        self.assertAlmostEqual(result['paired_cycles_delta_pct'], 50)
        self.assertEqual(timing.stats(samples, 'generic')['total_wins'], 0)
        for bad in (samples[:-1], samples + [samples[0]], [{}] + samples[1:]):
            with self.assertRaises(ValueError):
                timing.stats(bad, 'partial')

    def test_all_trial_groups(self):
        work = Path.cwd().resolve()

        def fake(command, cwd, timeout, stdout, check):
            self.assertEqual(cwd, work)
            self.assertTrue(check)
            self.assertGreater(timeout, 0)
            self.assertEqual(command[0], work / 'pgp.exe')
            return CompletedProcess(command, 0, row(*command[1:]))

        output = io.StringIO()
        with patch('timing.subprocess.run', side_effect=fake), redirect_stdout(output):
            timing.run(work)
        lines = output.getvalue().splitlines()
        for count in (4, 7, 64):
            for mode in ('classic', 'generic', 'partial'):
                self.assertEqual(lines.count(row(mode, count).decode()), 12)
                prefix = f'PGP_TIME mode={mode} count={count} pairs=12 '
                self.assertEqual(sum(s.startswith(prefix) for s in lines), 1)
