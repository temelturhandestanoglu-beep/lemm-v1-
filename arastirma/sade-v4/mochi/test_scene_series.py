import unittest
import scene_series as s
import numpy as np

class SceneSeries(unittest.TestCase):
    def test_fixed(self):
        self.assertEqual(s.trials('S0'),('first','second'))
        self.assertEqual(s.trials('S1'),('s1first','s1second'))
        self.assertRaises(ValueError,s.trials,'S2')
        self.assertRaises(ValueError,s.methods,'3',['chime'])
        self.assertRaises(ValueError,s.methods,'switch',['aralik'])
        self.assertRaises(ValueError,s.methods,'1',['v3'])
        self.assertEqual(s.methods('2',['aralik']),['v3','aralik'])
        self.assertEqual(s.methods('1.25',[]),['v3'])
    def test_switch(self):
        fixed={k:np.full((3,10,2,3,3),int(k)*10,dtype=np.uint8) for k in '123'}
        change=fixed['1'].copy()
        for t,p in enumerate(s.g.SWITCH):
            change[:,t]=fixed[p][:,t]
        self.assertFalse(any(r['changed']for r in s.transition(change,fixed)))
        change[1,4,0,0,1]=33
        moves=s.transition(change,fixed)
        self.assertEqual(moves[14]['changed'],1)
        self.assertEqual(moves[14]['peak'],3)
        self.assertEqual(moves[14]['power'],'3')
        self.assertEqual(moves[14]['previous'],'2')
        self.assertEqual(moves[10]['previous'],None)
        self.assertRaises(ValueError,s.transition,change,{'1':fixed['1']})
    def test_replicate(self):
        s.align({'frames':30,'log_sha256':'a'},{'frames':30,'log_sha256':'b'})
        self.assertRaises(ValueError,s.align,{'strength':1},{'strength':2})
