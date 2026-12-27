import unittest
from freshgate import variants,verify,read,E

class Isolation(unittest.TestCase):
    def test_only_edits(self):
        demo='''float v4_gap=0.;
    v4_valid=usable;
    precise float addedC=0.;
    if(gap>0. || g_new>0.){
    if(gap>0. || g_new>0.){
        addedC=(clamp(g_new,0.,1.)*(1.-gap))*(sqH/(sqH+varH));'''
        d=variants(demo)
        self.assertIn('!v4_valid',d['unused'])
        self.assertNotIn('now_at',d['unused'])
        self.assertIn('now_at(g_place[0]).a',d['empty'])
        for x in d.values():
            self.assertEqual(x.count('if(gap>0. || exposedF>0.)'),2)
            self.assertIn('clamp(exposedF,0.,1.)',x)
        with self.assertRaises(AssertionError):variants(demo+'float v4_gap=0.;')

    @unittest.skipUnless((E/'freshgate.json').exists(),'Waiting for local diagnostic')
    def test_controls(self):
        d=read('freshgate')
        verify(d)
        x=d['log']['base']
        i=next(i for i,line in enumerate(x) if line.startswith('AROW ') and line.split()[3]=='cedar')
        x[i]+='0'
        with self.assertRaises(AssertionError):verify(d)

if __name__=='__main__':unittest.main()
