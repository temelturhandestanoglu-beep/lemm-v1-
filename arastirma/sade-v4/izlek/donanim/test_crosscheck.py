"""Invented numbers only. No hardware observation, game or benchmark here."""
import csv
import hashlib
import io
import unittest
from functools import lru_cache

from crosscheck import FORWARD, REVERSE, HEADER, paired, rank, screen


def sha(data):
    return hashlib.sha256(data).hexdigest()


@lru_cache(maxsize=2)
def fixture(n=3):
    settings = ['synthetic', 'test', 'build', 'curve', 'small', '3.00', '1920x1080',
                '2x', '30', 'fixed']
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(HEADER)
    versions = {'v3': sha(b'control'), 'v4': sha(b'candidate')}
    for r in range(1, n + 1):
        order = FORWARD + REVERSE if r % 2 else REVERSE + FORWARD
        for leg in order:
            capture = sha(f'synthetic {r}-{leg}'.encode())
            variant = versions[leg[:2]]
            for j in range(1050):
                span = (20 + 2 * (j % 2)) if leg[:2] == 'v3' else (16 + j % 2)
                writer.writerow([r, leg, *settings, j, span if j < 1000 else '',
                                 span / 2, span * 2 if j < 100 else '', capture, variant, 0])
    raw = out.getvalue().encode()
    plan = dict(kind='synthetic_control', adapter='synthetic', candidate='test-only',
                game='synthetic', game_build='example', machine='dummy', queue='fixed',
                vsync='off', latency_mode='fixed', input_method='synthetic',
                meter='synthetic', v3_sha256=versions['v3'], v4_sha256=versions['v4'],
                settings=dict(zip(paired.KEYS, settings)), trace_sha256=sha(raw),
                frame_error_ms=0.01, input_error_ms=0.02)
    return plan, raw


def edited(field, value, start=b'1,v4a,', n=3):
    plan, raw = fixture(n)
    pos = raw.index(b'\n' + start) + 1
    end = raw.index(b'\r', pos)
    row = raw[pos:end].split(b',')
    row[HEADER.index(field)] = value.encode()
    raw = raw[:pos] + b','.join(row) + raw[end:]
    return screen(dict(plan, trace_sha256=sha(raw)), raw)


class CrossCheck(unittest.TestCase):
    def test_paired_synthetic_control(self):
        result = screen(*fixture(9))
        self.assertEqual(result['signal'], 'no_loss_observed_in_sample')
        self.assertFalse(result['verified'])
        self.assertEqual(result['kind'], 'synthetic_control')
        self.assertEqual(result['candidate'], 'test-only')
        block = result['blocks'][0]
        self.assertEqual(block['samples']['v4a'], [1000, 1050, 100])
        self.assertEqual(block['differences_ms']['render_low_1'], [-5.] * 4)
        self.assertEqual(result['metrics']['present_jump']['error_ms'], .04)
        self.assertAlmostEqual(result['metrics']['render_fps']['median_upper_ms'], -4.48)

    def test_order_statistic_and_short_sample(self):
        self.assertIsNone(rank(8, 16))
        self.assertEqual(rank(9, 16), 9)
        self.assertEqual(rank(12, 16), 12)  # 13 / 4096 > .05 / 16
        self.assertEqual(rank(13, 16), 12)
        report = screen(*fixture())
        self.assertEqual(report['signal'], 'inconclusive')
        self.assertIsNone(report['metrics']['render_p99']['median_upper_ms'])

    def test_instrument_error_crosses_zero(self):
        plan, raw = fixture(9)
        result = screen(dict(plan, input_error_ms=6), raw)
        self.assertGreater(result['metrics']['latency_median']['median_upper_ms'], 0)
        self.assertEqual(result['signal'], 'inconclusive')

    def test_one_reverse_spike(self):
        result = edited('present_ms', '31', b'2,v4b,', 9)
        self.assertEqual(result['signal'], 'adverse_sample')
        self.assertLess(result['metrics']['present_fps']['max_ms'], 0)
        self.assertEqual(result['metrics']['present_max']['max_ms'], 20)
        self.assertGreater(result['metrics']['present_jump']['max_ms'], 0)
        self.assertGreater(result['blocks'][1]['differences_ms']['present_max'][3], 0)

    def test_extreme_latency(self):
        result = edited('input_to_light_ms', '90')
        self.assertEqual(result['signal'], 'adverse_sample')
        self.assertEqual(result['metrics']['latency_max']['max_ms'], 46)

    def test_reject_mismatches(self):
        plan, _ = fixture()
        for field, value in [('leg', 'v3'), ('power', '2.00'), ('controls', 'changed'),
                             ('frame', '1'), ('lost_events', '1'), ('input_to_light_ms', ''),
                             ('variant_sha256', plan['v3_sha256']),
                             ('capture_sha256', sha(b'synthetic 1-v3b'))]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                edited(field, value)
        with self.assertRaisesRegex(ValueError, 'capture order'):
            edited('leg', 'v3a', b'2,v4a,')

    def test_missing_triplet(self):
        plan, raw = fixture()
        raw = raw[:raw.index(b'\n3,v4a,') + 1]
        with self.assertRaisesRegex(ValueError, 'missing triplet'):
            screen(dict(plan, trace_sha256=sha(raw)), raw)

    def test_missing_or_invalid_manifest(self):
        plan, raw = fixture()
        for key, value in [('candidate', ''), ('frame_error_ms', 0), ('meter', 'unknown'),
                           ('input_error_ms', float('nan')), ('trace_sha256', sha(b'other')),
                           ('v3_sha256', plan['v4_sha256'])]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                screen(dict(plan, **{key: value}), raw)
        with self.assertRaises(ValueError):
            screen({k: v for k, v in plan.items() if k != 'machine'}, raw)

    def test_render_only_and_wrong_hardware(self):
        plan, raw = fixture()
        label = dict(plan, kind='physical_game', adapter='hardware',
                     input_method='physical_input_to_light',
                     settings=dict(plan['settings'], gpu='AMD Radeon RX 9070 XT'))
        for k, v in [('input_method', 'render_ms'), ('adapter', 'WARP'),
                     ('settings', dict(label['settings'], gpu='RX 9070')),
                     ('settings', dict(label['settings'], gpu='llvmpipe'))]:
            with self.subTest(k=k), self.assertRaisesRegex(ValueError, 'method|RX 9070 XT'):
                screen(dict(label, **{k: v}), raw)
        with self.assertRaisesRegex(ValueError, 'plan or direction mismatch'):
            screen(label, raw)


if __name__ == '__main__':
    unittest.main()
