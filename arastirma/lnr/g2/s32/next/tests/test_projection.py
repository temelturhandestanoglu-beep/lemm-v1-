import unittest
from pathlib import Path
import torch,numpy as np
import radiance as r,projection
from vault import read,sha
from contextnet import stencil
from temporal import evaluate
import native

class Chart(unittest.TestCase):
    def test_rank_and_grayscale(self):
        ramp=torch.linspace(0,1,96)[None,None,None].expand(1,1,7,-1)
        cases=[ramp.expand(-1,3,-1,-1),
               torch.tensor([.01,.03,.28])[None,:,None,None]+ramp*torch.tensor([.57,.07,-.16])[None,:,None,None]]
        for a in cases:
            b=projection.features(a)
            self.assertEqual(b[:,24].count_nonzero(),0)
            self.assertTrue(torch.equal(stencil(a,9),b))

    def test_only_support_changes(self):
        x=r.tensor(evaluate.episode(5)['x0'][9:10])
        a=stencil(x,9)
        b=projection.features(x)
        self.assertTrue((b[:,24]>=a[:,24]).all())
        self.assertGreater((b[:,24]-a[:,24]).max(),.9)
        self.assertTrue(torch.equal(a[:,:24],b[:,:24]))
        self.assertTrue(torch.equal(a[:,25:],b[:,25:]))

    def test_weights_and_runtime(self):
        def path(n):return r.HERE/'models'/('r'+str(n)+'.lnr')
        a,b=path(39),path(42)
        self.assertEqual(a.read_bytes()[8:],b.read_bytes()[8:])
        self.assertEqual(r.encode(r.load(b)),b.read_bytes())
        for p in (a,b):
            src=native.sources(p,p.stem)
            self.assertEqual('vec3 anchor=' in src['game/filter.h'],p==b)
            self.assertEqual('V lifted[' in src['runtime/cpu.cpp'],p==b)
            self.assertEqual(src['game/filter.h'].count('tap(q+'),native.sources(a,'r39')['game/filter.h'].count('tap(q+'))

    def test_no_counterfeit_pass(self):
        path=r.HERE/'models/r42.lnr'
        t=read('temporal/evidence/r42-temporal.json.gz')
        g=read('geometry/evidence/r42-geometry.json.gz')
        self.assertEqual(t['sha256'],sha(path))
        self.assertEqual(g['sha256'],sha(path))
        self.assertTrue(g['pass'] and t['pass'])
        self.assertTrue(t['synthetic'] and g['synthetic'])
        self.assertFalse(g['blind'])
        for mode in ('fp32','srgb8'):
            self.assertEqual(t['summary'][mode]['unresolved'],0)
            self.assertEqual(g['summary'][mode]['p1']['calibrated'],10080)
            self.assertFalse(t['summary'][mode]['failed'])
