"""Static pins, tiny invented inputs and mocked host only, no network calls."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
import cutrun34 as run

B = run.B
NAMES = (*run.CONTROL, "trial")
FEATURES = "maintenance4=1 storageExtendedFormats=1 storageReadWithoutFormat=0 storageWriteWithoutFormat=1"


def method(name, i):
    return dict(name=name, directory="/toy/"+name, source="/toy/"+name+"/v.comp",
                source_sha256=sha256(bytes([i])).hexdigest(),
                spv_sha256={k: sha256(bytes([i])+k.encode()).hexdigest() for k in run.R.PAIR})


def fake_game(arm, i):
    style, q = B.key(arm, i)
    return tuple(np.full((B.H, B.W, 4), code, np.uint8) for code in (10*style+q, 20+q, 30+q))


def fake_raw(names):
    return b"".join(bytes([m*32+arm*5+i])*(B.H*B.W*3)
                    for m, _ in enumerate(names) for arm in (0, 1, 2, 3, 1)
                    for i in range(B.POST+(B.PREFIX if arm else 0)))


def fake_log(names):
    rows = ["toy", FEATURES]
    for name in names:
        for a in B.ARMS:
            n = B.offset(a)+B.POST
            rows.append(f"CUTARM {name} {a} {n} {n+1}")
    rows.append(f"CUTDONE {len(names)*33} {len(names)*38}")
    return "\n".join(rows)+"\n"


class Locked(unittest.TestCase):
    def setUp(self):
        for mod, name in ((B, "planes"), (run.R, "invoke"), (run.R, "method")):
            stop = patch.object(mod, name, side_effect=AssertionError("no real runs"))
            stop.start()
            self.addCleanup(stop.stop)

    def test_plan(self):
        pins = run.sources()
        self.assertTrue(run.PINS.items() <= pins.items())
        self.assertIn("cutscore34.py", pins)
        self.assertEqual(tuple(x["name"] for x in run.controls()), run.CONTROL)
        c = run.counts(4)
        self.assertEqual((c["frames"], c["calls"], c["bytes_per_method"]), (6144, 6184, 66060288))
        self.assertEqual((run.counts(3)["frames"], run.counts(3)["calls"]), (4608, 4638))
        self.assertEqual(c["lengths"], dict(cold=128, a=160, b=160, join=160, repeat_a=160))
        self.assertEqual((c["strength"], c["version"]), (3., 3))
        self.assertEqual(run.NETS, ("base", "alt"))

    def test_cpp(self):
        host = run.host()
        for k in (B.SCENE, B.RUN, "states.clear();", "equalInputs(ref[a],p)",
                  "equalInputs(cur[1],p)", "require(p.rgb==cur[1].rgb",
                  "std::memcmp(", "gold33.eof()", "V3,3.f"):
            self.assertIn(k, host)
        self.assertLess(host.index("states.clear();"), host.index("for(int a=0;a<cutArms"))
        self.assertEqual(host.count("p=play33("), 1)
        self.assertIn(B.SCENE, B.harness(cpu=True))

    def test_select(self):
        rows = [method(k, i) for i, k in enumerate(run.CONTROL)]
        new = method("trial", 4)
        self.assertEqual(run.select(rows, new), dict(candidate="trial", methods=rows+[new]))
        for i in (1, 2):
            for alias in (rows[i]["name"], "alias"):
                self.assertEqual(run.select(rows, method(alias, i)), dict(candidate=rows[i]["name"], methods=rows))
        for bad in (method("V3", 0), method("clone", 0), method("pinion", 3),
                    method("a_clean", 3), method("../a", 3), dict(new, spv_sha256=rows[1]["spv_sha256"])):
            with self.assertRaises(ValueError):
                run.select(rows, bad)

    def test_manifest_lock(self):
        rows = [method(k, i) for i, k in enumerate(NAMES)]
        doc = dict(candidate="trial", methods=rows, source_set_sha256="locked")
        with patch.object(run, "verify", side_effect=ValueError("pin")), self.assertRaises(ValueError):
            run.checked_manifest("never", "wrong")
        with patch.object(run, "verify"), patch.object(run, "read", return_value=doc), \
             patch.object(run, "manifest", return_value=deepcopy(doc)):
            self.assertEqual(run.checked_manifest("toy", "pin"), doc)
            doc["methods"][2]["source_sha256"] = "changed"
            with self.assertRaises(ValueError):
                run.checked_manifest("toy", "pin")

    def tiny(self):
        toy = patch.multiple(B, H=2, W=4, POST=5, PREFIX=2, PERIOD=2, TRAVEL=4)
        toy.start()
        self.addCleanup(toy.stop)

    def test_plane_bytes(self):
        self.tiny()
        raw = b"".join(x.tobytes() for a in B.ARMS for t in range(B.offset(a)+B.POST) for x in fake_game(a, t))
        with patch.object(B, "planes", side_effect=fake_game):
            check = B.verify_inputs(BytesIO(raw))
        d = run.inspect_inputs(BytesIO(raw))
        self.assertEqual(d["input_sha256"], sha256(raw).hexdigest())
        self.assertEqual(d["inputs"], json.loads(json.dumps(check)))
        for change in (raw[:-1], raw+b"x", b"x"+raw[1:], raw[:-1]+b"x"):
            with self.assertRaises(ValueError):
                run.inspect_inputs(BytesIO(change))

    def test_raw_array(self):
        self.tiny()
        raw = fake_raw(NAMES)
        records = dict(run.decode(BytesIO(raw), NAMES))
        self.assertEqual(tuple(records), NAMES)
        self.assertEqual(records["heddle"]["cold"].shape, (5, 2, 4, 3))
        self.assertEqual(records["trial"]["join"].shape, (7, 2, 4, 3))
        self.assertEqual(records["trial"]["join"][6, 1, 3, 2], 117)
        self.assertEqual(records["V3"]["repeat_a"][0, 0, 0, 0], 5)
        for corrupt in (raw[:-1], raw+b"x", raw[:-1]+b"x", bytes(len(raw)//2)):
            with self.assertRaises(ValueError):
                dict(run.decode(BytesIO(corrupt), NAMES))
        with self.assertRaises(ValueError):
            dict(run.blocks("never", ("V3", "V3")))

    def test_log(self):
        self.tiny()
        log = fake_log(NAMES)
        run.validate_log(log, "toy", NAMES)
        for old, new in (("toy", "gpu"), (" 132 152", " 132 151"), (" 7 8", " 7 7"),
                         ("cold", "a"), ("repeat_a", ""), ("pinion", "other"),
                         ("maintenance4=1", "maintenance4=0")):
            with self.assertRaises(ValueError):
                run.validate_log(log.replace(old, new, 1), "toy", NAMES)
        with self.assertRaises(ValueError):
            run.validate_log(log+"Validation Error\n", "toy", NAMES)

    def test_file_ledger_and_verification(self):
        self.tiny()
        raw = fake_raw(NAMES)
        cfg = dict(device="toy", methods=[{"name": n} for n in NAMES])
        with patch.object(Path, "stat", return_value=SimpleNamespace(st_size=len(raw))), \
             patch.object(Path, "open", return_value=BytesIO(raw)), \
             patch.object(Path, "read_text", return_value=fake_log(NAMES)), \
             patch.object(run, "digest", return_value="hash"):
            files = run.files(Path("/toy"), "base", cfg)
        self.assertEqual(files["arms"]["V3"]["cold"], sha256(raw[:120]).hexdigest())
        self.assertEqual(files["arms"]["trial"]["repeat_a"], files["arms"]["trial"]["a"])
        ledger = {k: deepcopy(files) for k in run.NETS}
        cap = dict(**cfg, prepared_sha256="pin", files=deepcopy(ledger))
        with patch.object(run, "inspect", return_value=cfg), \
             patch.object(run, "files", side_effect=lambda root, net, cfg: ledger[net]), \
             patch.object(run, "read", return_value=cap), patch.object(run, "digest", return_value="sha"):
            self.assertEqual(run.verify_capture("/toy", "pin"), "sha")
            with self.assertRaises(ValueError):
                run.verify_capture("/toy", "bad pin")
            cap["files"]["alt"]["arms"]["heddle"]["join"] = "wrong"
            with self.assertRaises(ValueError):
                run.verify_capture("/toy", "pin")


if __name__ == "__main__":
    unittest.main()
