"""Only synthetic timing and simulated proof files. No physical claims."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure223 as h


def config(cell=1, study='total', depth=False):
    cfg = h.template(cell, study)
    ctx = cfg['context']
    for k, v in ctx.items():
        if v is None:
            ctx[k] = 'fixture'
    ctx.update(hardware=False, gpu='test adapter', real_depth=depth, nr_path='Present', vsync=False,
               cpu_or_gpu_bound='GPU', fps_limit=0, model_sha256='1'*64, profile_sha256_excluding_filters='2'*64)
    cfg.update(candidate_sha='a'*40, candidate_dll_sha256='b'*64, candidate_runtime_sha256=h.RUNTIME,
               halo='dual+fallback', ghost503=False, boiling=0)
    return cfg


def fixture(folder, row, index, n=180):
    ctx = row['context']
    # Deliberately unrealistic rates for fast synthetic tests. Use exactly 90 s.
    start, hz = 100000000*(index+1), 1000000
    count = h.lab.MODES[ctx['fg']]
    step = 90*hz/n
    window = row['window']
    window.update(session=f'synthetic-{index}', path=ctx['nr_path'], generation=1, fence_id='fixture',
                  pid=17, sha=row['sha'], nr_position=ctx['nr_position'], swap_chain='0xa',
                  qpc_hz=hz, first_qpc=start, end_qpc=start+90*hz)
    row.update(pid=17, qpc_hz=hz, same_context_verified=True, app_clock_verified=True, temperature_c=60,
               real_model_and_history_ready=True, settle_seconds=3, limit_masked=False, image_verified=True,
               latency_verified=True, recurring_new_stutter=False, recurring_new_latency=False)
    fields = ('context','variant','instrumented','dll_sha256','runtime_sha256','halo','window','boiling','ghost503')
    proof = {key: row[key] for key in fields}
    frames = []
    proof.update(kind='synthetic', schema=2, frames=frames, settle_seconds=3, capture_seconds=90,
                 latency_method='synthetic')
    active = row['ghost503']
    if active:
        counters = dict.fromkeys(h.lab.COUNTS, n)
        counters.update(with_boil=n if row['boiling'] else 0)
        counters.update(dict.fromkeys(h.lab.REASONS, 0))
        row['counters'] = {ctx['nr_path']: counters}
    row['telemetry'] = dict.fromkeys(row['telemetry'], 1)
    row['telemetry'].update(changed_pixels=n*active, completed_503=n*active, submitted_503=n*active, network_calls=n)
    csv = ['ProcessID,SwapChainAddress,CPUStartQPC,DisplayedTime,FrameType,PresentID']
    for i in range(n+1):
        stamp = start+i*90*hz//n
        for j in range(count+1):
            kind = 'Application' if j==0 else 'Intel XeSS-FG'
            csv.append(f'17,0xA,{stamp},{step/1000/(count+1)},{kind},{i*(count+1)+j+1}')
        if i == n:
            break
        frame = {key:ctx[key] for key in ('model','model_sha256','method','power','quality','profile','work_extent')}
        on = row['halo'] != 'off'
        frame.update(qpc=stamp, input_id=i+1, source_id=i+1, network_calls=1, generated=count, boiling=row['boiling'],
                     depth=ctx['real_depth'], current=True, on_time=True, nr_history_ready=True, fallback_reason=None,
                     halo=row['halo'], executed_path='dual' if on else 'off', variant=row['variant'], halo_executed=on,
                     correction_enabled=on and row['variant'] in ('K1','K3'), instrumented=row['instrumented'],
                     input_to_display_ms=10, cpu_ms=5, gpu_ms=6, halo_gpu_ms=.1 if on else 0)
        frame.update(result_id=10000+i, nr_completed=True,
                     generated_ids=[20000+i*count+j for j in range(count)],
                     present_ids=[i*(count+1)+j+1 for j in range(count+1)])
        if active:
            frame.update(eligible=True, silver=True, recorded=True, history=True, with_boil=bool(row['boiling']),
                         reason=None, submitted=i+1, completed=i+1, completed_qpc=stamp+1000, changed_pixels=1,
                         block503='1x1')
        frames.append(frame)
    (folder/row['csv']).write_text('\n'.join(csv))
    (folder/row['proof']).write_text(json.dumps(proof))
    return proof


class Tests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_profiles(self):
        self.assertEqual(len(h.matrix()), 189)
        for cell in h.matrix():
            self.assertEqual(cell['status'], 'ÖLÇÜLMEDİ')
            p = h.plan(config(cell['cell']))['runs']
            self.assertEqual([r['tag'] for r in p[:4]], [r['tag'] for r in reversed(p[4:8])])
            self.assertEqual((len(p), p[0]['sha'], p[0]['dll_sha256']), (20, h.BASE, h.DLL))
        for key, value in [('candidate_sha',h.BASE), ('candidate_sha',h.lab.BASE), ('reference_sha',h.lab.REVIEW),
                           ('candidate_dll_sha256',h.DLL), ('ghost503',True), ('study','filters'), ('study','E')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                h.plan(dict(config(), **{key:value}))

    def test_all_arms(self):
        for study, cell in (('total', 3), ('halo', 2), ('off', 1), ('probe', 1), ('filters', 3)):
            with self.subTest(study=study):
                doc = h.plan(config(cell, study, study=='filters'))
                for i, row in enumerate(doc['runs']):
                    fixture(self.folder, row, i)
                result = h.analyze(doc, self.folder)
                self.assertEqual(result['status'], 'GEÇTİ')
                self.assertFalse(result['hardware_accepted'])
                if study == 'filters':
                    for tag in ('B-A','D-C','C-A','D-B'):
                        self.assertEqual(result['comparisons'][tag]['warm_nr_gpu_ms_paired_delta_ms'], [0]*5)

    def test_corrupt_proof(self):
        target = h.plan(config(3))['runs'][1]
        row = copy.deepcopy(target)
        proof = fixture(self.folder, row, 0)
        for key, value in [('input_id',1), ('source_id',1), ('model','Small'), ('model_sha256','e'*64),
                           ('power',3), ('variant','R0'), ('current',False), ('network_calls',0),
                           ('gpu_ms',float('nan')), ('cpu_ms',float('inf')), ('halo_executed',False),
                           ('executed_path','off'), ('on_time',False), ('generated',1), ('nr_history_ready',False)]:
            with self.subTest(key=key):
                bad = copy.deepcopy(proof)
                bad['frames'][1][key] = value
                (self.folder/row['proof']).write_text(json.dumps(bad))
                try:
                    report = h.evaluate(self.folder, row, target, set())
                except ValueError:
                    continue
                self.assertTrue(report['reasons'])
        for key, value in [('frames',proof['frames'][1:]), ('window',dict(proof['window'],sha=h.BASE)),
                           ('runtime_sha256','f'*64), ('dll_sha256',h.DLL), ('capture_seconds',85), ('kind','hardware')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                (self.folder/row['proof']).write_text(json.dumps(dict(proof, **{key:value})))
                h.evaluate(self.folder, row, target, set())

    def test_order_noise_latency(self):
        doc = h.plan(config())
        for i, row in enumerate(doc['runs']):
            proof = fixture(self.folder, row, i)
            if row['tag']=='K3':
                for frame in proof['frames']:
                    frame['input_to_display_ms'] += 2
                (self.folder/row['proof']).write_text(json.dumps(proof))
        report = h.analyze(doc, self.folder)
        self.assertIn('extra_latency', report['reasons'])
        self.assertEqual(report['status'], 'KALDI')
        for r in doc['runs']:
            r['latency_verified'] = False
        self.assertEqual(h.analyze(doc, self.folder)['status'], 'BELİRSİZ')
        for invalid in (doc['runs'][:-1], list(reversed(doc['runs']))):
            with self.assertRaises(ValueError):
                h.analyze(dict(doc, runs=invalid), self.folder)
        doc['runs'][1]['csv'] = doc['runs'][0]['csv']
        with self.assertRaisesRegex(ValueError, 'duplicated capture'):
            h.analyze(doc, self.folder)

    def test_unique_output_and_present_receipts(self):
        target = h.plan(config(3))['runs'][1]
        row = copy.deepcopy(target)
        proof = fixture(self.folder, row, 0)
        report = h.evaluate(self.folder, row, target, set())
        self.assertEqual((report['fps'], report['generated_fps'], report['total_fps'],
                          report['presented_fps'], report['displayed_fps']), (2, 4, 6, 6, 6))
        for field, value in [('result_id',10000), ('nr_completed',False),
                             ('generated_ids',[20000,20001]), ('generated_ids',[20002,20002]),
                             ('generated_ids',[20003]), ('present_ids',[1,2,3]),
                             ('present_ids',[4,4,6]), ('present_ids',[4,5,999])]:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                bad = copy.deepcopy(proof)
                bad['frames'][1][field] = value
                (self.folder/row['proof']).write_text(json.dumps(bad))
                h.evaluate(self.folder, row, target, set())

    def test_uniform_drop(self):
        # A/A similarity and the elapsed tolerance alone cannot prove every Present was displayed.
        doc = h.plan(config())
        for i, row in enumerate(doc['runs']):
            fixture(self.folder, row, i)
            path = self.folder/row['csv']
            path.write_text(path.read_text().replace(',500.0,Application,', ',NA,Application,', 1))
        result = h.analyze(doc, self.folder)
        self.assertEqual(result['status'], 'KALDI')
        self.assertIn('missing_display', result['reasons'])

    def test_relabelled_duplicate(self):
        target = h.plan(config(2))['runs'][0]
        row = copy.deepcopy(target)
        proof = fixture(self.folder, row, 0)
        seen = set()
        h.evaluate(self.folder, row, target, seen)
        row['window']['session'] = 'other-name'
        (self.folder/row['proof']).write_text(json.dumps(proof))
        path = self.folder/row['csv']
        path.write_bytes(path.read_bytes().replace(b'\n',b'\r\n'))
        with self.assertRaisesRegex(ValueError, 'duplicated timeline'):
            h.evaluate(self.folder, row, target, seen)

    def test_bound_and_stalls(self):
        doc = h.plan(config())
        for i, row in enumerate(doc['runs']):
            n = [180, 180, 180, 180, 176][row['pair']-1] if row['variant']=='K3' else 180
            fixture(self.folder, row, i, n)
        report = h.analyze(doc, self.folder)
        self.assertEqual(report['status'], 'BELİRSİZ')
        comparison = report['comparisons']['K3-R0']
        fps = comparison['fps']
        self.assertAlmostEqual(fps['paired_losses_pct'][-1], 100*(1-176/180))
        self.assertAlmostEqual(fps['mean_loss_pct'], 100*(1-176/180)/5)
        self.assertAlmostEqual(fps['upper95_pct'], fps['mean_loss_pct']*(1+h.lab.critical(4)))
        self.assertLess(fps['mean_loss_pct'], 1)
        self.assertGreater(fps['upper95_pct'], 1)
        self.assertFalse(fps['within_limit'])
        stats = h.timing([10]*1000+[34,51,101])
        self.assertEqual((stats['over33'],stats['over50'],stats['over100'],stats['jumps']), (3,2,1,3))


if __name__ == '__main__':
    unittest.main(verbosity=2)
