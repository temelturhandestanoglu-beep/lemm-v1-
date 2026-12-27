"""Guard the units and peer attribution of the published research tables."""
import unittest
from progress28 import *


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content,cls.table=render()

    def test_tables(self):
        lines=list(csv.reader(io.StringIO(self.table),delimiter=';'))
        self.assertEqual(len(lines),309)
        self.assertTrue(all(len(a)==11 for a in lines))
        self.assertEqual(len({tuple(r[:4]) for r in lines[1:]}),308)
        for name,count in (('Shuttle',11303),('Tenon',11440),('Filament',12560)):
            self.assertEqual(sum(int(r[8])for r in lines if r[3]==name),count)

    def test_weighted(self):
        parts=list(csv.reader(io.StringIO(self.table),delimiter=';'))[1:]
        for idx,expected in zip(range(5,8),('74,04','34,43','46,48')):
            p=1 if idx==5 else 2
            def mass(method):
                return sum(int(r[4])*float(r[idx].replace(',','.'))**p for r in parts if r[3]==method)
            ratio=(mass('Shuttle')/mass('V3'))**(1/p)
            self.assertEqual(num((1.-ratio)*100,2),expected)

    def test_panels(self):
        self.assertIn('195</td><td>86',self.content)
        self.assertIn('149</td><td>101',self.content)
        self.assertIn('Bu sonuç Shuttle’a ait değil.',self.content)
        self.assertEqual(self.content.count('<section>'),3)

if __name__=='__main__':unittest.main()
