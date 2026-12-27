import json
import unittest
import numpy as np
import cifteksen as c


class Tests(unittest.TestCase):
    def sample(self,case='still'):
        return next(c.old.stimuli(case,'opponent',0))[0]

    def test_gate(self):
        v=np.array([[0,0,0],[0,1,2],[-3,2,0],[0,-4,0]],dtype=np.float32)
        np.testing.assert_array_equal(c.gate(v,2),[1,1,.5,0])

    def test_no_diagonal(self):
        args=self.sample('unseen')
        a=c.estimate(*args)
        for z in args[:4]:
            z[:,c.DIAGONALS]=np.nan
        for got,want in zip(c.estimate(*args),a):
            np.testing.assert_array_equal(got,want)
        src=(c.HERE/'cifteksen.glsl').read_text()
        for k in c.DIAGONALS:
            self.assertNotIn(f'g_place[{k}]',src)
        for k in c.AXES:
            self.assertEqual(src.count(f'g_place[{k}]'),1)
        for name in ('imageLoad','texelFetch','barrier','imageStore','v4_picture'):
            self.assertNotIn(name+'(',src)

    def test_pair_and_axis_exchange(self):
        args=self.sample('tainted')
        expected=c.estimate(*args)
        for order in ((6,5,8,7),(7,8,5,6),(8,7,5,6)):
            for out,ref in zip(c.estimate(*args,indices=order),expected):
                np.testing.assert_array_equal(ref,out)

    def test_zero_history(self):
        args=self.sample('invalid')
        args[2][:]=np.nan
        args[3][:]=np.nan
        got,cc,ww=c.estimate(*args)
        np.testing.assert_array_equal(got,args[1][:,0])
        np.testing.assert_array_equal(cc,0)
        np.testing.assert_array_equal(ww,0)

    def test_unconfirmed(self):
        args=self.sample()
        args[4][:,[6,8]]=0
        got,cc,ww=c.estimate(*args)
        np.testing.assert_array_equal(ww,0)
        self.assertTrue((cc<=.5).all())

    def test_disagreeing_axes(self):
        p=np.ones(5,'f')
        a=np.full((5,3),6/255,'f')
        _,w=c.combine(p,p,a,-a,a)
        np.testing.assert_array_equal(w,0)
        _,w=c.combine(p,p/2,a,-a,a)
        np.testing.assert_array_equal(w,.5)

    def test_compatible_and_wrong_history(self):
        args=self.sample()
        g,cc,ww=c.estimate(*args)
        np.testing.assert_array_equal(cc,1)
        np.testing.assert_array_equal(g,args[3][:,0])
        args=self.sample('unseen')
        g,cc,ww=c.estimate(*args)
        np.testing.assert_array_equal(cc,0)
        np.testing.assert_array_equal(ww,1)

    def test_residual_bound(self):
        r=np.random.default_rng(922)
        x,f,o,g,t,mv=self.sample()
        for _ in range(10):
            o[:]+=r.normal(0,.007,o.shape)
            g[:]+=r.normal(0,.009,g.shape)
            t[:]=r.random(t.shape)
            y,cc,ww=c.estimate(x,f,o,g,t,mv)
            b=4*c.CODE+c.peak(c.old.half(f[:,0]))
            self.assertTrue((c.peak(y-f[:,0])<=2*b+c.peak(c.old.half(f[:,0])-f[:,0])+1e-6).all())
            self.assertTrue((cc<=.5*(1+ww)+1e-6).all())

    def test_zero_information_difference(self):
        args,slot,ref=next(c.old.stimuli('unseen','axis',0))
        other,target=c.additional('legitimate_difference',args,slot,ref,0)
        for x,y in zip(args,other):
            np.testing.assert_array_equal(x,y)
        self.assertTrue((target!=ref).any())

    def test_replay_controls(self):
        d=json.loads((c.HERE/'cifteksen.json').read_text())
        p=json.loads((c.HERE/'../probe.json').read_text())
        for k,digest in d['sources'].items():
            self.assertEqual(c.sha(c.HERE/k),digest)
        self.assertEqual(set(p['cases']),set(d['cases']))
        for k,a in d['cases'].items():
            self.assertEqual(a['input_sha'],p['cases'][k]['input_sha'])
            for key,b in p['cases'][k]['results'].items():
                self.assertEqual({f:a['results'][key][f] for f in b},b)
        self.assertEqual(d['cases']['still']['results'][c.NAME]['raw_peak'],0)
        self.assertGreater(d['extra']['shared_corruption']['results'][c.NAME]['first3']['high'],0)
        self.assertGreater(d['extra']['legitimate_difference']['results'][c.NAME]['mae'],0)


if __name__=='__main__':
    unittest.main()
