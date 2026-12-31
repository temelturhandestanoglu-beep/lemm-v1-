"""Synthetic unit tests only. No Windows, GPU or gameplay evidence."""
import hashlib
import io
import itertools
import json
from pathlib import Path
import tempfile
import unittest

if __package__:
    from . import windows_audit as a, verify_frames as frames
else:
    import windows_audit as a, verify_frames as frames

NS = 10**9
TAG = '1'*64
SPEC = dict(name='test-next', sha256=TAG, width=32, params=311, format='test')
SETUP = dict(installation='2'*64, binary='3'*64, shader='4'*64, runtime='5'*64,
             route_script='6'*64, level='easy', window='windowed', graphics='7'*64,
             renderer='Synthetic / 3.3', driver='Test 1', adapter_luid='0'*16,
             vsync=0, fps_cap=0, fg=False)


def legacy(case):
    out = io.StringIO()
    out.write('frame,tick,play,on,applied,inputs,x,y,z,w,h,ms,cpu,copy,features,compose\n')
    hz = 45 if case == 'slow45' else 75
    for i in range(1, 121 + 121*hz):
        on = int(case != 'first_only' or i == 1)
        w,h = (320,180) if case == 'wrong_size' else (2560,1440)
        t = min(i,1300) if case == 'stall' else i
        out.write(f'{i},{t},1,{on},{on},1,{t},0,0,{w},{h},{1000/hz},1,1,1,1\n')
    out.seek(0)
    return out


def rows(n=7200, role='B', *, size=(2560,1440), hz=60, override=None):
    yield a.HEADER + '\n'
    start = 120 if role in ('A','B') else 0
    last = 0
    for i in range(1,n+start+1):
        elapsed = round(i*NS/hz)
        r = dict(frame=i,tick=round(i*90/hz),w=size[0],h=size[1],play=1,
                 on=int(role != 'A'),applied=int(role != 'A'),inputs=i,
                 rssKiB=128,x=i,y=0,z=0,end=elapsed,ms=0,cpu=.1,copy=1,features=2,compose=3)
        if override:
            override(i,r)
        r['ms'] = f"{(r['end']-last)/1e6:.6f}" if i>1 else 0
        last = r['end']
        r['end'] = f"{r['end']/NS:.9f}"
        yield ','.join(str(v) for v in r.values()) + '\n'


def stats(*args,role='B',**kwargs):
    return a.summarize(rows(*args,role=role,**kwargs),role,2560,1440)


