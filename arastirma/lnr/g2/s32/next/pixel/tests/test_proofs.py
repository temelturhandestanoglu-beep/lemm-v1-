import unittest,torch,tempfile,os
from pathlib import Path
import ptrain,challenge,receiver,conflict,verdict_pixel
from pnet import HERE,load,encode
from sealed import combine,BAD,GOOD,UNK,NONE

class Controls(unittest.TestCase):
    def test_project(self):
        a=torch.tensor([1.,2.,3.])
        b=torch.tensor([-4.,-1.,-5.])
        extra,dot=conflict.project(a,b)
        self.assertLess(dot,0)
        self.assertAlmostEqual(float(a.dot(b+extra)),0,places=5)
        top,_=conflict.project(a,-b)
        self.assertTrue(torch.equal(top,torch.zeros_like(a)))
    def test_receiver(self):
        torch.manual_seed(2)
        v=torch.randn(50,28,dtype=torch.float64)
        w,err=receiver.solve({'stone':v.T@v},['stone'])
        a,b=v[:,:25],v[:,25:]
        matrix=torch.cat([a,.012**.5*torch.eye(25,dtype=a.dtype)])
        ref=torch.linalg.lstsq(matrix,torch.cat([b,torch.zeros(25,3,dtype=a.dtype)])).solution
        torch.testing.assert_close(ref,w,rtol=1e-9,atol=1e-10)
    def test_analytic_order(self):
        self.assertEqual(receiver.select({'active':[]}), 'stable')
        self.assertEqual(receiver.select({'active':['stable'],'errors':{'stable':1.,'skin':.01,'lamp':.02}}),'lamp')
    def test_writer(self):
        import unittest.mock as mock
        with tempfile.TemporaryDirectory() as d, mock.patch.object(ptrain,'WORK',Path(d)):
            with ptrain.exclusive(),self.assertRaises(BlockingIOError):
                with ptrain.exclusive():pass
    def test_one_after_empty(self):
        cases=[dict(model='p07m',status=BAD,deficits=dict(stable=.009,weak=.002))]
        k,n=challenge.plan(cases)
        job=challenge.cfg_for(k,n,challenge.weights(n))
        cases.append(dict(hypothesis=k,source=n,model=job['name'],status=BAD,deficits={}))
        k2,n2=challenge.plan(cases)
        second=challenge.cfg_for(k2,n2,challenge.weights(n2))
        self.assertNotEqual(job['name'],second['name'])
        self.assertNotEqual(k,k2)
    def test_identity(self):
        for k in ('p07m','p17','p18','p19-11'):
            p=HERE/'models'/(k+'.lnr')
            self.assertEqual(encode(load(p)),p.read_bytes())
    def test_no_promotion(self):
        self.assertEqual(combine([GOOD,UNK]),UNK)
        self.assertEqual(combine([GOOD,NONE]),NONE)
        self.assertEqual(combine([BAD,NONE]),BAD)
        self.assertNotEqual(combine([]),GOOD)
