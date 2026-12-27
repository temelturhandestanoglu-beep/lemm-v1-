import csv
import io
import unittest
from html.parser import HTMLParser
import durum36 as s

class Report(unittest.TestCase):
    def test_inputs(self):
        sets,cases,brake,cost,local=s.collect()
        self.assertEqual([g[0][1:3] for g in sets],[[52,613080],[12,196824]])
        self.assertEqual(len(cases),64)
        self.assertEqual([g[0][-2:] for g in sets],[[17188,5606],[4783,747]])
        self.assertEqual(sum(r[-2] for r in cases),21971)
        self.assertEqual(cost,[10754,12065])
        self.assertEqual(brake['dark_same']['mast']['energy'],228407)
        self.assertEqual(local['worse'],275006)
        self.assertEqual(round(sets[0][0][5],2),-71.10)
        self.assertEqual(round(sets[1][0][8],2),-19.31)
    def test_report(self):
        html,rows=s.report()
        HTMLParser().feed(html)
        self.assertEqual(html.count('<tr>'),15)
        self.assertIn('1.337',html)
        self.assertIn('1.837',html)
        self.assertIn('+%4,11',html)
        self.assertIn('+%12,19',html)
        data=list(csv.reader(io.StringIO(rows),delimiter=';'))
        self.assertEqual(len(data),78)
        self.assertTrue(all(len(r)==14 for r in data))
        for r in data[1:]:
            for i in (3,6,9):
                a,b,v=[float(x.replace(',','.')) for x in r[i:i+3]]
                self.assertAlmostEqual(v,s.delta(a,b))
if __name__=='__main__':unittest.main()
