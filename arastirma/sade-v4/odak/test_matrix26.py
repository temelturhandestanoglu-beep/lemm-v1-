import unittest
import matrix26 as m


class MatrixTest(unittest.TestCase):
    def test_ties(self):
        r={'means':{'V3':dict(mae=1.,temporal=2.,chroma=3.),'test':dict(mae=1.,temporal=1.,chroma=5.)}}
        self.assertEqual(m.compare(r,'test'),(0,-1,1))
        with self.assertRaises(KeyError):m.compare(r,'missing')
        r['means']['test']['temporal']=float('nan')
        with self.assertRaises(ValueError):m.compare(r,'test')

    def test_source(self):
        original=dict(name='a',source_sha256='x',spv_sha256=dict.fromkeys(m.SHADERS,'y'))
        val={'a/v.comp':'x',**{'a/'+k:'y'for k in m.SHADERS}}
        m.match(original,val)
        with self.assertRaises(ValueError):m.match(dict(original,spv_sha256={}),val)
        with self.assertRaises(ValueError):m.match(dict(original,source_sha256='bad'),val)

    def test_six(self):
        z=m.collect('rb26b')
        self.assertEqual(z['results']['echo']['fringe']['temporal']['losses'],12)
        for n in ('slope','secant','tangent'):
            d=z['results'][n]
            self.assertEqual(d['orchard']['same_echo'],8)
            self.assertEqual(d['camera']['same_echo'],12)
            self.assertEqual(d['fringe']['temporal']['losses'],4)
            self.assertEqual(d['fringe']['new']['scene_colour'],2315)
        self.assertEqual(z['results']['tangent']['fringe']['worst_step']['pixel']['delta'],1445)

if __name__=='__main__':unittest.main()
