import unittest
import numpy as np
import flowmodel
import agreementfit
import transportfit
from summary import read,sha,D


class Flow(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(12881)
        self.x=rng.uniform(0.,1.,(20,28,3))
        self.p=np.clip(self.x+rng.normal(0.,.04,self.x.shape),0.,1.)
        self.q=np.clip(self.p+rng.normal(0.,.04,self.x.shape),0.,1.)

    def test_equation(self):
        x,p,q=self.x,self.p,self.q
        a,b=p-x,q-p
        g,local=flowmodel.predict(x,a,b)
        ref=transportfit.forward(a,b)
        np.testing.assert_array_equal(g,agreementfit.coordinates(x,a,b)['meet'])
        for n,(kind,mode) in flowmodel.groups.items():
            np.testing.assert_array_equal(local[n],ref[kind])
            self.assertTrue(flowmodel.plans[n]['passed'])

    def test_steady(self):
        for x in (self.x,np.zeros_like(self.x),np.ones_like(self.x)):
            for phase in (0,1):
                for y in flowmodel.pic(x,x,x,slot=phase).values():
                    np.testing.assert_array_equal(y,x)

    def test_no_comparator(self):
        for phase in (0,1):
            data=self.x,self.p,self.q,None,phase,None,self.x,.8,.2,None
            a=flowmodel.batch(data)
            b=flowmodel.batch((*data[:3],self.q,*data[4:]))
            for n,y in a.items():
                np.testing.assert_array_equal(y,b[n])
                self.assertTrue(np.isfinite(y).all() and y.min()>=0. and y.max()<=1.)

    def test_stopped(self):
        for phase in (0,1):
            a=flowmodel.pic(self.x,self.p,self.q,past=self.x,change=0.,slot=phase)
            b=flowmodel.pic(self.x,self.p,self.q,slot=phase)
            for n,y in a.items():
                np.testing.assert_array_equal(y,b[n])

    def test_programs(self):
        p=read('parity_flow')
        for field,file in [('shader','flowshader.py'),('shader_parent','shader.py'),('tonalshader','tonalshader.py')]:
            self.assertEqual(p['sha256'][field],sha(D/file))
        self.assertEqual(list(p['results']),list(flowmodel.plans))
        for n,v in p['results'].items():
            self.assertEqual(v['clean'],read('cost-flow')[n]['source'])
            for k in ('slots','measured','independent_raw','disabled'):
                self.assertTrue(all(t['max_rgb8']<=.0001 and not t['over_limit'] for t in v[k]))

    def test_global_loss_is_not_local(self):
        doc=read('lattice')
        self.assertEqual(doc['groups']['fp16_rgb8/all']['mae_losses'][-4:],[0]*4)
        self.assertEqual(doc['groups']['fp16_rgb8/end']['mae_losses'][-4:],[72]*4)
