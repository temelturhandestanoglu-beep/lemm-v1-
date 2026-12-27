"""A reproducible local comparison does not waive the exact CI controls."""
import unittest
import returnaudit as a
import returnreplay as repeat
import fitreturn_report as report
from summary import D,read

class Controls(unittest.TestCase):
    def test_repeat(self):
        d=read('returnreplay')
        repeat.verify(d)
        d['log']['alt'][3]+=' 0'
        with self.assertRaises(AssertionError):repeat.verify(d)
    def test_controls(self):
        main,extra=read('fitreturn'),read('returnflat')
        record=a.discrepancies(main,extra)
        self.assertEqual(record,read('returnaudit'))
        self.assertEqual([i['changed']for i in record['comparisons'].values()],[21,3,26,7])
        self.assertFalse(record['compatible'])
        with self.assertRaises(AssertionError):a.g.verify(extra)
    def test_local(self):
        rows=a.local(read('fitreturn'),read('returnflat'))
        for name in a.f.NAMES[2:]:
            for key,v in rows[name].items():
                if key.split('/')[1] in ('flat','tint'):
                    self.assertEqual(v,rows['larch'][key])
        self.assertEqual([v['age3']for key,v in rows['nofit'].items()if key.endswith('/flash5')],[0.]*6)
    def test_tables(self):
        doc=(D/'FITRETURN.md').read_text()
        r=a.f.decode(read('fitreturn')['log'])
        for fn in (report.table,report.extremes):self.assertIn(fn(r),doc)
