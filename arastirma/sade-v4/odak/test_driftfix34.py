import unittest
import driftfix34 as f

class Plan(unittest.TestCase):
    def test_binding(self):
        f.check()
        self.assertEqual(f.collect.__globals__['PLAN'],f.r.PLAN)
        self.assertIs(f.main.__globals__['collect'],f.collect)
        self.assertIs(f.r.main.__globals__['collect'],f.r.collect)
    def test_controls(self):
        for k in ('ready','detail','verify_capture','verify','twin_rows','B'):
            self.assertIs(f.collect.__globals__[k],f.r.collect.__globals__[k])
        self.assertNotEqual(f.r.R.digest(f.r.H.PLAN),f.r.PLAN_PIN)
        spec=f.r.R.read(f.r.D/'evidence/drift31_input.json')
        bad=dict(spec,plan_sha256=f.r.R.digest(f.r.H.PLAN))
        with self.assertRaises(ValueError):f.r.check_input(bad,spec['manifest_sha256'])
if __name__=='__main__':unittest.main()
