import csv
import io
import unittest
import report33 as r
from pathlib import Path

class Page(unittest.TestCase):
    def test_initial(self):
        docs,groups,summary,spots=r.gather(False)
        out=list(csv.reader(io.StringIO(r.export(groups)),delimiter=';'))
        self.assertEqual(len(out),353)
        self.assertTrue(all(len(row)==11 for row in out))
        self.assertEqual(summary['axle']['peak']['delta'],722)
        with self.assertRaises(ValueError):r.render(docs,groups,summary,spots)
    @unittest.skipUnless((r.D/'evidence/pawl33_review.json').is_file(),'await camera verification')
    def test_final(self):
        data=r.gather()
        txt=r.render(*data)
        self.assertIn('3.065.400',txt)
        self.assertEqual(txt.count('<details>'),5)
        self.assertEqual(txt.count('<table>'),9)
        self.assertEqual(txt.count('</table>'),9)
        rows=list(csv.reader(io.StringIO(r.export(data[1])),delimiter=';'))[1:]
        self.assertEqual(len(rows),416)
        for n,s in data[2].items():
            group=[row for row in rows if row[5]==r.labels(n)]
            self.assertEqual(len(group),52)
            self.assertEqual(sum(int(row[4])for row in group),3065400)
            self.assertEqual(sum(int(row[9])for row in group),s['steps'])
            self.assertEqual(sum(int(row[10])for row in group),s['halo'])
if __name__=='__main__':unittest.main()
