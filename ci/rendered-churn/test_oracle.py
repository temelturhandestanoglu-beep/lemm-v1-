"""Rehashed synthetic controls for R7. These records never enter native evidence."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from synthetic_fixture import Synthetic

HERE = Path(__file__).resolve().parent


def find_index(rows, event, **filters):
    return next(i for i, row in enumerate(rows)
                if row['event'] == event and all(row.get(k) == v for k, v in filters.items()))


class OracleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.path = self.directory / 'synthetic-unit-input.jsonl'

    def write(self, rows):
        raw = b''.join((json.dumps(row)+'\n').encode() for row in rows)
        self.path.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def verify(self, mode):
        self.assertTrue((HERE/'verify.py').exists(), 'R7 trace verifier has not been implemented')
        from verify import verify_trace
        return verify_trace(self.path, self.directory, mode)

    def test_smoke_validates_all_captures_with_recycled_addresses(self):
        rows = Synthetic(self.directory, 'smoke').build()
        digest = self.write(rows)
        report = self.verify('smoke')
        expected = dict(traceSha256=digest, cycles=12, groups=40, images=157, generated=117,
                        nativePresents=172, acceptedNonTest=157, instances={'A':4, 'B':1},
                        groupsByChain={'A':21, 'B':19}, resizes={'A':6, 'B':4},
                        destroyedInstanceContinuations=3, groupCounts={2:7,3:9,4:10,5:8,6:6})
        for key, value in expected.items():
            self.assertEqual(report[key], value, key)
        captures = report['captures']
        self.assertEqual(len(set(captures)), 10)
        self.assertEqual({r['mult'] for r in rows if r['event']=='capture'}, {2,3,4,5,6})

        # Corrupt an unsampled pixel in the last scanline of the last capture.
        capture = self.directory / captures[-1]
        raw = capture.read_bytes()
        pos = raw.rindex(b'12 22 32')
        altered = raw[:pos]+b'13'+raw[pos+2:]
        capture.write_bytes(altered)
        self.assertNotEqual(hashlib.sha256(raw).digest(), hashlib.sha256(altered).digest())
        with self.assertRaisesRegex(ValueError, 'pixels'):
            self.verify('smoke')

    def test_soak_measures_completed_cycles(self):
        rows = Synthetic(self.directory, 'soak').build()
        digest = self.write(rows)
        report = self.verify('soak')
        self.assertEqual(report['traceSha256'], digest)
        ends = [r['endUs'] for r in rows if r['event']=='cycle_end']
        self.assertEqual(report['completedSpanUs'], ends[-1]-ends[0])
        self.assertEqual(report['captures'], [])
        self.assertIs(report['diagnostics']['counterDecreaseObserved'], False)
        self.assertEqual(report['groupWorkUs'], 360_000_000)
        self.assertEqual(report['completedGroupWorkUs'], 342_000_000)

    def test_post_device_dxgi_snapshot_can_report_a_lower_denied_counter(self):
        rows = Synthetic(self.directory, 'soak').build()
        rows[find_index(rows, 'debug')]['dxgiDenied'] = 709
        rows[find_index(rows, 'post_destroy_dxgi')]['denied'] = 0
        self.write(rows)
        diagnostics = self.verify('soak')['diagnostics']
        self.assertIs(diagnostics['postDeviceSnapshotOnly'], True)
        self.assertIs(diagnostics['counterDecreaseObserved'], True)
        self.assertEqual(diagnostics['debug']['dxgiDenied'], 709)
        self.assertEqual(diagnostics['postDestroyDxgi']['denied'], 0)

    def test_rehashed_mutations(self):
        template = Synthetic(self.directory, 'soak').build()
        base = self.write(template)
        # Each change targets a distinct observation, keeping the rest of the trace.
        cases = [
            ('diagnostic_setup', {}, 'd3d12Callback', False),
            ('diagnostic_setup', {}, 'd3d12Debug', False),
            ('device', {}, 'debug', 0x80004005),
            ('d3d12_audit', {}, 'callback', False),
            ('d3d12_audit', {}, 'discarded', 1),
            ('d3d12_audit', {}, 'liveSerious', 1),
            ('d3d12_audit', {}, 'retrieved', 1),
            ('debug', {}, 'dxgiDiscarded', 1),
            ('debug', {}, 'd3dMessages', 1),
            ('debug', {}, 'dxgiFilterApplied', False),
            ('post_destroy_dxgi', {}, 'errors', 1),
            ('post_destroy_dxgi', {}, 'discarded', 1),
            ('post_destroy_dxgi', {}, 'retrieved', 1),
            ('survivor', {}, 'queue', 1000),
            ('survivor', {}, 'epoch', 2),
            ('incarnation', {'chain':'A', 'epoch':2}, 'epoch', 1),
            ('incarnation', {'chain':'A', 'epoch':2}, 'lastFrame', 0),
            ('image', {'chain':'A', 'frame':7, 'gen':1}, 'frame', 1),
            ('attempt', {'chain':'A', 'frame':7, 'gen':1}, 'pf', 1),
            ('attempt', {'chain':'B'}, 'queue', 1000),
            ('attempt', {'chain':'B'}, 'handle', 1002),
            ('attempt', {'chain':'A'}, 'source', 2011),
            ('image', {'chain':'A', 'slot':0}, 'moving', 0),
            ('image', {'chain':'A', 'slot':0}, 'target', 9999),
            ('image', {'chain':'A', 'slot':0}, 'completed', 0),
            ('cycle_end', {}, 'workUs', 300_000_000),
            ('r7_end', {}, 'groupsB', 20),
            ('r7_end', {}, 'groupWorkUs', 360_000_001),
            ('r7_begin', {}, 'schema', True),
            ('d3d12_audit', {}, 'stored', False),
            ('incarnation', {}, 'epoch', True),
            ('attempt', {}, 'result', True),
            ('post_destroy_dxgi', {}, 'allowed', -1),
        ]
        for event, where, field, value in cases:
            with self.subTest(event=event, where=where, field=field):
                i = find_index(template, event, **where)
                rows = template.copy()
                rows[i] = dict(rows[i], **{field:value})
                self.assertNotEqual(base, self.write(rows))
                with self.assertRaises(ValueError):
                    self.verify('soak')

    def test_missing_or_reordered_destruction_and_missing_debug(self):
        template = Synthetic(self.directory, 'soak').build()
        base = self.write(template)
        for event in ('destroyed', 'debug', 'post_destroy_dxgi'):
            with self.subTest(event=event):
                i = find_index(template, event)
                self.assertNotEqual(base, self.write(template[:i]+template[i+1:]))
                with self.assertRaises(ValueError):
                    self.verify('soak')
        i = find_index(template, 'destroyed')
        rows = template.copy()
        delayed = rows.pop(i)
        j = find_index(rows, 'survivor')
        rows.insert(j, dict(delayed, t=rows[j]['t']))
        self.assertNotEqual(base, self.write(rows))
        with self.assertRaises(ValueError):
            self.verify('soak')

    def test_cycle_interval_must_contain_group_at_microsecond_precision(self):
        template = Synthetic(self.directory, 'soak').build()
        for end_side in (False, True):
            with self.subTest(end_side=end_side):
                rows = template.copy()
                i = find_index(rows, 'cycle_end', cycle=1)
                cycle = dict(rows[i])
                groups = [r for r in rows[:i] if r['event'] == 'group']
                if end_side:
                    cycle['endUs'] = groups[-1]['endUs']-1
                else:
                    cycle['beginUs'] = groups[0]['beginUs']+1
                cycle['workUs'] = cycle['endUs']-cycle['beginUs']
                self.assertEqual(cycle['endUs']//1000, cycle['t'])
                rows[i] = cycle
                self.write(rows)
                with self.assertRaises(ValueError):
                    self.verify('soak')

    def test_short_soak_even_with_delayed_terminal_event(self):
        rows = Synthetic(self.directory, 'soak', group_us=100_000).build()
        rows[-1]['t'] = 310_000
        self.write(rows)
        with self.assertRaises(ValueError):
            self.verify('soak')

    def test_no_soak_credit_for_padded_tail_or_lifecycle_gaps(self):
        # Shift precise downstream timestamps consistently, without doing more rendering.
        for where in ('cycle_tail', 'resize', 'retire', 'group_tail', 'cycle_head', 'mid_group'):
            with self.subTest(where=where):
                rows = Synthetic(self.directory, 'soak', group_us=100_000).build()
                original = self.write(rows)
                if where == 'cycle_tail':
                    i = find_index(rows, 'cycle_end', cycle=12)
                elif where == 'resize':
                    i = find_index(rows, 'resize')
                elif where == 'retire':
                    i = find_index(rows, 'retire')
                elif where == 'group_tail':
                    i = find_index(rows, 'group', chain='B', frame=2)
                elif where == 'mid_group':
                    i = find_index(rows, 'attempt', chain='B', frame=2)
                else:
                    i = find_index(rows, 'cycle_begin', cycle=12) + 1
                self.insert_wait(rows, i, 300_000_000)
                self.assertNotEqual(self.write(rows), original)
                with self.assertRaises(ValueError):
                    self.verify('soak')

    @staticmethod
    def insert_wait(rows, index, delay_us):
        # All test delays are integral milliseconds. Record true measured intervals.
        cut = rows[index]['t'] * 1000
        for row in rows[index:]:
            row['t'] += delay_us // 1000
            if 'beginUs' in row:
                if row['beginUs'] >= cut:
                    row['beginUs'] += delay_us
                row['endUs'] += delay_us
                row['workUs'] = row['endUs'] - row['beginUs']
        rows[find_index(rows, 'r7_end')]['groupWorkUs'] = sum(
            r['workUs'] for r in rows if r['event'] == 'group')

    def test_genuine_long_lifecycle_does_not_add_rendering_work(self):
        rows = Synthetic(self.directory, 'soak').build()
        self.insert_wait(rows, find_index(rows, 'resize'), 20_000_000)
        self.write(rows)
        report = self.verify('soak')
        self.assertEqual(report['completedGroupWorkUs'], 342_000_000)
        self.assertGreater(report['completedSpanUs'], 362_000_000)

    def test_first_cycle_work_cannot_complete_the_soak(self):
        # Total group work is 308 s, but only 292.6 s follow the first cycle.
        rows = Synthetic(self.directory, 'soak', group_us=7_700_000).build()
        self.insert_wait(rows, find_index(rows, 'resize'), 8_000_000)
        self.write(rows)
        with self.assertRaisesRegex(ValueError, 'group work'):
            self.verify('soak')

    def test_group_begin_cannot_precede_its_resize_probes(self):
        rows = Synthetic(self.directory, 'soak').build()
        self.insert_wait(rows, find_index(rows, 'resize'), 20_000_000)
        row = rows[find_index(rows, 'group', chain='A', gen=2, frame=3)]
        row['beginUs'] -= 20_000_000
        row['workUs'] += 20_000_000
        rows[find_index(rows, 'r7_end')]['groupWorkUs'] += 20_000_000
        self.write(rows)
        with self.assertRaises(ValueError):
            self.verify('soak')

    def test_smoke_enforces_180_second_cap(self):
        rows = Synthetic(self.directory, 'smoke').build()
        rows[-1]['t'] = rows[0]['t'] + 180_001
        self.write(rows)
        with self.assertRaisesRegex(ValueError, 'cap'):
            self.verify('smoke')

    def test_repeated_delays_after_last_present_do_not_count_as_rendering(self):
        rows = Synthetic(self.directory, 'soak').build()
        for i, row in enumerate(rows):
            if row['event'] == 'group':
                self.insert_wait(rows, i, 900_000)
        self.write(rows)
        with self.assertRaises(ValueError):
            self.verify('soak')

    def test_wrapper_duration_fits_observed_image_to_present_interval(self):
        rows = Synthetic(self.directory, 'soak').build()
        original = self.write(rows)
        i = find_index(rows, 'image', chain='A', frame=1, slot=-1)
        image, present = rows[i:i+2]
        self.assertEqual(present['event'], 'present')
        self.assertEqual(image['t'], present['t'])
        present['wrapperUs'] = 1_000_000
        self.assertNotEqual(original, self.write(rows))
        with self.assertRaisesRegex(ValueError, 'image-to-Present'):
            self.verify('soak')

    def test_distinct_command_lists_and_live_textures(self):
        for field, before, alias in [('list',2001,1001), ('source',2011,1011),
                                     ('target',2102,1102), ('target',2102,1011),
                                     ('source',2011,1102)]:
            with self.subTest(field=field, before=before, alias=alias):
                rows = Synthetic(self.directory, 'soak').build()
                original = self.write(rows)
                for row in rows:
                    if row.get('chain') == 'B' and row.get(field) == before:
                        row[field] = alias
                self.assertNotEqual(self.write(rows), original)
                with self.assertRaises(ValueError):
                    self.verify('soak')

    def test_idle_gaps(self):
        # The cumulative case has the same total 12 cycles and individually legal gaps.
        for mode, gap in [('soak',1_000_001), ('smoke',200_000)]:
            with self.subTest(mode=mode, gap=gap):
                rows = Synthetic(self.directory, mode, gap_us=gap).build()
                self.write(rows)
                with self.assertRaisesRegex(ValueError, 'idle'):
                    self.verify(mode)

    def test_cli_writes_record_only_on_success(self):
        rows = Synthetic(self.directory, 'soak').build()
        digest = self.write(rows)
        record = self.directory/'record.json'
        cmd = [sys.executable, '-B', str(HERE/'verify.py'), '--mode', 'soak',
               '--events', str(self.path), '--record', str(record)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(record.read_bytes())['traceSha256'], digest)
        record.unlink()
        self.write(rows[:-1])
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
        self.assertFalse(record.exists())


if __name__ == '__main__':
    unittest.main()
