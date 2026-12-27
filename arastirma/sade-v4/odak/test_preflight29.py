"""Dosya kimliği, eksik çift ve yalnız özel kopyada değişim denetimleri."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
from unittest.mock import patch
import unittest
import preflight29 as p


def sample():
    old = {p.PAIR[0]:b"old1",p.PAIR[1]:b"old2","common.spv":b"same",p.LIC:b"license"}
    new = {p.PAIR[0]:b"new1",p.PAIR[1]:b"new2","common.spv":b"same",p.SRC:b"source"}
    return old,new


class TestLab(unittest.TestCase):
    def test_records(self):
        a,b = p.pinned()
        self.assertEqual(len(a),43)
        self.assertEqual(len(b),43)
        self.assertEqual(len(p.compare(a,b)["unchanged"]),40)
        self.assertEqual(a[p.PAIR[0]][:16],"9ecd609fc2ba1fd0")
        self.assertEqual(b[p.PAIR[0]][:16],"4f87a5ba201e9acd")
        saved = json.loads(p.OUT.read_bytes())
        self.assertEqual(p.report(a,b,saved["trials"]),saved)
        self.assertEqual(p.encode(saved),p.OUT.read_bytes())
        self.assertEqual(saved["before"],saved["after"])
        self.assertNotEqual(saved["before"],saved["during"])
        self.assertEqual(saved["temporary"]["changed"],list(p.PAIR))
        self.assertEqual(saved["temporary"]["added"]+saved["temporary"]["removed"],[])
        self.assertEqual(len(saved["trials"]),9)
        for k,row in saved["trials"].items():
            if k in ("complete","pause_apply","pause_revert"):
                self.assertEqual(row,dict(restored=True,manifest=saved["before"]))
            else:
                self.assertTrue(row["unchanged"] and row["rejected"])

    def test_rehearsal(self):
        a,b = sample()
        before = p.checksums(a),p.checksums(b)
        trials = p.rehearse(a,b)
        self.assertEqual(before,(p.checksums(a),p.checksums(b)))
        self.assertEqual({k for k,v in trials.items() if v.get("restored")},
                         {"complete","pause_apply","pause_revert"})
        self.assertEqual({k for k,v in trials.items() if v.get("unchanged")},
                         {"mixed_first","mixed_second","foreign_pair","foreign_support","bad_backup","damaged_stage"})

    def test_mismatched_inputs(self):
        a,b = sample()
        for change in ({"common.spv":b"broken"},{p.PAIR[0]:a[p.PAIR[0]]},
                       {p.PAIR[1]:a[p.PAIR[1]]},{"extra":b"x"},{"../extra":b"x"}):
            with self.subTest(change=change),self.assertRaises(p.Mismatch):
                p.rehearse(a,{**b,**change})
        with self.assertRaises(p.Mismatch):
            p.rehearse(Path("."),b)

    def test_tree(self):
        a,b = sample()
        with TemporaryDirectory() as d:
            root = Path(d)
            pins = p.checksums(a)
            for k,v in a.items():
                (root/k).write_bytes(v)
            self.assertEqual(p.snapshot(root,pins),a)
            other = root/"extra"
            other.mkdir()
            with self.assertRaises(p.Mismatch):
                p.snapshot(root,pins)
            other.rmdir()
            for k in p.PAIR:
                path = root/k
                path.unlink()
                with self.assertRaises(p.Mismatch):
                    p.snapshot(root,pins)
                path.write_bytes(b[k])
                with self.assertRaises(p.Mismatch):
                    p.snapshot(root,pins)
                self.assertEqual(path.read_bytes(),b[k])
                path.write_bytes(a[k])
            self.assertEqual(p.snapshot(root,pins),a)

    @unittest.skipIf(os.name=="nt","Bağlantı oluşturma izni ortama bağlı")
    def test_links(self):
        with TemporaryDirectory() as d:
            folder = Path(d)/"tree"
            folder.mkdir()
            actual = Path(d)/"payload"
            actual.write_bytes(b"abc")
            alias = folder/"one"
            for make in (alias.symlink_to,alias.hardlink_to):
                make(actual)
                with self.assertRaises(p.Mismatch):
                    p.snapshot(folder,{"one":p.digest(b"abc")})
                alias.unlink()
            self.assertEqual(actual.read_bytes(),b"abc")

    def test_input_recheck(self):
        a,b = sample()
        with TemporaryDirectory() as d:
            left,right = Path(d)/"a",Path(d)/"b"
            for root,tree in ((left,a),(right,b)):
                root.mkdir()
                for k,v in tree.items():
                    (root/k).write_bytes(v)
            def mutate(*_):
                (left/p.PAIR[0]).write_bytes(b"different")
                return {}
            with patch.object(p,"pinned",return_value=(p.checksums(a),p.checksums(b))),\
                 patch.object(p,"rehearse",side_effect=mutate),self.assertRaises(p.Mismatch):
                p.run(left,right)
            self.assertEqual((left/p.PAIR[0]).read_bytes(),b"different")

    def test_wrong_parent(self):
        with TemporaryDirectory() as d,patch.object(p,"temporary_parent",return_value=Path(d)/"sub"),\
             self.assertRaisesRegex(p.Mismatch,"geçici dizin"):
            p.run(d,d)


if __name__=="__main__":
    unittest.main()