class Physics(unittest.TestCase):
    def test_ek_a(self):
        for case in ('control75','first_only','wrong_size','slow45','stall'):
            with self.subTest(case=case):
                info=a.summarize(legacy(case),'B',2560,1440,legacy=True)
                result=a.decide(info)
                self.assertTrue(result['readable'])
                self.assertFalse(result['native'])
                if case != 'control75':
                    self.assertFalse(result['targets'])
                if case != 'stall':
                    self.assertAlmostEqual(info['fps'],45 if case=='slow45' else 75,5)
                if case=='stall':
                    self.assertLess(info['credited_s'],20)
                if case=='first_only':
                    self.assertIn('on',result['issues'])
                if case=='wrong_size':
                    self.assertIn('resolution',result['issues'])

    def test_positive_boundary(self):
        info=stats()
        self.assertEqual(info['fps'],60)
        self.assertEqual(info['credited_s'],120)
        self.assertEqual(info['distinct'],7200)
        self.assertTrue(a.decide(info)['targets'])
        self.assertFalse(a.decide(info)['native'])

    def test_59_99_and_short(self):
        r=a.decide(stats(hz=59.99))
        self.assertTrue(r['valid'])
        self.assertFalse(r['targets'])
        self.assertIn('fps',r['missed'])
        self.assertFalse(a.decide(stats(7199))['valid'])
        r=a.decide(stats(999,hz=8))
        self.assertIn('steps',r['issues'])

    def test_p99_boundary(self):
        for ns in (16667000,16668000):
            def apply(i,r):
                if i>120 and i%2==1:
                    r['end']=round((i-1)*NS/60)+ns
            info=stats(override=apply)
            self.assertEqual(info['p99_ms'],ns/10**6)
            self.assertEqual(info['fps'],60)
            self.assertEqual(a.decide(info)['targets'],ns==16667000)
            self.assertEqual(info['clusters'],3600 if ns>16667000 else 0)
            self.assertEqual(info['slow_n'],72)
            self.assertAlmostEqual(info['low1'],1e9/ns)

    def test_repeat_and_skip(self):
        data=stats(14400,hz=120)
        self.assertEqual(data['presentations'],14400)
        self.assertEqual(data['distinct'],10800)
        self.assertEqual(data['fps'],90)
        self.assertTrue(a.decide(data)['targets'])
        data=stats(5400,hz=45)
        self.assertEqual(data['distinct'],5400)
        self.assertEqual(data['fps'],45)
        self.assertFalse(a.decide(data)['targets'])

    def test_invalid_stream(self):
        for change in ({'on':0},{'applied':0},{'frame':1199},{'w':320},
                       {'tick':1},{'inputs':1}):
            with self.subTest(change=change):
                def edit(i,r):
                    if i==1200:
                        r.update(change)
                self.assertFalse(a.decide(stats(override=edit))['valid'])
        def duplicate(i,r):
            if i%2:
                r['tick']=round((i-1)*90/60)
        duplicate_info=stats(override=duplicate)
        self.assertEqual(duplicate_info['fps'],30)
        self.assertFalse(a.decide(duplicate_info)['targets'])
        def jump(i,r):
            if i>=1001:
                r['tick']+=90000
        self.assertIn('physics',a.decide(stats(override=jump))['issues'])
        def static(i,r):
            r['x']=0
        self.assertIn('motion',a.decide(stats(override=static))['issues'])

    def test_stall_gap(self):
        def freeze(i,r):
            if i>=241:
                r['tick']=360
        v=stats(override=freeze)
        self.assertEqual(v['credited_s'],2)
        self.assertEqual(v['worst_ms'],118000)
        self.assertEqual(v['gaps'],1)
        def jump(i,r):
            if i>=241:
                r['end']+=1799*NS
        v=stats(300,override=jump,role='continuous')
        self.assertLess(v['credited_s'],5)
        self.assertGreater(v['worst_ms'],1799000)
        self.assertEqual(v['first_gaps'][0]['frame'],241)
        self.assertFalse(a.decide(v)['valid'])

    def test_long(self):
        good=stats(3601,hz=2,role='continuous')
        self.assertEqual(good['credited_s'],1800)
        self.assertTrue(a.decide(good)['targets'])
        def off(i,r):
            if i==2:
                r.update(on=0,applied=0)
        self.assertFalse(a.decide(stats(3603,hz=2,role='continuous',override=off))['valid'])
        def menu(i,r):
            if 3<=i<=5:
                r.update(play=0,applied=0)
            if i==7:
                r.update(w=2624,h=1476)
            if 10<=i<=14:
                r.update(on=0,applied=0)
        cycle=stats(3607,hz=2,role='cycle',override=menu)
        self.assertEqual(cycle['credited_s'],1800)
        self.assertTrue(a.decide(cycle)['targets'])
        self.assertFalse(a.decide(stats(3606,hz=2,role='cycle',override=menu))['valid'])


def mock_session(root,plan,i,*,mutate=None):
    job=plan['sessions'][i]
    run=root/job['session']
    run.mkdir()
    role=job['role']
    default=role!='A'
    def tweak(j,r):
        r['rssKiB']+=i
        if mutate:
            mutate(j,r)
    raw=''.join(rows(role=role,size=(job['width'],job['height']),override=tweak))
    (run/'frames.csv').write_text(raw,encoding='ascii')
    request=a.request(plan,job)
    (run/'run.json').write_bytes(a.canonical(request))
    log=(f"GL {SETUP['renderer']} vsync 0\nLNR session {job['session']} {a.digest(plan)}\n"
         f"LNR loaded {TAG} test-next 32 311\n")
    if default:
        log+=f"toggle 0 1\nLNR evaluated {TAG} 1\n"
    log+='frames 7320 play 7320 seconds 121.98333 tick 10980 initMs 1.34 errors 0\n'
    (run/'run.log').write_text(log,encoding='ascii')
    start=(1+i*140)*NS
    a.seal(run,i+10,start,start+130*NS,0)
    return run


