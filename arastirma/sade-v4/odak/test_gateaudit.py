import unittest
from gateaudit import check,trajectory,read,E

class Reversal(unittest.TestCase):
    def test_stationary(self):
        r=trajectory([36,1.,1.,0.,0.,0.,0.,0.,0.,1.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.])
        self.assertEqual(r['paths'],36)

    def test_wrong_distance(self):
        raw=[36,1.,1.,0.,0.,0.,0.,0.,0.,1.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.]
        for col in (2,3,4,5,6,7,8,15,19):
            bad=raw[:]
            bad[col]+=.04
            with self.assertRaises(AssertionError):trajectory(bad)

    @unittest.skipUnless((E/'freshgate.json').exists(),'Waiting for two networks')
    def test_complete(self):
        d=read('freshgate')
        self.assertEqual(check(d),read('gateaudit'))
        row=d['log']['alt']
        i=next(i for i,s in enumerate(row)if s.startswith('RROW ')and s.split()[3]=='empty')
        cells=row[i].split()
        cells[11]='1.23456'
        row[i]=' '.join(cells)
        with self.assertRaises(AssertionError):check(d)

if __name__=='__main__':unittest.main()
