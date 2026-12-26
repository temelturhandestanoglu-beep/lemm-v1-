"""Replay data controls, including deliberate negative tests."""
import tempfile,unittest,contextlib,io
from pathlib import Path
from unittest.mock import patch
import report as r
class Capture(unittest.TestCase):
    def check_broken(self,name,edit):
        with tempfile.TemporaryDirectory() as root:
            f=Path(root)/(name+'-alt.txt')
            s=(r.EV/f.name).read_text()
            rows=s.splitlines()
            edit(rows)
            f.write_text('\n'.join(rows)+'\n')
            with patch.object(r,'EV',Path(root)):
                with self.assertRaises((AssertionError,ValueError)):r.read(name,'alt')
    def test_prior(self):
        for n in r.nets:r.read('early',n)
    def test_missing_frame(self):
        self.check_broken('early',lambda rows:rows.pop(-8))
    def test_control(self):
        def alter(rows):
            i=next(i for i,j in enumerate(rows) if j.startswith('KROW 0 30 V3 '))
            s=rows[i].split();s[7]='0.99999';rows[i]=' '.join(s)
        self.check_broken('early',alter)
    def test_broken_pair(self):
        def alter(rows):
            i=next(i for i,j in enumerate(rows) if j.startswith('AROW dark walk30 '))
            s=rows[i].split();s[9]='0.00';rows[i]=' '.join(s)
        self.check_broken('early',alter)
    def test_locked(self):
        def alter(rows):rows[1]='ILOCK 1 4 1'
        self.check_broken('early',alter)
    def test_duplicate(self):
        def alter(rows):rows[-4]=rows[-5]
        self.check_broken('early',alter)
    def test_not_finite(self):
        def alter(rows):
            s=rows[-4].split();s[-1]='nan';rows[-4]=' '.join(s)
        self.check_broken('early',alter)
    def test_all(self):
        with contextlib.redirect_stdout(io.StringIO()):
            out=r.score(list(r.variants))
        self.assertEqual(len(out['dark']),11)
        self.assertTrue(all(m['first6']['count']==24 for m in out['light'].values()))
        self.assertTrue(all(m['first3']['count']==4 for m in out['dark_walk'].values()))
    def test_first_and_second(self):
        def alter(rows):
            i=next(i for i,j in enumerate(rows) if j.startswith('AAGE '))
            s=rows[i].split();s[5]='900';rows[i]=' '.join(s)
        self.check_broken('texture',alter)
if __name__=='__main__':unittest.main()
