import copy
import unittest
import overview as o

class Overview(unittest.TestCase):
    def setUp(self):
        self.row=o.read('small-3-v3-spar-event')
        self.base=o.read('small-3-v3-event')
    def test_cell(self):
        x=o.validate(self.row,self.base,'small',3,'spar')
        self.assertEqual(x['colour']['new'],4413)
    def test_bad_pairs(self):
        for key,value in (('model','silver'),('strength',2),('method','v3'),('frames',9),('scene','bare'),('rgba_sha256','x')):
            r=copy.deepcopy(self.row)
            r['methods']['spar']['records'][1][key]=value
            with self.assertRaises(ValueError):o.validate(r,self.base,'small',3,'spar')
    def test_disagreeing_reference(self):
        self.base['methods']['v3']['metrics']['wall_n']-=1
        with self.assertRaises(ValueError):o.validate(self.row,self.base,'small',3,'spar')
    def test_twin(self):
        twin=o.read('small-3-v3-spar-stripe')
        o.verify_pair(self.row,twin,'small',3,'spar')
        twin['methods']['spar']['files']['event']['sha256']='0'*64
        with self.assertRaises(ValueError):o.verify_pair(self.row,twin,'small',3,'spar')
    def test_no_replacement(self):
        self.assertIsNone(o.delta(0.,1.))
        self.assertEqual(o.delta(1.,.5),-50.)
