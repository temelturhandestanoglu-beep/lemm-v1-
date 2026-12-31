from pathlib import Path
import sys
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from geometry import evaluate as g


class Edges(unittest.TestCase):
    def test_order_preserved(self):
        a=np.array([0.,1.,2.,3.])
        b=np.array([0.,1.,2.,3.])
        ab=np.array([True,False,True,False])
        pairs=g.match(a,ab,b,~ab)
        self.assertEqual(len(pairs),3)
        self.assertTrue(np.all(np.diff(list(pairs))>0))
        self.assertTrue(np.all(np.diff(list(pairs.values()))>0))

    def test_translation_blur_and_missing(self):
        x=np.zeros((1,1,24))
        x[:,:,8:15]=1.
        lost=g.lines(x,x*0)
        self.assertEqual((lost["lost"],lost["vanished"],lost["missing_transition"]),(2,1,2))
        self.assertFalse(g.line_pass(lost))
        self.assertFalse(g.line_pass(g.lines(x,np.roll(x,1,-1))))
        wide=.2*np.roll(x,-1,-1)+.6*x+.2*np.roll(x,1,-1)
        self.assertGreater(g.lines(x,wide)["transition"]["peak"],.1)
        split=x.copy()
        split[...,10]=0
        self.assertEqual(g.lines(x,split)["split"],1)
        self.assertTrue(g.line_pass(g.lines(x,x)))

    def test_both_sides(self):
        x=np.full((9,100,3),.1)
        x[:,50:]=.8
        y=x.copy()
        y[:,49]+=.02
        y[:,51]-=.03
        d=np.broadcast_to(np.arange(100)-49.5,x.shape[:2])
        q=g.sides(x,y,d,24)
        self.assertAlmostEqual(q["a"]["light"]["peak"],.02)
        self.assertAlmostEqual(q["b"]["dark"]["peak"],.03)
        self.assertAlmostEqual(q["b"]["dark"]["width"],1.)
        self.assertEqual(q["a"]["dark"]["over"],0)

    def test_gray_and_opposite_tint(self):
        same=lambda x:(np.zeros_like(x),x)
        stats=g.colors(same,"srgb8")
        self.assertEqual(stats["gray"]["absolute"]["peak"],0)
        a=np.array([.7,.1,.09])
        b=np.array([.1,.4,.55])
        d=np.broadcast_to(np.arange(100)-49.5,(9,100))
        x=np.where((d>0)[...,None],b,a)
        y=x.copy()
        y[:,49]+=.17*(b-a)
        y[:,50]+=.13*(a-b)
        effects=g.sides(x,y,d,32)
        self.assertAlmostEqual(effects["a"]["toward_neighbor"]["peak"],.17)
        self.assertAlmostEqual(effects["b"]["toward_neighbor"]["peak"],.13)

    def test_alignment_and_31px_margin(self):
        def shift(x):
            padded=np.pad(x,((0,0),(0,0),(0,31),(0,0)),mode="edge")
            y=padded[:,:,31:]
            return y-x,y
        self.assertGreaterEqual(g.PAD,31)
        self.assertTrue(g.geometry(shift,"fp32")["pass"])
        def leaks(x):
            y=x.copy()
            y[:,:,1::4]*=.97
            return y-x,y
        self.assertFalse(g.geometry(leaks,"fp32")["pass"])

    def test_new_motion(self):
        identity=lambda x:(np.zeros_like(x),x)
        a=g.motion(identity,"hair","dim")
        self.assertIn(.125,a["sequence"])
        for v in a["signals"].values():
            self.assertTrue(v["pass"])
            self.assertEqual(v["missing_transition"],0)
            self.assertEqual(v["flicker"]["peak"],0.)
            self.assertGreater(v["edge_n"],64)
