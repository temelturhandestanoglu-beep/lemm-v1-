"""Synthetic clocks and temporary profiles only. These tests produce no hardware report."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure as m


def write_trace(path, stamp=1, fg=False):
    lines = ['ProcessID,SwapChainAddress,CPUStartQPC,DisplayedTime,FrameType']
    # Exactly 90 s with two 50 ms intervals replaced by a 40 and a 60.
    for i in range(1801):
        current = stamp + i*50000 - (10000 if i == 100 else 0)
        lines.append(f'17,0xA,{current},{25 if fg else 50},Application')
        if fg:
            lines.append(f'17,0xA,{current},25,Intel XeSS-FG')
    path.write_text('\n'.join(lines), encoding='utf8')


class Check(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_profile(self):
        path = self.root/'ölçüm.ini'
        original = b'\xef\xbb\xbf[DlssNr]\r\nMochizukiGhost503=true\r\nSade=2.00\r\n[X]\r\nLimit=93'
        path.write_bytes(original)
        for c in 'ABCD':
            modified = m.profile(original, c)
            self.assertEqual(modified.startswith(b'\xef\xbb\xbf'), True)
            self.assertTrue(modified.endswith(b'Sade=2.00\r\n[X]\r\nLimit=93'))
            self.assertEqual(b'MochizukiGhost503=true' in modified, c in 'BD')
            self.assertEqual(b'MochizukiBoilFilter=0.2' in modified, c in 'CD')
            self.assertEqual(m.profile(modified, c), modified)
        with self.assertRaises(ValueError):
            m.profile(original, 'E')
        with self.assertRaises(ValueError):
            m.profile(original+b'\n[DLSSNR]', 'A')
        with self.assertRaises(ValueError):
            m.profile(b'[DlssNr]\nx=1\nMOCHIZUKIGHOST503=1\nMochizukiGhost503=false', 'A')
        child = [sys.executable, '-IB', '-c',
                 'import sys,pathlib;p=pathlib.Path(sys.argv[1]);assert b"MochizukiGhost503=false" in p.read_bytes();'
                 'p.write_bytes(b"game saved config");sys.exit(int(sys.argv[2]))', str(path)]
        m.run(path, 'C', child+['0'])
        self.assertEqual(path.read_bytes(), original)
        with self.assertRaises(subprocess.CalledProcessError):
            m.run(path, 'C', child+['1'])
        self.assertEqual(path.read_bytes(), original)
        backup = m.backup_path(path)
        backup.write_bytes(original)
        path.write_bytes(b'interrupted')
        with self.assertRaises(FileExistsError):
            m.run(path, 'A', child+['0'])
        m.restore(path)
        self.assertEqual(path.read_bytes(), original)
        self.assertFalse(backup.exists())

    def test_trace(self):
        f = self.root/'test.csv'
        write_trace(f, fg=True)
        report = m.trace(f, 17, 1000000, 'XeFG 2x')
        self.assertEqual((report['real'], report['generated'], report['total']), (1800, 1800, 3600))
        self.assertEqual((report['fps'], report['total_fps']), (20, 40))
        self.assertEqual((report['over50'], report['worst_ms'], report['p99_ms']), (1, 60, 50))
        self.assertAlmostEqual(report['low1_fps'], 18000/910)
        for pid, hz, fg in [(17, 1000000, 'off'), (17, 100000, 'XeFG 2x'), (9, 1000000, 'XeFG 2x')]:
            with self.assertRaises(ValueError):
                m.trace(f, pid, hz, fg)
        original = f.read_text()
        for kind in ('Unknown', 'Application'):
            f.write_text(original.replace('Intel XeSS-FG', kind, 1))
            with self.assertRaises(ValueError):
                m.trace(f, 17, 1000000, 'XeFG 2x')

    def test_logs(self):
        def sample(k, n):
            return 'INFO LemmyGhost503 path='+k+' '+' '.join(v+'='+str(n) for v in m.COUNTS)
        lines = [sample('SR', 1), sample('Present', 2), sample('SR', 13), sample('Present', 45)]
        deltas = m.log_deltas(lines)
        self.assertEqual((deltas['SR']['history'], deltas['Present']['calls']), (12, 43))
        with self.assertRaises(ValueError):
            m.log_deltas(lines+[sample('SR', 1)])

    def test_statistics(self):
        for df, value in [(1, 6.31375), (4, 2.13185), (5, 2.01505), (30, 1.69726)]:
            self.assertAlmostEqual(m.critical(df), value, places=5)
        def entry(fps):
            return {'fps': fps, 'low1_fps': fps, 'p99_ms': 1000/fps, 'mean_ms': 1000/fps, 'over50': 0}
        entries = [{'a': entry(100), 'b': entry(fps)} for fps in [101, 100, 100, 99, 98]]
        report = m.compare(entries, 'a', 'b')
        self.assertAlmostEqual(report['fps']['mean_loss_pct'], .4)
        self.assertGreater(report['fps']['upper95_pct'], 1)
        self.assertFalse(report['fps']['within_limit'])
        self.assertFalse(m.compare(entries[:1], 'a', 'b')['fps']['within_limit'])

    def fixture(self, fg=False, experiment=False):
        # Synthetic data is labelled independently in the cell and every proof file.
        temp = copy.deepcopy(m.EMPTY)
        temp['candidate_sha'] = 'a'*40
        temp['context'] = dict.fromkeys(temp['context'], 'fixture')
        temp['context'].update(hardware=False, gpu='test adapter', nr_path='SR', fg='XeFG 2x' if fg else 'off',
                               cpu_or_gpu_bound='CPU', vsync=False, fps_limit=0, sade=2, real_depth=True,
                               model='Silver Optimized', model_sha256='1'*64,
                               profile_sha256_excluding_filters='2'*64)
        doc = m.plan(temp, 5, experiment)
        for i, row in enumerate(doc['runs']):
            name = str(i)+'.csv'
            write_trace(self.root/name, 1+i, fg)
            row.update(csv=name, pid=17, qpc_hz=1000000, same_context_verified=True, app_clock_verified=True,
                       real_model_and_history_ready=True, settle_seconds=3, limit_masked=False,
                       image_verified=True, latency_verified=True, recurring_new_stutter=False,
                       proof=f'{i}.json')
            row['window'].update(session=f'session-{i}', path='SR', generation=3, fence_id='f1',
                                 pid=17, sha=row['sha'], nr_position='fixture', swap_chain='0xa', qpc_hz=1000000,
                                 first_qpc=1+i, end_qpc=1+i+90000000)
            active = row['ghost503']
            row['telemetry'] = dict.fromkeys(row['telemetry'], 1)
            row['telemetry'].update(changed_pixels=512*active, completed_503=1800*active,
                                    submitted_503=1800*active, network_calls=1800)
            if active:
                counters = dict.fromkeys(m.COUNTS, 1800)
                counters.update(with_boil=1800 if row['boiling'] else 0)
                if not row['tag'].startswith('old'):
                    counters.update(dict.fromkeys(m.REASONS, 0))
                row.update(counters={'SR': counters})
            frames = []
            for j in range(1800):
                stamp = 1+i+j*50000-(10000 if j == 100 else 0)
                f = dict(qpc=stamp, input_id=j+51, source_id=j+51, network_calls=1, generated=int(fg),
                         boiling=row['boiling'])
                if active:
                    f.update(depth=True, eligible=True, silver=True, recorded=True, history=True,
                             with_boil=bool(row['boiling']), reason=None, submitted=100+j,
                             completed=100+j, completed_qpc=stamp+55000, changed_pixels=512 if j == 110 else 0)
                frames.append(f)
            proof = dict(kind='synthetic', schema=m.SCHEMA, window=row['window'], frames=frames,
                         ghost503=active, boiling=row['boiling'])
            (self.root/row['proof']).write_text(json.dumps(proof), encoding='utf8')
        return doc

    def test_analysis(self):
        self.assertEqual(list(reversed(m.order(1, True))), m.order(2, True))
        doc = self.fixture(experiment=True)
        result = m.analyze(doc, self.root)
        self.assertTrue(result['cell_within_limits'], result['blockers'])
        self.assertFalse(result['hardware_accepted'] or result['experiment_accepted'])
        self.assertIn('unproven_benefit', result['experiment_reasons'])
        incomplete = copy.deepcopy(doc)
        incomplete['runs'] = [r for r in incomplete['runs'] if r['tag'] != 'labE']
        report = m.analyze(incomplete, self.root)
        self.assertTrue(report['cell_within_limits'])
        self.assertIn('experiment_order', report['experiment_reasons'])
        self.assertEqual(result['comparisons']['labE-newD']['mean_delta_ms'], 0)
        self.assertEqual(result['review_sha'], '61846f325a507993dc4e08cc1cfc097a398b3105')
        first = doc['runs'][0]
        first['context']['driver'] = 'other'
        with self.assertRaises(ValueError):
            m.analyze(doc, self.root)
        first['context'] = doc['context']
        first['limit_masked'] = True
        new = next(r for r in doc['runs'] if r['tag'] == 'newB')
        new['counters']['SR'].update(history=1799, gap=1)
        path = self.root/new['proof']
        proof = m.read(path)
        proof['frames'][111].update(history=False, reason='gap')
        path.write_text(json.dumps(proof), encoding='utf8')
        new['telemetry']['warm_filter_gpu_ms'] = None
        result = m.analyze(doc, self.root)
        self.assertFalse(result['cell_within_limits'])
        for text in ('limit_masked', 'reduced history', 'missing warm_filter_gpu_ms'):
            self.assertIn(text, str(result['blockers']))
        doc['runs'][1]['csv'] = first['csv']
        with self.assertRaises(ValueError):
            m.analyze(doc, self.root)

    def test_appendix_a(self):
        doc = self.fixture(fg=True)
        control = m.analyze(doc, self.root)
        self.assertTrue(control['cell_within_limits'], control['blockers'])
        self.assertFalse(control['hardware_accepted'])
        self.assertEqual(control['evidence_kind'], 'synthetic')
        for pair in control['pairs']:
            run = pair['newB']
            self.assertEqual((run['real'], run['expected_generated'], run['generated'], run['presented'],
                              run['displayed'], run['fps'], run['total_fps']), (1800,1800,1800,3600,3600,20,40))
            for k in ('recorded', 'submitted', 'completed', 'history'):
                self.assertEqual(run['verified'][k], 1800)
            self.assertEqual(run['verified']['completed_after_end'], 1)
        partial = copy.deepcopy(doc)
        for row in partial['runs']:
            if row['tag'] == 'newB':
                row['telemetry']['completed_503'] = 1
        missed = m.analyze(partial, self.root)
        self.assertEqual(set(missed['reasons']), {'completed_503'})
        self.assertEqual(len(missed['reasons']['completed_503']), 5)
        for row in doc['runs']:
            if row['tag'] in ('newB', 'newBplain'):
                csv = self.root/row['csv']
                proof = self.root/row['proof']
                declared = m.read(proof)
                for frame in declared['frames'][1:]:
                    frame['generated'] = 0
                proof.write_text(json.dumps(declared), encoding='utf8')
                lines = csv.read_text(encoding='utf8').splitlines()
                csv.write_text('\n'.join(line for j, line in enumerate(lines) if j == 2 or 'XeSS-FG' not in line),
                               encoding='utf8')
        lost = m.analyze(doc, self.root)
        self.assertIn('missing_generation', lost['reasons'])
        self.assertNotIn('completed_503', lost['reasons'])
        self.assertIn('total_fps', lost['reasons'])
        self.assertIn('generated_per_real', lost['reasons'])
        for pair in lost['pairs']:
            run = pair['newB']
            self.assertEqual((run['fps'], run['generated'], run['missed_generated'], run['longest_missing']),
                             (20, 1, 1799, 1799))
            self.assertEqual(run['verified']['completed'], 1800)
            self.assertAlmostEqual(run['total_fps'], 1801/90)
        outcomes = tuple(result['cell_within_limits'] for result in (control, missed, lost))
        self.assertEqual(outcomes, (True, False, False))
        print('Appendix A synthetic, control / completion loss / production loss:', *outcomes)
        path = self.root/'runs.json'
        path.write_text(json.dumps(doc), encoding='utf8')
        cli = subprocess.run([sys.executable, '-IB', m.__file__, 'analyze', str(path)], capture_output=True)
        self.assertEqual(cli.returncode, 2, cli.stderr)
        self.assertEqual(json.loads(cli.stdout), lost)

    def test_grouped_generation(self):
        csv = self.root/'trace.csv'
        write_trace(csv, fg=True)
        lines = csv.read_text().splitlines()
        # Replace 30 missing intervals with duplicates elsewhere, keeping identical totals.
        grouped = [lines[0]]
        for j in range(1801):
            grouped.append(lines[2*j+1])
            grouped.extend([lines[2*j+2]] * (0 if 20 <= j < 50 else 2 if 300 <= j < 330 else 1))
        csv.write_text('\n'.join(grouped))
        result = m.trace(csv, 17, 1000000, 'XeFG 2x')
        self.assertEqual((result['generated'], result['longest_missing'], result['missed_generated'],
                          result['excess_generated']), (1800, 30, 30, 30))
        self.assertEqual(set(result['reasons']), {'missing_generation', 'extra_generation', 'generation_outage'})
        for i, field, invalid in [(2,0,'19'), (2,1,'0xB'), (2,2,'0'), (2,2,'70000'), (2,3,'nan')]:
            corrupt = lines.copy()
            fields = corrupt[i].split(',')
            fields[field] = invalid
            corrupt[i] = ','.join(fields)
            csv.write_text('\n'.join(corrupt))
            with self.assertRaises(ValueError):
                m.trace(csv, 17, 1000000, 'XeFG 2x')
        csv.write_text('\n'.join(line+(',PresentID' if not i else ','+str(max(1, i-1)))
                                  for i, line in enumerate(lines)))
        with self.assertRaisesRegex(ValueError, 'PresentID'):
            m.trace(csv, 17, 1000000, 'XeFG 2x')
        # Documented skips and dropped presents are distinct. No dynamic decision may be guessed.
        csv.write_text('\n'.join(line for i,line in enumerate(lines) if i not in (2,4)).replace(
            ',25,Application', ',NA,Application', 1))
        app = [dict(qpc=int(x.split(',')[2]), generated=int(i >= 2), target_extra=int(i >= 2))
               for i,x in enumerate(lines[1:-2:2])]
        self.assertIn('unknown_target', m.trace(csv, 17, 1000000, 'XeFG dynamic')['reasons'])
        self.assertFalse(m.trace(csv, 17, 1000000, 'XeFG dynamic', app)['reasons'])
        for i, reason in enumerate(('cut','transition')):
            app[i]['skip'] = dict(reason=reason, event=f'provider-{i}')
        for i, frame in enumerate(app):
            frame['input_id'] = i+51
        evidence = [dict(f['skip'], qpc=f['qpc'], input_id=f['input_id']) for f in app[:2]]
        for bad in ({'qpc':app[1]['qpc']}, {'input_id':52}, {'reason':'transition'}):
            altered = [dict(evidence[0], **bad), evidence[1]]
            self.assertIn('unverified_skip', m.trace(csv,17,1000000,'XeFG 2x',app,altered)['reasons'])
        result = m.trace(csv, 17, 1000000, 'XeFG 2x', app, evidence)
        self.assertEqual((result['expected_generated'], result['cut_skips'], result['transition_skips'],
                          result['longest_missing'], result['longest_without_generation'],
                          result['displayed'], result['presented']), (1798,1,1,0,2,3597,3598))
        self.assertFalse(result['reasons'])
        app[0]['generated'] = 1
        missing = m.trace(csv, 17, 1000000, 'XeFG 2x', app)
        self.assertEqual(missing['reasons']['generated_not_presented'], 1)
        self.assertEqual((missing['generated'], missing['presented_generated']), (1799, 1798))
        app[0]['skip']['reason'] = 'unknown'
        with self.assertRaisesRegex(ValueError, 'undocumented'):
            m.trace(csv, 17, 1000000, 'XeFG 2x', app)

    def test_display_stalls(self):
        doc = self.fixture(True)
        for row in doc['runs']:
            if row['tag'] not in ('newB', 'newBplain'):
                continue
            path = self.root/row['csv']
            lines = path.read_text().splitlines()
            # Keep duration, CPU timestamps, presented and displayed counts unchanged.
            for base in (300, 1000, 2000):
                for j in range(21):
                    lines[base+j] = lines[base+j].replace(',25,', ',500,' if j == 0 else ',1.25,')
            path.write_text('\n'.join(lines))
        report = m.analyze(doc, self.root)
        print('Three display-only stalls', report['cell_within_limits'], list(report['reasons']))
        self.assertFalse(report['cell_within_limits'])
        self.assertIn('display_stalls', report['reasons'])
        sample = report['pairs'][0]['newB']
        self.assertEqual((sample['worst_ms'],sample['display_worst_ms'],sample['display_over50']), (60,500,3))

    def test_skip_replay(self):
        doc = self.fixture(True)
        for row in doc['runs']:
            path = self.root/row['csv']
            lines = path.read_text().splitlines()
            path.write_text('\n'.join(x for i,x in enumerate(lines) if i==2 or 'Intel XeSS-FG' not in x))
            file = self.root/row['proof']
            proof = m.read(file)
            for frame in proof['frames'][1:]:
                frame.update(skip=dict(reason='cut', event='one'), generated=0)
            file.write_text(json.dumps(proof))
        report = m.analyze(doc, self.root)
        print('Recycled cut', report['cell_within_limits'], list(report['reasons']))
        self.assertFalse(report['cell_within_limits'])
        for reason in ('unverified_skip','skip_reuse','insufficient_generation_coverage','generation_outage'):
            self.assertIn(reason, report['reasons'])

    def test_partial_or_wrong_work(self):
        doc = self.fixture()
        row = next(r for r in doc['runs'] if r['tag'] == 'newB')
        file = self.root/row['proof']
        original = m.read(file)
        def run(change):
            proof = copy.deepcopy(original)
            change(proof)
            file.write_text(json.dumps(proof), encoding='utf8')
            return m.measure_run(self.root, row, row, 'synthetic', set())
        for field, value in [('input_id', 60), ('session', 'elsewhere'), ('path', 'Present'),
                             ('generation', 4), ('fence_id', 'another'), ('sha', 'e'*40),
                             ('qpc', 1), ('completed', 2**64-1)]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                run(lambda p: p['frames'][99].update({field: value}))
        with self.assertRaisesRegex(ValueError, 'partial'):
            run(lambda p: p['frames'].pop())
        with self.assertRaisesRegex(ValueError, 'window'):
            run(lambda p: p['window'].update(end_qpc=42))
        with self.assertRaisesRegex(ValueError, 'proof type'):
            run(lambda p: p.update(kind='hardware'))
        for update, reason in [({'completed': 0}, 'incomplete_503'), ({'completed_qpc': 1}, 'incomplete_503'),
                               ({'completed': 17000}, 'inconsistent_fence'),
                               ({'boiling': .2}, 'boiling_mismatch'),
                               ({'source_id': 149}, 'wrong_source'), ({'silver': False}, 'inconsistent_stages'),
                               ({'submitted': 0,'completed': 0,'completed_qpc': 0}, 'submission_mismatch'),
                               ({'network_calls': 0}, 'no_model_call')]:
            with self.subTest(reason=reason):
                report = run(lambda p: p['frames'][99].update(update))
                self.assertIn(reason, report['reasons'])
        # One already observed later signal may also prove a preceding job.
        report = run(lambda p: p['frames'][99].update(completed=200))
        self.assertFalse(report['reasons'])
        report = run(lambda p: p['frames'][110].update(changed_pixels=0))
        self.assertIn('no_changed_pixels', report['reasons'])
        row['counters']['SR'].update(history=1799,cut=1)
        report = run(lambda p: p['frames'][30].update(history=False, reason='cut', reset_event='scd-1'))
        self.assertFalse(report['reasons'])
        report = run(lambda p: p['frames'][30].update(history=False, reason='cut'))
        self.assertIn('unexplained_history_loss', report['reasons'])
        row['counters']['SR'] = dict.fromkeys(m.COUNTS+m.REASONS, 10)
        report = run(lambda p: None)
        self.assertIn('counter_calls', report['reasons'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
