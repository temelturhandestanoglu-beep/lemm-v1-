import unittest,copy
from vault import HERE,sha,read
import verdict as v

class Decisions(unittest.TestCase):
    def test_real_live_records_and_damage(self):
        keys=['evidence/r32-cycle.json','evidence/r32-negative.json','evidence/r32-parity.json',
              'high/r32-high.json.gz','taa/evidence/r32.json']
        args=[read(k) for k in keys]+[sha(HERE/'models/r32.lnr')]
        self.assertEqual(v.transport(*args),v.PASS)
        for k,value in [('error',2),('center',63),('frame',-1)]:
            bad=copy.deepcopy(args)
            bad[0]['play'][2]['selected'][-1][k]=value
            self.assertEqual(v.transport(*bad),v.FAIL)
        args[4]['groups']['fence']['frames'][2]['hashes']['B']='wrong'
        self.assertEqual(v.transport(*args),v.FAIL)

    def test_all_required(self):
        # Algorithm-only truth table. No fabricated session goes through the hardware path.
        def combine(a):
            return v.decide(*a[:7],dict(closer=a[7],appearance=a[8]),a[9])
        yes=[v.PASS]*10
        self.assertTrue(combine(yes)['accepted'])
        for i in range(10):
            for bad in (v.NONE,v.UNKNOWN,v.FAIL):
                x=yes.copy()
                x[i]=bad
                self.assertFalse(combine(x)['accepted'])
        yes[2]=v.FAIL
        self.assertEqual(combine(yes)['gates']['E'],v.FAIL)

    def test_synthetic_cannot_be_physical(self):
        self.assertEqual(v.hardware({},'a','b')[0],v.NONE)
        one=dict(kind='speed',reviewed=True,model='a',package='b',native=False,
                 valid=True,source='synthetic',targets=True)
        self.assertEqual(v.hardware(dict(speed=one),'a','b')[0],v.UNKNOWN)
        with self.assertRaises(ValueError):v.hardware(dict(speed=one),'a','wrong')

    def test_current(self):
        tag=sha(HERE/'models/r32.lnr')
        r=v.evaluate(dict(model=tag,verified=True))
        self.assertFalse(r['accepted'])
        self.assertEqual(r['gates'],dict(A=v.PASS,B=v.FAIL,C=v.FAIL,D=v.PASS,E=v.FAIL,
                                          F=v.NONE,G=v.NONE,H=v.UNKNOWN))
        with self.assertRaises(ValueError):v.evaluate(dict(model='x',verified=True))

class FinalCandidate(unittest.TestCase):
    def test_synthetic_success_cannot_hide_regression(self):
        tag=sha(HERE/'models/r42.lnr')
        report=v.evaluate(dict(model=tag,verified=True))
        self.assertEqual(report['candidate'],'r42')
        self.assertTrue(all(all(q.values()) for q in report['geometry'].values()))
        self.assertEqual(report['temporal'],{'fp32':[],'srgb8':[]})
        self.assertGreater(report['regression_trails']['ray2_fp32']['ghost1'],.0004)
        self.assertGreater(report['regression_trails']['light32_srgb8']['reverse7p'],.001)
        self.assertEqual(report['gates']['C'],v.FAIL)
        self.assertEqual(report['gates']['D'],v.PASS)
        self.assertEqual(report['gates']['E'],v.FAIL)
        self.assertFalse(report['accepted'] or report['exam_opened'])

    def test_exam_flags_are_independent(self):
        tag=sha(HERE/'models/r42.lnr')
        # No files are opened by the exam reader. Exercise only the status projection.
        partial=dict(split='exam',measured=1,lock='sentinel',model=tag,closer=v.PASS,appearance=v.UNKNOWN)
        report=v.evaluate(dict(model=tag,verified=True),silver=partial)
        self.assertTrue(report['silver_exam_opened'] and report['exam_opened'])
        self.assertFalse(report['physical_exam_opened'])
        self.assertEqual(report['gates']['F'],v.UNKNOWN)

    def test_exposure_scope(self):
        d=read('temporal/evidence/exposure.json.gz')
        self.assertEqual(d['independent_families'],1)
        self.assertEqual(d['source'],sha(HERE/'exposure.py'))
        for name,info in d['trials'].items():
            self.assertEqual(sha(HERE/'models'/(name+'.lnr')),info['sha256'])
            self.assertEqual(len(set((x['mode'],x['scale'],x['flipped']) for x in info['rows'])),32)
            self.assertEqual(any(x['any_unresolved'] for x in info['rows']),name!='r42')

    def test_archive_is_bound_to_current_candidate(self):
        import zipfile,json,hashlib
        w=read('evidence/r42-windows.json')
        path=HERE/'delivery/r42-win-source.zip'
        self.assertEqual(w['archive'],sha(path))
        self.assertEqual(w['model'],sha(HERE/'models/r42.lnr'))
        with zipfile.ZipFile(path) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(len(z.namelist()),22)
            self.assertEqual(hashlib.sha256(z.read('package.json')).hexdigest(),w['package'])
            manifest=json.loads(z.read('package.json'))
            self.assertEqual(manifest['candidate']['version'],14)
            self.assertEqual(z.read('selected.lnr'),(HERE/'models/r42.lnr').read_bytes())
            self.assertEqual(set(z.namelist()),set(manifest['files'])|{'LNR.ps1','package.json'})
            for k,expected in manifest['files'].items():
                self.assertEqual(hashlib.sha256(z.read(k)).hexdigest(),expected)
            self.assertIn(w['package'].encode(),z.read('LNR.ps1'))
