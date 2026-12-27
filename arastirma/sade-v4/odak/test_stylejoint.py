"""Check dual derivatives and independently check the infeasible style allocation."""
import unittest
from fractions import Fraction as F
import numpy as np

from summary import read
import stylejoint as sj


class Joint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=read('stylebound')
        cls.blocks=np.asarray(cls.source['blocks'])
        cls.levels=sj.sb.budgets(cls.blocks)

    def test_infeasible(self):
        # LDL via exact rational Schur complements on the stored decimal matrices.
        ids=sj.sb.BASES['total']
        self.assertEqual(len(ids),20)
        cert=read('stylejoint')['infeasible']
        self.assertEqual(cert['space'],'total')
        self.assertEqual(cert['mode'],'equal')
        weights=cert['per_mille']
        self.assertTrue(min(weights)>=0 and sum(weights)==1000)
        residual=F(9,100)
        M=[[F(0)for i in range(21)]for j in range(21)]
        for k,c in enumerate(weights):
            b=self.source['blocks'][k//3]
            col=(44,46,None)[k%3]
            sign=1 if k%3==0 else -1
            w=F(sign*c,1000)
            for i,row in enumerate(ids):
                for j,idx in enumerate(ids):
                    M[i][j]+=w*F(str(b[row][idx]))
                if col is not None:
                    M[i][-1]-=w*F(str(b[row][col]))
                    M[-1][i]=M[i][-1]
            limit=F(str(sj.sb.GOAL[k%3]))
            M[-1][-1]+=w*((F(str(b[col][col])) if col is not None else 0)-limit**2)
        M[-1][-1]-=residual
        self.assertEqual(M,[list(row) for row in zip(*M)])
        while M:
            self.assertGreater(M[0][0],0)
            M=[[r[j]-r[0]*M[0][j]/M[0][0] for j in range(1,len(M))] for r in M[1:]]

    def test_gradient(self):
        ids=sj.sb.BASES['common']
        m=sj.forms(self.blocks,ids,self.levels['relative'])
        z=np.linspace(.01,.08,9)
        _,grad,h,_=sj.eval_dual(m,z)
        self.assertLess(np.linalg.eigvalsh(h).max(),1.e-8)
        for i,step in enumerate(np.eye(9)*1.e-6):
            a,g,_,_=sj.eval_dual(m,z+step)
            b,f,_,_=sj.eval_dual(m,z-step)
            self.assertAlmostEqual((a-b)/2.e-6,grad[i],places=6)
            np.testing.assert_allclose((g-f)/2.e-6,h[i],rtol=1.e-5,atol=1.e-6)

    def test_scope(self):
        doc=read('stylejoint')
        solved={(k,q)for k,row in doc['results'].items()for q,r in row.items() if r['certified']}
        self.assertEqual(solved,{(k,m) for k in sj.sb.BASES for m in self.levels}-{('total','equal')})
        for k,m in solved:
            whole=doc['results'][k][m]['rms']
            r=self.source['results'][k]
            self.assertGreaterEqual(whole+1.e-8,r['pooled']['rms'][3])
            self.assertGreaterEqual(whole+1.e-8,r[m]['independent_rms'][3])
