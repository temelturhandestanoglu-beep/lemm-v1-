"""Reject missing or corrupted measurements before a browser can plot them."""
import copy,unittest
from summary import read
from report import render

class ReportIntegrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=read('all')
        cls.extra=read('extended')
    def test_reordered_control(self):
        x=self.rows.copy()
        x[0],x[1]=x[1],x[0]
        with self.assertRaises(ValueError):render(x,self.extra)
    def test_duplicate_or_missing(self):
        for rows in (self.rows[:-1],self.rows[:-1]+[self.rows[-2]]):
            with self.assertRaises(ValueError):render(rows,self.extra)
    def test_invalid_count(self):
        for key,wrong in [('flatWorse',9),('hueWorse',.1),('tilesWorse',True),('blindWorse',-1)]:
            rows=copy.deepcopy(self.rows)
            rows[-1][key]=wrong
            with self.assertRaises(ValueError):render(rows,self.extra)
    def test_invalid_measurements(self):
        for key,wrong in [('n1',float('nan')),('n3',float('inf')),('rawMax',None),('math',-1.)]:
            rows=copy.deepcopy(self.rows)
            rows[-1][key]=wrong
            with self.assertRaises(ValueError):render(rows,self.extra)
    def test_unsupported_control_parity(self):
        x=copy.deepcopy(self.rows)
        x[0]['roundedDiff']=0
        with self.assertRaises(ValueError):render(x,self.extra)
    def test_no_hidden_series(self):
        text=render(self.rows,self.extra)
        n=len(self.rows)-2
        self.assertIn(f'{(n+1)//4} seri · {n} aday',text)
        self.assertNotIn('__SUMMARY__',text)
        self.assertIn(f'{(n+1)//4*16512:,}'.replace(',','.'),text)
