import unittest
import fitreturn as f
class Return(unittest.TestCase):
    def test_branches(self):
        s=f.HEAD+'\n'+f.LAMP
        v=f.variants(s)
        self.assertEqual(v['larch'],s)
        self.assertIn('v4_change=0.',v['nofit'])
        self.assertIn('float centre=1.',v['openlamp'])
        self.assertIn('dot(v,',v['paired'])
        for n in ('openlamp','paired'):self.assertIn(f.HEAD,v[n])
        self.assertIn(f.LAMP,v['nofit'])
        with self.assertRaises(AssertionError):f.variants(s+s)
    def test_results(self):
        import returnaudit as a
        main=f.read('fitreturn')
        extra=f.read('returnflat')
        errors=a.discrepancies(main,extra)
        self.assertEqual(errors,f.read('returnaudit'))
        self.assertFalse(errors['compatible'])
        with self.assertRaisesRegex(AssertionError,'base/dark/rise'):f.verify(main)
    def test_modified_control(self):
        import returnaudit as a
        d=f.read('fitreturn')
        vals=d['log']['alt']
        i=next(i for i,v in enumerate(vals) if v.startswith('AAGE dark rise V3 '))
        vals[i]=vals[i].rsplit(' ',1)[0]+' 400'
        with self.assertRaises(AssertionError):a.local(d,f.read('returnflat'))
