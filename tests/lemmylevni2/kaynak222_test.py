"""Çevrimdışı kaynak analizi ve kontrollü sahiplik örnekleri."""
import csv
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

tool = Path(__file__).resolve().parents[2] / "tools/kaynak222.py"
lib = runpy.run_path(str(tool))
analyze = lib["analyze"]
UNKNOWN, CLEAR, RISK, LEAK = (lib[k] for k in ("UNKNOWN", "CLEAR", "RISK", "LEAK"))
MB = 1 << 20


def series(vals, mode="nr", session="1", role="game", phase="settled"):
    return [[session, "123", role, "test", "1440p", mode, i*60000, i, phase,
             "private", "B", v*MB, "", "", ""] for i, v in enumerate(vals)]


def event(t, op, size, who="11", ident="heap"):
    return ["1", "123", "game", "test", "1440p", "nr", t, 0, op,
            "texture", "B", size, "bridge", who, ident]


class TestResource(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "samples.csv"

    def write(self, data):
        with self.path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(lib["FIELDS"])
            writer.writerows(data)

    def run_rows(self, data):
        self.write(data)
        return analyze([self.path])

    def test_missing(self):
        for data in ([], series([1])[0:1]*2, [series([0])[0][:-1]],
                     [event(0, "owner_end", 0, ident="-")], [event(0, "free", 1)]):
            with self.assertRaises(ValueError):
                self.run_rows(data)

    def test_samples(self):
        for n in (1, 7, 8, 9):
            self.assertEqual(self.run_rows(series([7]*n))[0]["state"], UNKNOWN if n < 8 else CLEAR)
        self.assertEqual(self.run_rows(series([7]*9, phase="sample"))[0]["state"], UNKNOWN)

    def test_plateau(self):
        pool, vals = [], []
        for i in range(16):
            if i < 5:
                pool.append(bytearray(MB))
            vals.append(len(pool))
        row = self.run_rows(series(vals))[0]
        self.assertEqual((row["state"], row["peak"], row["remaining"]), (CLEAR, 5, 4))
        pool.clear()

    def test_warmup(self):
        data = series([1, 3, 7]+[8]*8)
        for r in data[:3]:
            r[8] = "warm"
        row = self.run_rows(data)[0]
        self.assertEqual((row["warm"],row["start"],row["remaining"]), (3,8,0))

    def test_controls(self):
        control = series([0,6]*4, mode="off")
        other = series([0,9]*4, role="host", mode="off")
        rows = self.run_rows(control + other + sum((series(range(8), session=str(i)) for i in (2,3,4)), []))
        self.assertEqual(len(rows), 5)
        for row in rows[2:]:
            self.assertEqual((row["state"],row["sessions"],row["noise"]), (RISK,3,6))
            self.assertEqual((row["per_min"],row["per_cycle"]), (1,1))
        self.assertEqual(self.run_rows(series([0,7]*4, mode="off")+series(range(8)))[-1]["state"], UNKNOWN)

    def test_lifetime(self):
        block = bytearray(MB)
        size = len(block)
        heap = [event(0, "alloc", size), event(1, "alias", 0)]
        close = event(3, "owner_end", 0, ident="-")
        # Simulate an allocator that still holds storage after its owner was destroyed.
        self.assertEqual(self.run_rows(heap)[0]["state"], UNKNOWN)
        leak = self.run_rows(heap+[close])[0]
        self.assertEqual((leak["state"], leak["remaining_bytes"], leak["live_count"]), (LEAK,size,1))
        block.clear()
        free = event(2, "free", size)
        ok = self.run_rows(heap+[free,close])[0]
        self.assertEqual((ok["state"],ok["peak_bytes"],ok["remaining_bytes"]), (CLEAR,size,0))
        for records in ([free, free], [event(2,"free",size,"12")], [event(2,"free",1)], [close, free]):
            with self.assertRaises(ValueError):
                self.run_rows(heap + records)

    def test_late_growth(self):
        # A high first sample can conceal the subsequent sustained increase.
        row = self.run_rows(series([500,500,50,50,80,90,100,110]))[0]
        self.assertEqual(row["state"], RISK)
        self.assertEqual(row["trend"], "geç artış")
        self.assertEqual(self.run_rows(series([500,500,50,50,80,90,90,90]))[0]["state"], UNKNOWN)

    def test_cross_owner_and_units(self):
        for bad in ([event(0,"alloc",1), event(1,"alias",0,"12")],
                    series([1]*8)+[series([1]*9)[-1][:10]+["count",1,"","",""]],
                    [series([2**64])[0]]):
            with self.assertRaises(ValueError):
                self.run_rows(bad)

    def test_cli(self):
        for data, status in ((series(range(8)), 1), (series([3]*8), 0), (series([1]*7), 2)):
            self.write(data)
            out = self.path.parent / str(status)
            run = subprocess.run([sys.executable, "-IB", tool, self.path, "--out", out], timeout=10)
            self.assertEqual(run.returncode, status)
            self.assertEqual(len(json.loads((out / "kaynak.json").read_text(encoding="utf8"))), 1)
            self.assertTrue((out / "kaynak.md").is_file())


if __name__ == "__main__":
    unittest.main()
