import unittest
from copy import deepcopy
import numpy as np
import review28 as u


class Review(unittest.TestCase):
    def test_one_code(self):
        a=np.zeros((2,6,2,3),np.uint8)
        b=a.copy()
        b[0,1:,0,0]=1
        b[0,1:,1,0]=2
        self.assertEqual(u.events(a,b).sum(),1)
        c=a.copy()
        c[0,1:,0,0]=3
        q=u.pair(a,b,c)
        self.assertEqual(q['gone'],[1,0,0,0,0])
        self.assertEqual(q['added'],[1,0,0,0,0])
        self.assertEqual(q['both'],[0]*5)
        self.assertEqual(q['clean_delta'],0)
        c[1,3,1]=[3,3,3]
        self.assertEqual(u.pair(a,b,c)['clean_delta'],1)

    def test_reference_and_addresses(self):
        a=np.zeros((2,6,2,3),np.uint8)
        b=a.copy()
        row=u.checked('x',a,dict(n=2,sha={'x':u.s.digest(a)},
            means={'x':u.s.means(u.s.totals(u.s.fields(a)),2)},
            regressions={'x':{'new':{'scene_colour':0}}}),a)
        self.assertEqual(row,0)
        b[1,5,0,2]=1
        with self.assertRaises(ValueError):u.checked('x',b,dict(n=2,sha={'x':u.s.digest(a)}),a)
        with self.assertRaises(ValueError):u.checked('x',a,dict(n=3),a)

    def test_order(self):
        row=dict(new={'scene_colour':500,'halo':200},worst_step={'pixel':{'delta':350}})
        one=dict(means={'x':dict.fromkeys(u.m.FIELDS,1.),'V3':dict.fromkeys(u.m.FIELDS,1.)})
        a={'tests':{'s':one},'result':row}
        z=u.rank('x',[a])
        self.assertEqual(z,[0,500,200,350])
        b=deepcopy(a)
        b['tests']['s']['means']['x']['chroma']+=.01
        b['result']['new']['scene_colour']=0
        self.assertGreater(u.rank('x',[b]),z)
        self.assertEqual(u.rank('x',[b,a]),[1,500,400,350])
        b['tests']['s']['means']['x']['temporal']=np.nan
        with self.assertRaises(ValueError):u.rank('x',[b])

if __name__=='__main__':unittest.main()
