"""Fail closed. All positive controls here are synthetic."""
import unittest,torch
import numpy as np
import gmnet as g,gmtrain,gmbank
from audit_gm import outcome,GOOD,BAD,NONE,UNK
from field import stage,probe

class Guards(unittest.TestCase):
    def test_gates(self):
        ok=dict(closer=GOOD,appearance=GOOD)
        complete=dict.fromkeys('BCDGH',GOOD)
        self.assertTrue(outcome(GOOD,GOOD,GOOD,ok,complete)['accepted'])
        self.assertFalse(outcome(BAD,GOOD,GOOD,ok,complete)['accepted'])
        self.assertFalse(outcome(GOOD,GOOD,GOOD,ok)['accepted'])
        near=outcome(GOOD,GOOD,GOOD,dict(closer=GOOD,appearance=UNK),complete)
        self.assertTrue(near['playable_closer'])
        self.assertFalse(near['accepted'])
        for k in complete:
            self.assertFalse(outcome(GOOD,GOOD,GOOD,ok,{**complete,k:NONE})['playable_closer'])

    def test_no_wrap(self):
        x=np.zeros((1,5,7,3),'f')
        x[:,0,0]=1
        self.assertEqual(g.shift(x,1,0)[0,0,-1].sum(),0)
        self.assertEqual(g.shift(x,0,1)[0,-1,0].sum(),0)
        self.assertEqual(g.shift(x,-1,0)[0,0,0].sum(),3)

    def test_wide(self):
        a=np.random.default_rng(9)
        x=a.random((2,49,83,3),dtype='f')
        d=1+a.random(x.shape[:-1],dtype='f')*.05
        d[:,18:27]=np.nan
        for idx,plane in zip((30,60,90,180),gmbank.far_planes(x,d)):
            original=g.geo(x,d,None,None,None,idx)[...,-1:]
            torch.testing.assert_close(original,plane,atol=0,rtol=0)

    def test_geometry_dropout(self):
        a=np.random.default_rng(2)
        x=a.random((1,6,8,3),dtype='f')
        d=1+a.random(x.shape[:-1],dtype='f')
        v=a.random((*d.shape,2),dtype='f')
        both=g.geo(x,d,v,d,d)
        f=torch.cat([torch.zeros((*d.shape,27)),both],-1)
        for flag in (0,1,2,3,7):
            _,trained=gmtrain.prepare(f,gmtrain.config('drop',flag))
            lab=g.geo(x,d,v,d,d,flags=flag)
            self.assertTrue(torch.equal(lab,trained))
        self.assertFalse(torch.equal(g.geo(x,d,None,d,d),g.geo(x,d,np.zeros_like(v),d,d)))

    def test_field_twin(self):
        # Include exact discontinuities where a rounded float chart gave false depth.
        i=0
        spec=probe.recipe('dev',i)
        frames=[stage.frame('dev',i,k) for k in range(10)]
        d={k:np.stack([frame[k] for frame in frames]) for k in ('world','depth','obj')}
        d['mv']=np.zeros_like(d['world'])
        d['cut']=np.arange(len(frames))==0
        array,flow,old,_=gmbank.field_geometry(d,'dev',i,True)
        self.assertTrue(np.all(d['depth'][d['obj']]==71))
        self.assertTrue(np.array_equal(array[~d['obj']],d['depth'][~d['obj']]))
        self.assertTrue(np.isnan(flow[0]).all() and np.isnan(old[0]).all())
        self.assertTrue(np.array_equal(old[1:],array[:-1]))
        self.assertTrue((array[d['obj']]>71).all())

    def test_header(self):
        blob=g.encode(g.Net(135))
        with self.assertRaises(ValueError):g.decode(b'LNG3'+blob[4:])
        with self.assertRaises(ValueError):g.decode(blob[:4]+bytes(4)+blob[8:])
        with self.assertRaises(ValueError):g.decode(blob+b'1')
        with self.assertRaises(ValueError):g.geo(np.zeros((2,3,4,3)),np.zeros((2,3,1)),None,None,None)
