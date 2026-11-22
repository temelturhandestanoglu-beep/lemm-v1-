"""Readback decoder unit checks and optional mutations of actual native receipts."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import tempfile
import unittest

from verify_native import decode_readback, verify_case


def sample(mode=0):
    pitch = 256
    data = bytearray(pitch * 8 + 17 * (2 if mode == 2 else 4))
    for y in range(9):
        for x in range(17):
            value = .125
            for l, t, r, b, v in ((1, 2, 6, 5, .25), (11, 1, 17, 3, .375), (3, 7, 5, 9, .4375)):
                if l <= x < r and t <= y < b:
                    value = v
            if mode == 2:
                struct.pack_into('<H', data, y*pitch+x*2, round(value*65535))
            elif mode == 1:
                struct.pack_into('<I', data, y*pitch+x*4, 0xa5000000 | round(value*16777215))
            else:
                struct.pack_into('<f', data, y*pitch+x*4, value)
    event = dict(width='17', height='9', row_pitch='256', offset='0', mode=str(mode), bytes=str(len(data)),
                 pattern='asymmetric_rects', base='.125')
    return data, event


class Readbacks(unittest.TestCase):
    def test_three_encodings_and_ignored_stencil(self):
        for mode in (0, 1, 2):
            data, event = sample(mode)
            self.assertEqual(decode_readback(data, event)['texels'], 153)

    def test_last_odd_width_d16_pixel_is_checked(self):
        data, event = sample(2)
        struct.pack_into('<H', data, 8*256+16*2, 0)
        with self.assertRaisesRegex(ValueError, 'pixel mismatch'):
            decode_readback(data, event)

    def test_rectangles_detect_wrong_position(self):
        data, event = sample()
        struct.pack_into('<f', data, 2*256+1*4, .125)
        with self.assertRaisesRegex(ValueError, 'pixel mismatch'):
            decode_readback(data, event)

    def test_nan_is_rejected(self):
        data, event = sample()
        struct.pack_into('<f', data, 0, float('nan'))
        with self.assertRaisesRegex(ValueError, 'pixel mismatch'):
            decode_readback(data, event)

    def test_invalid_footprint_and_missing_data(self):
        data, event = sample()
        for changes, shortened in (({'row_pitch':'16'}, data), ({'offset':'512'}, data), ({}, data[:-1]),
                                    ({'width':'18'}, data), ({'mode':'3'}, data)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                decode_readback(shortened, dict(event, **changes))


def mutate_actual(evidence, out):
    mutations = [
        ('duplicate-raw-call', 'ownership', 'submit_return', {'raw_call_delta':'2'}),
        ('foreign-completion-owner', 'ownership', 'completion', {'queue':'1'}, 'foreign'),
        ('premature-destruction', 'ownership', 'lifetime_check', {'destroyed':'1'}),
        ('independent-guide-output', 'guide-overlap', 'guide_record', {'output':'1'}),
        ('busy-conversion-reuse', 'guide-overlap', 'conversion_blocked', {'after':'9999'}),
        ('missing-signal-injection', 'signal-faults', 'signal', {'injected':'false'}, 'injected'),
        ('missing-frame-signal-case', 'signal-faults', 'frame_signal_omitted', {'event':'unrelated'}),
    ]
    records = []
    for mutation in mutations:
        name, case, kind, changes, *selector = mutation
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for file in evidence.glob(case+'*'):
                if file.is_file():
                    shutil.copy2(file, root/file.name)
            path = root/(case+'.events.jsonl')
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            candidates = [r for r in rows if r['event'] == kind and (not selector or
                          (r.get('injected') == 'true' if selector[0] == 'injected' else r.get('name') == selector[0]))]
            if not candidates:
                raise RuntimeError('Mutation target missing: '+name)
            candidates[0].update(changes)
            path.write_text(''.join(json.dumps(row)+'\n' for row in rows))
            try:
                verify_case(root, case)
            except ValueError as error:
                records.append(dict(mutation=name, rejected=True, reason=str(error)))
            else:
                raise RuntimeError('Invalid receipt accepted: '+name)
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        for file in evidence.glob('d16*'):
            if file.is_file(): shutil.copy2(file, root/file.name)
        path = root/'d16-readback-6.bin'
        data = bytearray(path.read_bytes())
        struct.pack_into('<f', data, 8*256+16*4, 0)
        path.write_bytes(data)
        try:
            verify_case(root, 'd16')
        except ValueError as error:
            records.append(dict(mutation='native-last-texel-corruption', rejected=True, reason=str(error)))
        else:
            raise RuntimeError('Corrupted native readback accepted')
    report = dict(passed=all(r['rejected'] for r in records), mutations=records,
                  native_evidence=str(evidence), source_revision=json.loads((evidence/'manifest.json').read_text())['revision'],
                  verifier_sha256=hashlib.sha256(Path(__file__).with_name('verify_native.py').read_bytes()).hexdigest())
    out.mkdir(parents=True, exist_ok=True)
    (out/'results.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(dict(passed=report['passed'], rejected=len(records))))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence', type=Path)
    p.add_argument('--out', type=Path)
    args, remaining = p.parse_known_args()
    if args.evidence:
        if not args.out: p.error('--out required with --evidence')
        mutate_actual(args.evidence, args.out)
    else:
        unittest.main(argv=[__file__, *remaining])
