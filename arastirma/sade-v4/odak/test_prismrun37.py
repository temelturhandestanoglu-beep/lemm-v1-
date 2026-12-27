"""Tiny artificial archives and protocol fixtures. No PRISM37 image, network or host invocation."""
from copy import deepcopy
from hashlib import sha256
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

import prismrun37 as r


def row(name, seed):
    return dict(name=name, source_sha256=str(seed)*64,
                spv_sha256={k: str(seed+j)*64 for j, k in enumerate(r.R.PAIR)})


def fake_selection():
    pick = row("davit", 6)
    program = dict(family="mast35", source_sha256=pick["source_sha256"], spv_sha256=pick["spv_sha256"])
    return dict(strength=3., selected=pick["name"], selected_row=pick, selected_program=program)


def tiny(rate, case, t, event):
    v = rate+20*("bc".index(case))+int(event)*5+t
    return (np.full((2, 4, 4), v, np.uint8), np.full((2, 4, 2), v+.25, "<f2"),
            np.full((2, 4), v/32, "<f4"))


def fake_log(rate, names):
    lines = ["fake", "maintenance4=1 storageExtendedFormats=1 storageReadWithoutFormat=0 storageWriteWithoutFormat=1"]
    length = {30: 13, 60: 25}[rate]
    for name in names:
        lines.extend("[nr] RenoDX "+(item or "fast first use 368x208: pipelines 12.945 ms, images+barriers 0.455 ms (CPU)")
                     for item in r.STARTUP)
        for k in range(8):
            for side in (0, 1):
                lines.append(f"PRISM37 {name} {k} {side} {length} {length+1}")
    lines.append("PRISMEND 624 672" if rate == 30 else "PRISMEND 1200 1248")
    return "\n".join(lines)+"\n"


