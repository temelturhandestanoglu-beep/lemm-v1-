"""Small CPU-only tests. No shader invocation, driver, capture or model weights."""
import json
import unittest
import numpy as np
import two
import probe as p


class Experiment(unittest.TestCase):
    def sample(self):
        return next(p.stimuli('still','opponent',0))[0]

    def test_full_confidence_and_slots(self):
        for law in ('axis','opponent'):
            for first in (0,1):
                args,slot,ref=next(p.stimuli('still',law,first))
                x,f,_,g,_,_=args
                for name in two.PAIRS:
                    y=p.estimate(name,*args)
                    np.testing.assert_array_equal(y,g[:,0])
                    np.testing.assert_array_equal(p.compose(x[:,0],f[:,0],y,slot),ref)

    def test_null_no_dependence(self):
        x,f,o,g,t,mv=self.sample()
        t.fill(0)
        o.fill(np.nan)
        g.fill(np.inf)
        for name in two.PAIRS:
            np.testing.assert_array_equal(p.estimate(name,x,f,o,g,t,mv),f[:,0])

    def test_motion_and_extent(self):
        args,_,_=next(p.stimuli('invalid','axis',0))
        for name in two.PAIRS:
            np.testing.assert_array_equal(p.estimate(name,*args),args[1][:,0])
        x,f,o,g,t,mv=self.sample()
        t[:,1:]=0
        mv[0,0]=p.F(15.5)
        mv[1,0]=p.F(-16.5)
        for name in two.PAIRS:
            y=p.estimate(name,x,f,o,g,t,mv)
            np.testing.assert_array_equal(y[0],f[0,0])
            np.testing.assert_array_equal(y[1],g[1,0])

    def test_common_rgb_and_midpoint(self):
        x,f,o,g,t,mv=self.sample()
        t[:,1:]=0
        t[:,0]=.5
        f[:]=p.F([.125,.25,-.25])
        o[:]=f-p.F([.0625,-.0625,.03125])
        g[:]=p.F([.25,.25,.125])
        d=f[:,0]-o[:,0]
        s=3/255**2+p.norm2(f[:,0])/16
        c=.25*s/(s+p.norm2(d))
        for name in two.PAIRS:
            h=g[:,0]+(.5 if name=='aralik' else 0)*d
            got=p.estimate(name,x,f,o,g,t,mv)
            np.testing.assert_allclose(got,c[:,None]*h+(1-c[:,None])*f[:,0],atol=2e-7,rtol=0)

    def test_spatial_bound(self):
        x,f,o,g,t,mv=self.sample()
        t[:,0]=0
        old=p.estimate('aralik',x,f,o,g,t,mv)
        self.assertGreater(float(abs(old-f[:,0]).max()),0)
        limit=np.sqrt(3/255**2+p.norm2(f[:,0]))
        # For eight peers, the regularized response is <= 4/3 of scale.
        self.assertTrue((np.sqrt(p.norm2(old-f[:,0]))<=limit*4/3+1e-7).all())
        g[:,0]=np.nan
        o[:,0]=np.nan
        np.testing.assert_array_equal(old,p.estimate('aralik',x,f,o,g,t,mv))

    def test_hidden_alias(self):
        for method in two.PAIRS:
            args,slot,ref=next(p.stimuli('unseen','opponent',1))
            x,f,_,g,_,_=args
            guess=p.estimate(method,*args)
            np.testing.assert_array_equal(guess,g[:,0])
            self.assertGreater(np.max(abs(p.codes(p.compose(x[:,0],f[:,0],guess,slot))-p.codes(ref))),1)

    def test_shaders(self):
        meta=json.loads((two.HERE/'shader.json').read_text())
        self.assertEqual(meta['primary'],'aralik')
        self.assertEqual(meta['parent'],two.SILL_ID)
        for n,digest in meta['inputs'].items():
            self.assertEqual(two.sha(two.HERE/n),digest)
        for method in two.PAIRS:
            generated=meta['generated'][method]
            self.assertEqual(set(generated),{'v.comp',*two.SPV})
            if two.SILL.exists():
                text=two.source(method)
                self.assertEqual(two.digest(text.encode()),generated['v.comp'])
                self.assertEqual(text.count('imageStore(Kept, ip, vec4(fresh, g_here))'),1)
                self.assertIn('post(0u,b.rgb',text)
                self.assertIn('post(1u,p,p',text)
                self.assertNotIn('pc.strength_delta',text)
        with self.assertRaises(ValueError):
            two.source('aralik',two.HERE/'display.glsl')

    def test_no_crossed_time_axis(self):
        x=p.geometry()[:,0]
        y=np.broadcast_to(x,(2,2,8,p.N,3)).copy()
        y[0,1]+=p.F(.125)
        ref=y.copy()
        y[1,1]+=p.F(.01)
        scores=p.measure(x,ref,y)
        self.assertEqual(scores['temporal_rms'],0)
        self.assertEqual(scores['new_over1'],0)
        self.assertEqual(scores['reference_stable'],2*2*7*p.N)


if __name__=='__main__':
    unittest.main()
