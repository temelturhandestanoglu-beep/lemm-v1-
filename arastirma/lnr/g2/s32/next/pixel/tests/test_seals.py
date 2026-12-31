import unittest,tempfile
from pathlib import Path
from sealed import *
from pnet import Pixel,features,torch,r,HERE,load
from gallery import panel,FORMS
from silver_pixel import cli

def make(n=8,support=64):
    pins=dict.fromkeys(BIND,'abc')
    pins['exclusions']=digest(['train'])
    families=[dict.fromkeys(('family','geometry','material','route','input','target','lamp'),str(i)) for i in range(n)]
    doc=freeze('physical',pins,families,['train'],['all'])
    rows=[dict(recipe=f,groups=dict(all=dict(n=support,ref=.1,y=.08,noise=.0001))) for f in families]
    return doc,rows

class Evidence(unittest.TestCase):
    def test_support(self):
        for n,k,s in ((7,64,UNK),(8,64,GOOD),(9,64,GOOD),(9,63,UNK)):
            doc,rows=make(n,k)
            self.assertEqual(paired(rows,doc)['all']['status'],s)
    def test_nonfinite(self):
        d,v=make()
        v[0]['groups']['all']['noise']=np.nan
        with self.assertRaises(ValueError):paired(v,d)
    def test_failure(self):
        d,v=make()
        v[0]['groups']['all']['y']=.104
        self.assertEqual(paired(v,d)['all']['status'],BAD)
        self.assertEqual(combine([NONE,BAD,UNK]),BAD)
    def test_lock(self):
        d,v=make()
        with tempfile.TemporaryDirectory() as root:
            fn=lambda x:dict(seal=digest(x),panels={k:v for k in SIGNALS})
            for key in BIND:
                mod=dict(d,binding=dict(d['binding'],**{key:'changed'}))
                with self.assertRaises(ValueError):consume(root,mod,digest(d),True,fn)
            with self.assertRaises(ValueError):consume(root,d,digest(d),False,fn)
            self.assertEqual(len(consume(root,d,digest(d),True,fn)),2)
            with self.assertRaises(FileExistsError):consume(root,d,digest(d),True,fn)
    def test_crash(self):
        d,v=make()
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ZeroDivisionError):consume(root,d,digest(d),True,lambda d:1/0)
            with self.assertRaises(FileExistsError):consume(root,d,digest(d),True,lambda d:None)
    def test_no_reference(self):
        z=cli(['compare','--model',str(HERE/'models/p01.lnr')])
        self.assertEqual([z['appearance'],z['closer']],[NONE,NONE])
    def test_gallery(self):
        self.assertFalse(set(FORMS['dev'])&set(FORMS['train']))
        v=panel('dev',2,k=5)
        for k in ['t','x']:np.testing.assert_array_equal(v[k][v['stable']],v[k+'0'][v['stable']])
        self.assertTrue((~v['stable']).any())
    def test_dense(self):
        torch.manual_seed(8)
        for version in range(17,22):
            m=Pixel(version)
            x=torch.rand(2,64,27)
            out=m.parts(x)
            err=(out['delta']+x[...,:3]).square().mean()
            err.backward()
            self.assertGreater(m.a.weight.grad.norm(),0)
            self.assertGreater(m.b.weight.grad.norm(),0)
            self.assertGreater(m.out.weight.grad.norm(),0)
    def test_equal_heads(self):
        m=Pixel(20)
        f=torch.rand(1,64,27)
        with torch.no_grad():
            for p in (m.out.weight,m.out.bias):p[3:6]=p[:3]
        self.assertTrue(torch.equal(m.parts(f,'one')['delta'],m.parts(f,'zero')['delta']))