class Protocol(unittest.TestCase):
    def test_schedule(self):
        c = r.counts()
        self.assertEqual(c["frames_by_rate"], {"30": 208, "60": 400})
        self.assertEqual(c["calls_by_rate"], {"30": 224, "60": 416})
        self.assertEqual((c["frames"], c["calls"]), (3648, 3840))
        self.assertEqual(r.shape(30), (3, 8, 2, 13, 208, 368, 3))
        with self.assertRaises(ValueError):
            r.stem("base", 24)

    def test_only_selected(self):
        a = [row("V3", 1), row("other", 3), row("mast", 4)]
        s = fake_selection()
        self.assertEqual(r.methods(a, s), [a[0], a[2], s["selected_row"]])
        for k, value in (("selected", "mast"), ("strength", 2.), ("selected_row", row("davit", 3))):
            with self.assertRaises(ValueError):
                r.methods(a, {**s, k: value})
        s["selected_program"]["family"] = "spar36"
        with self.assertRaises(ValueError):
            r.methods(a, s)
        with self.assertRaises(ValueError):
            r.methods([a[0], a[2], a[2]], fake_selection())

    def test_log(self):
        names = ["V3", "mast", "davit"]
        for rate in r.RATES:
            log = fake_log(rate, names)
            r.validate_log(log, "fake", names, rate)
            for old, new in (("12.945", "12,945"), ("depth mode 1", "depth mode 0"),
                             ("368x208", "224x128"), ("PRISM37 davit 6 1", "PRISM37 davit 6 0"),
                             ("PRISMEND", "PRISMEND 0"), ("fake", "unexpected"), ("Sade", "fallback")):
                with self.assertRaises(ValueError):
                    r.validate_log(log.replace(old, new, 1), "fake", names, rate)
            for bad in (log+"extra\n", "\n".join(log.splitlines()[0:4]+log.splitlines()[5:])):
                with self.assertRaises(ValueError):
                    r.validate_log(bad, "fake", names, rate)

    def test_three_planes(self):
        raw = b"".join(a.tobytes() for k in "bc" for event in (True, False) for t in range(3)
                       for a in tiny(30, k, t, event))
        def check(data):
            return r.inspect_input(io.BytesIO(data), 30, "bc", (2, 4), 3, tiny)
        self.assertEqual(check(raw), r.inspect_input(io.BytesIO(raw), 30, "bc", (2, 4), 3))
        self.assertEqual(check(raw)["frames"]["c"][1][2], [sha256(a).hexdigest() for a in tiny(30, "c", 2, False)])
        for bad in (raw+b"x", raw[:-1], raw[::-1]):
            with self.assertRaises(ValueError):
                check(bad)
        for pos in (0, 32, 64, len(raw)-1):
            bad = bytearray(raw)
            bad[pos] ^= 1
            with self.assertRaises(ValueError):
                check(bad)

    def test_rate_guide_twins(self):
        def frames(rate, case):
            return [[[i*60//rate, (rate if i else 0)+(int(i and case.endswith("spill") and side == 0)), "z"]
                     for i in range(r.LENGTH[rate])] for side in range(2)]
        d = {str(rate): dict(frames={k: frames(rate, k) for k in r.CASES}) for rate in r.RATES}
        r.twins(d)
        for side, t, channel in ((1, 3, 1), (0, 0, 1), (0, 3, 0), (0, 4, 2)):
            a = deepcopy(d)
            a["60"]["frames"][r.CASES[1]][side][t][channel] = "bad"
            with self.assertRaises(ValueError):
                r.twins(a)

    def test_rgb_order(self):
        shape = (3, 8, 2, 3, 2, 4, 3)
        a = np.arange(np.prod(shape)).astype("u1").reshape(shape)
        with TemporaryDirectory() as tmp, patch.object(r, "shape", return_value=shape):
            path = Path(tmp)/"base30.bin"
            path.write_bytes(a.tobytes())
            cfg = dict(device="fake", names=["V3", "mast", "davit"])
            path.with_suffix(".txt").write_text(fake_log(30, cfg["names"]))
            files = r.files(Path(tmp), cfg, "base", 30)
            self.assertEqual(files["trace"], sha256(a).hexdigest())
            for j, (case, block) in enumerate(r.blocks(tmp, "base", 30)):
                self.assertEqual(case, r.CASES[j])
                self.assertFalse(block.flags.writeable)
                np.testing.assert_array_equal(block, a[:, j])
                for m, name in enumerate(cfg["names"]):
                    self.assertEqual(files["cases"][case][name], sha256(a[m, j]).hexdigest())
            del block
            for data in (a.tobytes()+b"x", a.tobytes()[:-1]):
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    next(r.blocks(tmp, "base", 30))

    def test_lock_does_not_open_inputs(self):
        cfg = dict(methods=[], generated={}, orchard="toy", extra=[])
        with TemporaryDirectory() as tmp, patch.object(r, "recipe", return_value=(cfg, {}, {})), \
                patch.object(r.R, "invoke", return_value="mock compiler\n") as invoke, \
                patch.object(r, "compiled", return_value={}), patch.object(r, "game") as inputs:
            root = Path(tmp)/"toy"
            pin = r.lock(Path(tmp)/"old", root)
            self.assertEqual(r.locked(root, pin)["generated"], {})
            self.assertEqual(len(invoke.call_args_list), 5)
            self.assertEqual([v.args[1] for v in invoke.call_args_list], ["-std=c++20"]*4+["--version"])
            inputs.assert_not_called()
            with self.assertRaises(ValueError):
                r.locked(root, "0"*64)
            (root/"unexpected.spv").write_bytes(b"mock")
            with self.assertRaises(ValueError):
                r.locked(root, pin)

    def test_guard_wiring(self):
        src = 'require(pass < 2 && calls < 2, "Unexpected network call");'
        self.assertIn("pass==(i&1u)", r.instrument(src))
        with self.assertRaises(ValueError):
            r.instrument(src+src)
        body = r.harness("/* fake */", 3, False)
        self.assertIn("equalInputs(", body)
        self.assertIn("!std::memcmp(", body)
        self.assertIn("V3,3.f", body)


if __name__ == "__main__":
    unittest.main()
