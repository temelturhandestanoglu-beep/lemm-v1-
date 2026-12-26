import unittest
from grade import DIR,phase,report,tones,load,pulse

class Cases(unittest.TestCase):
    def setUp(self):
        self.text=(DIR/'ab-base.txt').read_text()
        self.lines=self.text.splitlines()
    def invalid(self,lines):
        with self.assertRaises(ValueError):load('ab','base','\n'.join(lines))
    def test_coverage(self):
        self.invalid(self.lines[1:])
        self.invalid(self.lines[:-1])
        self.invalid(self.lines[:-2]+self.lines[-1:])
        self.invalid(self.lines[:2]+self.lines[1:])
    def test_locks(self):
        for ix,val in [(5,'1'),(6,'1.7'),(7,'NaN'),(19,'0'),(20,'0')]:
            lines=self.lines.copy()
            row=lines[2].split()
            self.assertEqual(row[4],'A')
            row[ix]=val
            lines[2]=' '.join(row)
            self.invalid(lines)
    def test_empty_variant(self):
        lines=self.lines.copy()
        lines[-1]='DONE clips 380 frames 4560 changed 0 0'
        self.invalid(lines)
    def test_motion(self):
        z=report()
        self.assertEqual(z['ab']['B2']['groups']['all_motion']['control']['worse'],22)
        self.assertEqual(z['cd']['C1']['groups']['movement']['channels'],0)
    def test_style(self):
        self.assertEqual(phase()['C_independent']['active']['worse'],3550)
        self.assertEqual(phase()['E_independent']['return']['worse'],1700)
    def test_last_grids(self):
        self.assertEqual(len(tones()),4)
        z=phase('hi')
        for candidate in ('H','I'):
            self.assertEqual(sum(z[candidate+'_style1'].values()),0)
    def test_pulse(self):
        data=pulse()
        for spec in data.values():
            for phase_key,cell in spec.items():
                self.assertEqual(cell['cases'],16 if phase_key.startswith('new') else 56)
                if phase_key.endswith('on2'):self.assertEqual(cell['changed'],0)
                self.assertEqual(cell['stable'],0)
        self.assertEqual(data['F2']['repeat_on1']['regressions'],2)
        self.assertEqual(data['F2']['repeat_on1']['chroma_regressions'],8)
    def test_area(self):
        result=phase('jk')
        for method in 'JK':
            for group in ('repeat','independent','new','final'):
                self.assertIn(method+'_'+group,result)
            self.assertEqual(sum(result[method+'_style1'].values()),0)
if __name__=='__main__':unittest.main()
