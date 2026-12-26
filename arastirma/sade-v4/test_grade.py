import unittest
from grade import DIR,phase,report,tones,load,pulse,confirm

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
    def test_confirmation(self):
        z=confirm()
        self.assertEqual(len(z),7)
        self.assertTrue(z[0]['changed'])
        self.assertEqual(z[0]['worse_gradients']+z[1]['worse_gradients'],34445)
        self.assertEqual((z[0]['max_increase'],z[1]['max_increase']),(14,5))
        for mode in [0,1]:
            self.assertEqual(z[mode]['worse_gradients'],z[mode]['worse_group_gradients'])
            self.assertEqual(z[mode]['bad']+z[mode]['not_exact']+z[mode]['protected'],0)
        for m in (2,3,4,5):self.assertEqual(z[m]['changed'],0)
    def test_j_recovery(self):
        a=phase('jk')
        for group in ('repeat','independent','new','final'):
            z=a['J_'+group]
            for part in ('active','return'):
                self.assertEqual(z[part]['affected'],z[part]['exact'])
                self.assertEqual(z[part]['worse']+z[part]['colour_worse'],0)
            self.assertEqual(z['before']['affected']+z['rest']['affected'],0)
if __name__=='__main__':unittest.main()
