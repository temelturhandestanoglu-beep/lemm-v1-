import unittest
import numpy as np
import tangentsolve as c
import tangentfit as t

class TangentSolve(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        k=np.random.default_rng(2137)
        x,p,q,n1,n3=k.uniform(.003,.997,size=(5,833,3))
        m,_=t.c.inputs(x,p,q)
        v=list(t.vectors(x,p,q).values())[:4]
        cls.row=(m,v,(x,q,n1,n3))
        cls.a=c.Matrix([cls.row],4)
        cls.w=k.normal(size=20)*.16
    def test_values(self):
        m,v,(x,q,n1,n3)=self.row
        raw,live=t.stages(q,(m@self.w[:16])[:,None],sum(g*z for g,z in zip(self.w[16:],v)))[:2]
        scores=self.a.values(self.w)[0]
        np.testing.assert_allclose(scores,np.concatenate([t.stats(y,x,q,n1,n3)for y in (raw,live)]),atol=1.e-10,rtol=0.)
    def test_derivative(self):
        scores,jac=self.a.values(self.w)
        for col in np.eye(len(self.w)):
            u=self.a.values(self.w+1.e-7*col)[0]
            v=self.a.values(self.w-1.e-7*col)[0]
            np.testing.assert_allclose((u-v)*5.e6,jac@col,atol=2.e-6,rtol=0.)
    def test_record(self):
        c.check(t.read('tangentsolve'))