class Bundle(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(prefix='Yapay ölçüm ')
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.plan=a.make_plan(SPEC,'7'*64,SETUP,'test-test')

    def test_suite_and_seal(self):
        jobs=self.plan['sessions']
        self.assertEqual(''.join(j['role'] for j in jobs),'ABBAABABBAAB')
        for i in range(12):
            mock_session(self.root,self.plan,i)
        result=a.audit_suite(self.root,self.plan)
        self.assertTrue(result['valid'])
        self.assertTrue(result['targets'])
        self.assertEqual(result['pairs'][2]['B_minus_A']['mean_ms'],0)
        self.assertFalse(result['native'])
        self.assertFalse(a.audit_suite(self.root,self.plan,result['ledger'])['native'])
        self.assertIn('external seal mismatch',a.audit_suite(self.root,self.plan,'a'*64)['issues'])

    def test_missing_pair_and_plan(self):
        mock_session(self.root,self.plan,0)
        result=a.audit_suite(self.root,self.plan)
        self.assertFalse(result['valid'])
        self.assertFalse(result['readable'])
        self.plan['sessions'][0]['width']=320
        with self.assertRaises(ValueError):
            a.audit_suite(self.root,self.plan)

    def test_binding(self):
        run=mock_session(self.root,self.plan,1)
        job=self.plan['sessions'][1]
        def read():
            return a.audit_one(self.root,self.plan,job)
        self.assertTrue(read()['targets'])
        with self.assertRaises(FileExistsError):
            a.seal(run,1,1,2,0)
        request=a.request(self.plan,job)
        for change in ({'model':'9'*64},{'package':'a'*64},{'session':'other'},
                       {'route':1},{'capture':True},{'training':True}):
            (run/'run.json').write_bytes(a.canonical(dict(request,**change)))
            self.assertIn('manifest',read()['issues'])
        (run/'run.json').write_bytes(a.canonical(request))
        log=(run/'run.log').read_text()
        for original,modified,issue in ((TAG,'a'*64,'loaded'),
                                       (job['session'],'another','session'),
                                       ('tick 10980','tick 5000','termination')):
            (run/'run.log').write_text(log.replace(original,modified))
            self.assertIn(issue,read()['issues'])
        (run/'run.log').write_text(log)
        raw=(run/'frames.csv').read_text()
        (run/'frames.csv').write_text(raw.replace(',129,',',130,',1))
        self.assertIn('overwritten',read()['issues'])
        self.assertTrue(read()['readable'])
        (run/'frames.csv').write_text('partial')
        self.assertFalse(read()['readable'])

    def test_lifetime_and_observations(self):
        run=mock_session(self.root,self.plan,1)
        receipt=json.loads((run/'finish.json').read_bytes())
        receipt['stop_ns']=122*NS
        (run/'finish.json').write_bytes(a.canonical(receipt))
        report=a.audit_one(self.root,self.plan,self.plan['sessions'][1])
        self.assertIn('lifetime',report['issues'])
        self.assertFalse(report['observed']['physical'])
        self.assertIsNone(report['observed']['vram_peak_bytes'])
        self.assertIsNone(report['observed']['input_to_display_ms'])

    def test_wrong_source(self):
        plan=a.make_plan(SPEC,'7'*64,SETUP,'test-test',source='windows-x64')
        mock_session(self.root,plan,1)
        self.assertIn('native evidence',a.audit_one(self.root,plan,plan['sessions'][1])['issues'])


class Frames(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.folder=Path(t.name)
        self.play=[]
        self.sample_ids=(3,7,24,41,53,60,160,182)
        for i in range(1,183):
            on=int(7<=i<=40 or i>=53)
            self.play.append(dict(frame=i,tick=i,w=16,h=16,play=1,on=on,applied=on))
            if i not in self.sample_ids:
                continue
            x=bytes([i,42,12,128])*256
            y=bytes([i,43,12,128])*256 if on else x
            for key,data in zip('XYZP',(x,y,y,y)):
                (self.folder/f'{i}{key}.rgba').write_bytes(data)
            if i in (24,60,160):
                for key in 'DBTU':
                    (self.folder/f'{i}{key}.rgba').write_bytes(x if key in 'DB' else x*4)

    def check(self,delta=0):
        def prediction(folder,player,env,w,h,x,y):
            return max(abs(y[i]-43) for i in range(1,len(y),4))+delta
        return frames.verify_frames(self.folder,self.folder,{},self.play,reference=prediction)

    def test_multiple(self):
        result=self.check(1)
        self.assertEqual([r['id'] for r in result['frames'] if r['cpu_max_code'] is not None],
                         [7,24,53,60,160,182])
        self.assertEqual(result['reference_repeats'],3)
        self.assertIsNone(result['monitor'])
        self.assertTrue(result['alpha_preserved'])

    def test_late_corruption(self):
        for i in (53,160,182):
            p=self.folder/f'{i}Y.rgba'
            original=p.read_bytes()
            p.write_bytes(original[:1]+bytes([45])+original[2:])
            with self.assertRaisesRegex(ValueError,'CPU'):
                self.check()
            p.write_bytes(original)

    def test_alpha_rgb_and_missing(self):
        self.assertEqual(frames.parity(b'ABC1',b'ABC2'),dict(raw=False,rgb=True,alpha=False))
        self.assertEqual(frames.parity(b'ABC1',b'ACB1'),dict(raw=False,rgb=False,alpha=True))
        for file in ('3Y','7Y','24D','60B','160T','182P'):
            p=self.folder/(file+'.rgba')
            original=p.read_bytes()
            p.write_bytes(original[:-1]+b'\x01')
            with self.assertRaisesRegex(ValueError,'alpha'):
                self.check()
            p.write_bytes(original)
        (self.folder/'182X.rgba').rename(self.folder/'missing')
        with self.assertRaisesRegex(ValueError,'missing'):
            self.check()

    def test_more_toggles(self):
        self.play[81].update(on=0,applied=0)
        with self.assertRaisesRegex(ValueError,'missing'):
            self.check()


class SecondaryChecks(unittest.TestCase):
    def test_clock_and_capture(self):
        stream=rows()
        raw=list(stream)
        fields=raw[51].split(',')
        fields[12]='0.834'
        raw[51]=','.join(fields)
        self.assertIn('clock',a.decide(a.summarize(raw,'B',2560,1440))['issues'])
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            plan=a.make_plan(SPEC,'7'*64,SETUP,'test-test')
            job=plan['sessions'][1]
            folder=mock_session(root,plan,1)
            (folder/'4X.rgba').write_bytes(b'test')
            self.assertFalse(a.audit_one(root,plan,job)['valid'])

    def test_bound_process_and_no_surrogate_latency(self):
        setup=dict(SETUP,renderer='AMD Radeon RX 9070 XT / 4.6',adapter_luid='1'*16)
        plan=a.make_plan(SPEC,'7'*64,setup,'mock-perf',kind='long')
        job=plan['sessions'][1]
        receipt=dict(pid=100,start_ns=1)
        info=dict(wall_ns=1800*NS)
        raw=dict(pid=100,start_ns=1,session=job['session'],api='WGL',physical=True,
                 renderer=setup['renderer'],driver=setup['driver'],wgl_luid='1'*16,adapter_luid='1'*16,
                 camera_changes=2,direction_changes=3,gpu_ms=1.25,queue_ms=.75,
                 fg=False,capture=False,readback=False,training=False,build=False,
                 other_game=False,heavy_diagnostics=False,menu=1,focus_loss=1,focus_restore=1,
                 load=1,reentry=1,gpu_errors=0,black_frames=0,freezes=0,resource_leaks=0,
                 vram_allocations=[[60*i*NS,475_000_000+i] for i in range(31)])
        def monitor(**changes):
            return a.monitor(dict(raw,**changes),receipt,plan,job,info)
        self.assertIsNone(monitor(input_to_display_ms=2)['input_to_display_ms'])
        self.assertTrue(monitor()['complete'])
        self.assertEqual(monitor()['vram_post_minute_delta_bytes'],29)
        for change in ({'pid':101},{'wgl_luid':'0'*16},{'camera_changes':0},{'capture':True},
                       {'vram_allocations':[]},{'menu':0},{'focus_loss':0},{'load':0},
                       {'gpu_errors':1},{'resource_leaks':1},{'black_frames':1},{'freezes':1}):
            self.assertFalse(monitor(**change)['complete'])
        for fake in ('WARP','SwiftShader','llvmpipe','lavapipe','Xvfb'):
            plan['settings']['renderer']=fake
            self.assertFalse(monitor(renderer=fake)['physical'])


if __name__=='__main__':
    unittest.main()
