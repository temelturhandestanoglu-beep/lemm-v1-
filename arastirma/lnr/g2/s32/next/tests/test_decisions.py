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
