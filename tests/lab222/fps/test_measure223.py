"""Only synthetic timing and simulated proof files. No physical claims."""
import copy
import json
from pathlib import Path
import sys
import subprocess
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
    ctx.update(hardware=False, gpu='test adapter', work_extent='7x5', real_depth=depth, nr_path='Present', vsync=False,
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
        if row['boiling']:
            frame['boil'] = dict(motion=True,eligible=True,recorded=True,history=True,
                                 submitted=i+1,completed=i+1,completed_qpc=stamp+1000,changed_pixels=1)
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

    def test_capture_edge_intervals(self):
        # The 90 s label alone cannot justify more than two partial edge intervals.
        target = h.plan(config())['runs'][0]
        for span_ms, valid in ((89100,False), (90900,False), (89900,True), (90000,True)):
            with self.subTest(span_ms=span_ms):
                row = copy.deepcopy(target)
                n = 900
                proof = fixture(self.folder,row,0,n)
                first = row['window']['first_qpc']
                row['window']['end_qpc'] = first+span_ms*1000
                csv_path = self.folder / row['csv']
                lines = csv_path.read_text().splitlines()
                for j in range(n+1):
                    parts = lines[j+1].split(',')
                    parts[2] = str(first+j*span_ms*1000//n)
                    parts[3] = str(span_ms/n)
                    lines[j+1] = ','.join(parts)
                    if j<n:
                        proof['frames'][j]['qpc'] = int(parts[2])
                csv_path.write_text('\n'.join(lines))
                (self.folder / row['proof']).write_text(json.dumps(proof))
                if valid:
                    self.assertFalse(h.evaluate(self.folder,row,target,set())['reasons'])
                else:
                    with self.assertRaisesRegex(ValueError,'edge intervals'):
                        h.evaluate(self.folder,row,target,set())

    def test_missing_instrument_samples(self):
        target = h.plan(config())['runs'][0]
        for field in ('cpu_ms', 'gpu_ms'):
            with self.subTest(field=field):
                row = copy.deepcopy(target)
                proof = fixture(self.folder,row,0)
                proof['frames'][5][field] = 0
                (self.folder / row['proof']).write_text(json.dumps(proof))
                with self.assertRaisesRegex(ValueError,'empty timing'):
                    h.evaluate(self.folder,row,target,set())

    def test_real_measurement_order(self):
        # Manifest order is nominal. Validate the recorded clock windows independently.
        for mode in ('reversed', 'overlap', 'short-settle', 'mixed-frequency'):
            with self.subTest(mode=mode):
                doc = h.plan(config())
                for i, row in enumerate(doc['runs']):
                    proof = fixture(self.folder, row, 1-i if mode=='reversed' and i<2 else i)
                    if i != 1 or mode=='reversed':
                        continue
                    scale = 2 if mode=='mixed-frequency' else 1
                    shift = {'short-settle':-7000001, 'overlap':-15000000, 'mixed-frequency':0}[mode]
                    row['qpc_hz'] *= scale
                    row['window']['qpc_hz'] = row['qpc_hz']
                    for k in ('first_qpc','end_qpc'):
                        row['window'][k] = row['window'][k]*scale + shift
                    for frame in proof['frames']:
                        frame['qpc'] = frame['qpc']*scale + shift
                    (self.folder/row['proof']).write_text(json.dumps(proof))
                    csv_path = self.folder/row['csv']
                    lines = csv_path.read_text().splitlines()
                    for j in range(1,len(lines)):
                        parts = lines[j].split(',')
                        parts[2] = str(int(parts[2])*scale + shift)
                        lines[j] = ','.join(parts)
                    csv_path.write_text('\n'.join(lines))
                with self.assertRaisesRegex(ValueError, 'measurement chronology'):
                    h.analyze(doc,self.folder)

    def test_loaded_weights(self):
        # Integrity of known packages may not be inferred from agreement between two wrong files.
        weights = {1:'b9825303819d493e6ee007675ddef382f0326952570595a1b9b56084e0b3b649',
                   25:'7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33',
                   26:'2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd'}
        for cell, expected in weights.items():
            with self.subTest(cell=cell):
                cfg = config(cell)
                cfg['context'].update(hardware=True, gpu='AMD Radeon RX 9070 XT', model_sha256=expected)
                self.assertEqual(h.plan(cfg)['runs'][0]['context']['model_sha256'],expected)
                cfg['context']['model_sha256'] = weights[26 if cell==1 else 1]
                with self.assertRaisesRegex(ValueError, 'weight identity'):
                    h.plan(cfg)

    def test_path_population(self):
        # The set {bright,dual} alone loses coverage changes in both A/A and A/B comparisons.
        for altered in ('K3','K3_aa'):
            with self.subTest(altered=altered):
                doc = h.plan(config())
                for i, row in enumerate(doc['runs']):
                    proof = fixture(self.folder, row, i)
                    n = 179 if row['tag']==altered or (altered=='K3' and row['variant']=='K3') else 1
                    for frame in proof['frames'][:n]:
                        frame['executed_path'] = 'bright'
                    (self.folder/row['proof']).write_text(json.dumps(proof))
                report = h.analyze(doc,self.folder)
                self.assertIn('execution_changed', report['reasons'])
                self.assertEqual(report['status'], 'KALDI')

    def test_latency_samples(self):
        target = h.plan(config())['runs'][0]
        row = copy.deepcopy(target)
        proof = fixture(self.folder, row, 0)
        proof['frames'][1]['input_to_display_ms'] = 0
        (self.folder/row['proof']).write_text(json.dumps(proof))
        with self.assertRaisesRegex(ValueError,'latency samples'):
            h.evaluate(self.folder,row,target,set())

    def test_latency_tail(self):
        # Repeated slow inputs even though the median and every FPS counter match.
        for candidate, study in (('K3', 'total'), ('K2', 'stability')):
            with self.subTest(study=study):
                doc = h.plan(config(3,study))
                for i, row in enumerate(doc['runs']):
                    proof = fixture(self.folder,row,i)
                    if row['variant']==candidate:
                        for f in proof['frames'][::10]:
                            f['input_to_display_ms'] = 70
                        (self.folder/row['proof']).write_text(json.dumps(proof))
                report = h.analyze(doc,self.folder)
                first = report['pairs'][0]
                self.assertEqual([first[k]['latency']['median_ms'] for k in ('R0',candidate)],[10,10])
                self.assertEqual([first[k]['latency']['p95_ms'] for k in ('R0',candidate)],[10,70])
                self.assertEqual([first[k]['latency']['over50'] for k in ('R0',candidate)],[0,18])
                self.assertIn('extra_latency', report['reasons'])
                self.assertEqual(report['status'],'KALDI')
                comp = report['comparisons'][candidate+'-R0']
                self.assertEqual(comp['latency_bounds']['mean_ms']['paired_delta_ms'],[6]*5)
                self.assertEqual(comp['latency_bounds']['p95_ms']['lower95_ms'],60)

    def test_latency_balanced_mean(self):
        # Same mean, median, FPS and spike counts. A persistent tail regression still matters.
        doc = h.plan(config(2))
        for i, row in enumerate(doc['runs']):
            proof = fixture(self.folder,row,i)
            if row['variant']=='K3':
                for frame, stale in zip(proof['frames'][::10],proof['frames'][1::10]):
                    frame['input_to_display_ms'] = 12
                    stale['input_to_display_ms'] = 8
                (self.folder/row['proof']).write_text(json.dumps(proof))
        report = h.analyze(doc,self.folder)
        self.assertIn('extra_latency', report['reasons'])
        stats = report['comparisons']['K3-R0']['latency_bounds']
        self.assertEqual(stats['mean_ms']['lower95_ms'],0)
        self.assertEqual(stats['p95_ms']['lower95_ms'],2)

    def test_single_network_call(self):
        target = h.plan(config(26))['runs'][0]
        self.assertEqual(target['context']['method'],'single')
        row = copy.deepcopy(target)
        proof = fixture(self.folder,row,0)
        self.assertEqual(h.evaluate(self.folder,row,target,set())['network_per_real'],1)
        for frame in proof['frames']:
            frame['network_calls'] = 2
        row['telemetry']['network_calls'] *= 2
        (self.folder/row['proof']).write_text(json.dumps(proof))
        with self.assertRaisesRegex(ValueError,'single pass'):
            h.evaluate(self.folder,row,target,set())

    def test_work_extent(self):
        for extent in ('-1x0','0x1080','1856x1152x2','1920.0x1080','unknown'):
            cfg = config()
            cfg['context']['work_extent'] = extent
            with self.subTest(extent=extent), self.assertRaisesRegex(ValueError,'work extent'):
                h.plan(cfg)
        for extent in ('1856x1152','1856×1152','127 X 63'):
            cfg = config()
            cfg['context']['work_extent'] = extent
            self.assertEqual(h.plan(cfg)['runs'][0]['context']['work_extent'],extent)

    def test_boiling_proof(self):
        for tag in ('A','C','D'):
            target = next(row for row in h.plan(config(3,'filters',True))['runs'] if row['tag']==tag)
            row = copy.deepcopy(target)
            proof = fixture(self.folder,row,0)
            cases = [('unexpected',dict(recorded=True))] if tag=='A' else [
                ('missing',None), ('no_motion',dict(motion=False)), ('ineligible',dict(eligible=False)),
                ('no_work',dict(recorded=False)), ('history_gap',dict(history=False)),
                ('serial_reuse',dict(submitted=1)), ('pending',dict(completed=1)),
                ('future',dict(completed=3)), ('early',dict(completed_qpc=1)),
                ('device_lost',dict(completed=2**64-1)), ('bad_pixels',dict(changed_pixels=-1))]
            if tag=='D':
                cases.append(('split_ticket',dict(submitted=3,completed=3)))
            for label,edit in cases:
                with self.subTest(tag=tag,label=label):
                    bad = copy.deepcopy(proof)
                    fr = bad['frames'][1]
                    if edit is None:
                        fr.pop('boil',None)
                    else:
                        fr.setdefault('boil',{}).update(edit)
                    (self.folder/row['proof']).write_text(json.dumps(bad))
                    try:
                        result = h.evaluate(self.folder,row,target,set())
                    except ValueError:
                        continue
                    self.assertTrue(result['reasons'],label)

    def test_boiling_history_and_activity(self):
        # C has no #503 coverage. Verify Boiling independently on a no-depth route as well.
        cfg = config()
        cfg['boiling'] = .2
        target = h.plan(cfg)['runs'][0]
        row = copy.deepcopy(target)
        proof = fixture(self.folder,row,0)
        def evaluate():
            (self.folder/row['proof']).write_text(json.dumps(proof))
            return h.evaluate(self.folder,row,target,set())
        verified = evaluate()
        self.assertFalse(verified['reasons'])
        self.assertTrue('boil' in verified,'missing independent Boiling counters')
        self.assertEqual(verified['boil']['history'],180)
        self.assertEqual(verified['boil']['completed'],180)
        for fr in proof['frames']:
            fr['boil']['changed_pixels']=0
        self.assertIn('boil_no_changes',evaluate()['reasons'])
        proof['frames'][3]['boil']['changed_pixels']=2
        proof['boil_reset_events']=[]
        for idx in range(2):
            fr = proof['frames'][idx]
            name = 'cut-'+str(idx)
            fr['boil'].update(history=False,changed_pixels=0,reason='cut',reset_event=name)
            proof['boil_reset_events'].append(dict(event=name,reason='cut',input_id=fr['input_id'],qpc=fr['qpc']))
            validated = evaluate()
            self.assertEqual('boil_insufficient_history' in validated['reasons'],idx==1)
            self.assertEqual(validated['boil']['longest_without_history'],idx+1)
            if idx==0:
                self.assertFalse(validated['reasons'])

    def test_boiling_shared_fence(self):
        target = next(r for r in h.plan(config(3,'filters',True))['runs'] if r['tag']=='D')
        row = copy.deepcopy(target)
        proof = fixture(self.folder,row,0)
        for fr in proof['frames']:
            fr['boil']['submitted']*=2
            fr['boil']['completed']*=2
        (self.folder/row['proof']).write_text(json.dumps(proof))
        with self.assertRaisesRegex(ValueError,'shared ticket'):
            h.evaluate(self.folder,row,target,set())

    def test_latency_components(self):
        # Without optical timing, report only the available segments, never a sum.
        target = h.plan(config(3))['runs'][0]
        row = copy.deepcopy(target)
        proof = fixture(self.folder,row,0)
        row['latency_verified'] = False
        for fr in proof['frames']:
            fr.update(queue_ms=0, input_ms=2, simulation_ms=3)
            del fr['input_to_display_ms']
        path = self.folder/row['proof']
        path.write_text(json.dumps(proof))
        partial = h.evaluate(self.folder,row,target,set())
        self.assertIn('latency_verified',partial['reasons'])
        self.assertNotIn('latency',partial)
        self.assertTrue('latency_parts' in partial,'missing component report')
        self.assertEqual(partial['latency_parts']['missing'],['present_ms'])
        self.assertEqual(partial['latency_parts']['queue_ms']['median_ms'],0)
        self.assertEqual(partial['latency_parts']['simulation_ms']['median_ms'],3)
        for field, value in (('queue_ms',-1),('input_ms',float('nan')),('present_ms',1)):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError,'component'):
                bad = copy.deepcopy(proof)
                bad['frames'][0][field]=value
                path.write_text(json.dumps(bad))
                h.evaluate(self.folder,row,target,set())

    def test_latency_aa_drift(self):
        # Within-version repeats move systematically even with identical main arms.
        for offset in (-1,1):
            with self.subTest(offset=offset):
                doc = h.plan(config())
                for i,row in enumerate(doc['runs']):
                    proof = fixture(self.folder,row,i)
                    if row['tag'].endswith('_aa'):
                        for frame in proof['frames']:
                            frame['input_to_display_ms'] += offset
                        (self.folder/row['proof']).write_text(json.dumps(proof))
                report = h.analyze(doc,self.folder)
                self.assertEqual(report['status'],'BELİRSİZ')
                self.assertIn('aa_latency_drift',report['reasons'])
                for arm in ('R0','K3'):
                    self.assertEqual(report['aa_latency_noise_ms'][arm]['mean_ms'],1)
                    control = report['comparisons'][arm+'_aa-'+arm]['latency_bounds']
                    self.assertEqual(control['p95_ms']['mean_delta_ms'],offset)

    def test_stability_only(self):
        for study in ('stability','stability-probe','stability-filters'):
            with self.subTest(study=study):
                doc = h.plan(config(3, study, study=='stability-filters'))
                for i, row in enumerate(doc['runs']):
                    fixture(self.folder, row, i)
                self.assertEqual(set(r['variant'] for r in doc['runs']),
                                 {'R0','K2'} if study=='stability' else {'K2'})
                report = h.analyze(doc,self.folder)
                self.assertEqual(report['status'], 'GEÇTİ')
                self.assertFalse(report['hardware_accepted'])
                script = Path(h.__file__)
                plans = self.folder/'runs.json'

                def check_cli(expected):
                    plans.write_text(json.dumps(doc))
                    cli = subprocess.run([sys.executable,'-X','utf8','-IB',script,'analyze',plans], text=True,
                                         encoding='utf-8', capture_output=True)
                    self.assertEqual(cli.returncode, expected, cli.stderr)
                    if expected == 1:
                        self.assertIn('measurement chronology',cli.stderr)
                    else:
                        summary = json.loads(cli.stdout)
                        self.assertEqual(summary['status'], 'GEÇTİ' if expected==0 else 'BELİRSİZ')
                        self.assertFalse(summary['hardware_accepted'])

                check_cli(0)
                doc['runs'][1]['latency_verified'] = False
                check_cli(2)
                for i,row in enumerate(doc['runs'][:2]):
                    fixture(self.folder,row,1-i)
                check_cli(1)
                for i,row in enumerate(doc['runs'][:2]):
                    fixture(self.folder,row,i)
                row = next(r for r in doc['runs'] if r['variant']=='K2')
                path = self.folder/row['proof']
                proof = json.loads(path.read_text())
                proof['frames'][0]['correction_enabled'] = True
                path.write_text(json.dumps(proof))
                with self.assertRaisesRegex(ValueError,'inactive or wrong halo path'):
                    h.analyze(doc,self.folder)


if __name__ == '__main__':
    unittest.main(verbosity=2)
