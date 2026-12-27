"""Blind-runner checks. Use synthetic method bytes and logs only, no network or candidate calls."""
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace
import unittest

R = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("phaseveilrun.py"))))


class Runner(unittest.TestCase):
    def test_reference_archive(self):
        orchard, weight, scene = R.archived()
        self.assertEqual(len(orchard["binaries"]), 42)
        for key in ("v.comp", *R.PAIR):
            self.assertEqual(orchard["generated"]["plum/"+key], weight["generated"]["plum/"+key])
        self.assertEqual(scene["order"], list(R.P.CASES))
        self.assertEqual((scene["frames_per_method"], scene["bytes_per_method"]), (144, 1406376))

    def test_labels(self):
        names = (*R.CONTROLS, "future", "extra-2")
        self.assertEqual(R.names_only(iter(names)), names)
        for invalid in (names[1:], names[::-1], names+("aspen",), names+("trial_clean",),
                        names+("../target",), names+("this that",), names+("",)):
            with self.assertRaises(ValueError):
                R.names_only(invalid)
        self.assertEqual(R.pairs(["x=./a=b"]), [("x", Path("a=b"))])
        for bad in (["x="], ["x"], ["x=y", "x=z"]):
            with self.assertRaises(ValueError):
                R.pairs(bad)

    def test_method_pins_and_common_support(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p/"v.comp").write_text("example")
            base = {k: "0"*64 for k in R.PAIR}
            base["support.spv"] = "1"*64
            for key in R.PAIR:
                (p/key).write_bytes(key.encode())
            row = R.method("trial", p, p/"v.comp", base)
            self.assertEqual(row["source_sha256"], R.digest(p/"v.comp"))
            self.assertEqual(row["spv_sha256"], {k: R.digest(p/k) for k in R.PAIR})
            with self.assertRaises(ValueError):
                R.method("V3", p, p/"v.comp", base)
            (p/"support.spv").write_bytes(b"altered")
            with self.assertRaises(ValueError):
                R.method("trial", p, p/"v.comp", base)
            base["support.spv"] = R.digest(p/"support.spv")
            with self.assertRaises(ValueError):
                R.method("V3", p, p/"v.comp", base)
            (p/"unknown.spv").write_bytes(b"extra")
            with self.assertRaises(ValueError):
                R.method("trial", p, p/"v.comp", base)

    def test_exclusive_write_and_tamper(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)/"manifest.json"
            pin = R.write(p, [{"name": "trial"}])
            R.verify(p, pin)
            with self.assertRaises(FileExistsError):
                R.write(p, [])
            p.write_text("[]")
            with self.assertRaises(ValueError):
                R.checked_manifest(p, pin)

    def test_log_and_coverage(self):
        scene = R.read(R.P.RECORD)
        names = (*R.CONTROLS, "test")
        rows = ["test device"]
        for case in scene["order"]:
            count = scene["cases"][case]["n"]
            for name in names:
                stem = case.replace("/", " ")+" "+name
                rows.extend(["RROW "+stem+f" {count*3}"+" 0"*19, "AAGE "+stem+" 0"*6,
                             "AROW "+stem+f" 0 0 {count}"+" 0"*17])
        rows.append("ADONE 720 frames 6 scenes 0 locked")
        log = "\n".join(rows)
        R.validate_log(log, "test device", names, scene)
        for bad in (log.replace("720", "719"), log.replace("AROW", "AAGE", 1),
                    log.replace(" 8485 ", " 8484 ", 1), log.replace(" 0 ", " nan ", 1),
                    log.replace(" V3 ", " wrong ", 1), "\n".join(rows[:-2]+rows[-1:])):
            with self.assertRaises(ValueError):
                R.validate_log(bad, "test device", names, scene)


if __name__ == "__main__":
    unittest.main()
