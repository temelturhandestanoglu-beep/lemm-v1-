"""Published score plus invented RGB8 only. No method, host or capture execution."""
from contextlib import ExitStack
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np
import driftrerun35 as r

B = r.B
EXTRA = ("fake1", "fake2", "fake3")
LIVE = ("V3", *EXTRA)


def toy_methods():
    return r.fixed()+[dict(name=n, source_sha256=str(i)*64, spv_sha256=dict.fromkeys(r.R.PAIR, str(i)*64))
                      for i, n in enumerate(EXTRA)]


def toy_lines(names):
    rows = []
    for case in B.CASES:
        for name in names:
            tag = case.replace("/", " ")+" "+name
            rows.extend(["RROW "+tag+" 75"+" 0"*8+" 1"+" 0"*10, "AAGE "+tag+" 0"*6,
                         "AROW "+tag+" 0 0 25"+" 0"*11+f" {B.QUIET}"+" 0"*5])
    return rows


class Replay(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        for module, key in ((r.first, "verify_capture"), (r.R, "invoke"), (r.R, "manifest"),
                            (r.first.B, "planes"), (r.first.B, "check"), (r.first.B, "layers")):
            stack.enter_context(patch.object(module, key, side_effect=AssertionError("no execution")))

    def test_published(self):
        doc = r.R.read(r.PATH["score"])
        r.check_previous(doc)
        self.assertEqual(len(doc["records"]), 12)
        self.assertEqual(doc["names"], list(r.PRIOR))
        self.assertEqual(doc["frames"], 6912)
        self.assertEqual(r.scene()["address"], "world")
        self.assertEqual(r.scene()["centers"], 98412)
        self.assertEqual(r.scene()["manifest_sha256"], r.PINS["manifest"])
        self.assertEqual(r.fix.collect.__globals__["PLAN"], B.PLAN)
        self.assertNotEqual(r.first.collect.__globals__["PLAN"], B.PLAN)
        doc["records"]["alt/missing/late"]["means"]["pinion"]["mae"] += 1
        with self.assertRaisesRegex(ValueError, "published Drift"):
            r.check_previous(doc)

    def test_methods(self):
        rows = toy_methods()
        self.assertEqual([m["name"] for m in r.select(rows)], list(LIVE))
        for bad in (rows[:-1], rows[::-1], rows+[rows[-1]], [*rows[:-1], rows[-2]],
                    [*rows[:-1], dict(rows[-1], name="pinion")], [*rows[:-1], dict(rows[-1], name="../a")],
                    [*rows[:-1], dict(rows[-1], source_sha256="not a hash")]):
            with self.assertRaises(ValueError):
                r.select(bad)
        rows[11]["source_sha256"] = "0"*64
        with self.assertRaises(ValueError):
            r.select(rows)

    def test_log(self):
        spec = dict(order=list(B.CASES), frames_per_method=288, cases=dict.fromkeys(B.CASES, dict(n=25)))
        log = "\n".join(["mock", *toy_lines(LIVE), "ADONE 1152 frames 6 scenes 0 locked"])
        r.validate_log(log, "mock", LIVE, spec)
        for wrong in ("missing", "V3", "1152 frames", "6 scenes", "AAGE ", str(B.QUIET)):
            with self.assertRaises(ValueError):
                r.validate_log(log.replace(wrong, "wrong", 1), "mock", LIVE, spec)

    def test_sentinel(self):
        empty = np.zeros((len(r.PRIOR), 2, 6, 3, 3), np.uint8)
        new = empty[:4].copy()
        old, fresh = Path("old"), Path("new")
        a, b = toy_lines(r.PRIOR), toy_lines(LIVE)
        def blocks(path, names):
            return ((case, empty if path.parent == old else new) for case in B.CASES)
        checker = r.bind(r.sentinel, lines=lambda path: a if path.parent == old else b)
        with patch.object(B, "blocks", blocks):
            checker(old, fresh, "base", LIVE)
            for branch in (0, 1):
                new[0, branch, 5, -1, 2] = 1
                with self.assertRaisesRegex(ValueError, "V3 bytes"):
                    checker(old, fresh, "alt", LIVE)
                new.fill(0)
            for j in range(3):
                b[j] += "1"
                with self.assertRaisesRegex(ValueError, "V3 measurement"):
                    checker(old, fresh, "base", LIVE)
                b[j] = a[j]

    def test_direction_and_stop(self):
        # Equal changes to both inputs must cancel before taking magnitudes.
        a = np.full((2, 6, 1, 3), 30, np.uint8)
        b = a.copy()
        b[0, 1, 0, 2] -= 12
        b[1, 1, 0, 2] -= 5
        steps = r.first.periods(np.arange(8, 14)[:, None], 8)
        age, windows = r.first.twins(a, b, steps)
        self.assertEqual(age["residual"]["peak"], 7)
        self.assertEqual(windows["residual"]["stop"]["moving"], 49)
        self.assertEqual(windows["residual"]["after"]["moving"], 49)
        self.assertEqual(windows["residual"]["post"]["moving"], 98)
        self.assertEqual(B.TWINS["spill"][0], ("exact/early", "spill/early"))
        self.assertEqual(B.TWINS["missing"][1], ("exact/late", "missing/late"))

    def test_combined_synthetic(self):
        # All six cases have a toy 5x5 block. Both networks, all 15 methods, no disk output.
        xyz = np.array([(75+x, 20+y, 18) for y in range(5) for x in range(5)], "<i4")
        pair = np.zeros((2, 6, 25, 3), np.uint8)
        def blocks(path, names):
            return ((k, (pair,)*len(names)) for k in B.CASES)
        def edges(case, axis):
            pairs = np.stack(r.first.geometry(xyz)["edges"][axis], axis=1)
            return dict(all=pairs, dark=pairs[:7], line=pairs[7:])
        detail = {a: {k: dict(n=len(v), sha256=r.S.digest(v)) for k, v in edges(None, a).items()}
                  for a in ("x", "y")}
        spec = dict(order=list(B.CASES), cases={}, frames_per_method=288, manifest_sha256=r.PINS["manifest"])
        for case in B.CASES:
            mode, path = B.parts(case)
            spec["cases"][case] = dict(n=25, starts=[0]*17+[25], groups={}, detail=detail,
                address_sha256=r.S.digest(xyz), layers_sha256="x", masks_sha256="y",
                tracked_screen_x_sha256=path, sentinels_sha256=path, guide_support=[],
                frames_sha256=dict(event=case, control=path), plane_sha256=dict(event=dict(rgb_depth=path, motion=mode)))
        rows = toy_methods()
        cfg = dict(host="host", methods=r.select(rows), manifest_sha256=r.first.json_pin(rows))
        files = {n: dict(cases={c: dict.fromkeys(LIVE, r.S.digest(pair)) for c in B.CASES}) for n in r.R.NETS}
        old, new = Path("cached"), Path("fresh")
        def lines(path):
            return toy_lines(r.PRIOR if path.parent == old else LIVE)
        def check_input(data, pin):
            self.assertEqual(pin, r.PINS["manifest"])
            self.assertEqual(data, spec)
        original_read = r.R.read
        def read(path):
            if path == B.RECORD:
                return spec
            if path == Path("fresh/manifest.json"):
                return rows
            return original_read(path)
        gate = r.bind(r.sentinel, lines=lines)
        records = r.bind(r._records, sources=lambda: {}, lines=lines, sentinel=gate)
        with patch.object(B, "blocks", blocks), patch.object(r.first.B, "detail_pairs", edges), \
                patch.object(r.first.B, "coordinates", return_value=xyz), \
                patch.object(r._H, "alignment", return_value=(xyz, {})), \
                patch.object(r._H, "scene", return_value=spec), patch.object(r, "scene", return_value=spec), \
                patch.object(r.first, "check_input", check_input), patch.object(r, "sources", return_value={}), \
                patch.object(r.R, "read", read), patch.object(r.R, "digest", side_effect=lambda p: r.PINS["plan"] if p == B.PLAN else "toy"), \
                patch.object(r.R, "files", side_effect=lambda out, n, cfg: files[n]), \
                patch.object(r, "_records", records), patch.object(r, "check_previous"):
            host = {}
            for row in toy_lines(r.PRIOR):
                tag, _, _, method, *vals = row.split()
                host.setdefault(method, {})[tag] = list(map(float, vals))
            ref = r.metrics(xyz, dict.fromkeys(r.PRIOR, pair), (B.CASES[0], {}))
            ref["host_rows"] = host
            twins = r.first.twin_rows(dict(blocks(old, r.PRIOR)), r.PRIOR, spec)
            prior = dict(host="host", files={}, twins=dict.fromkeys(r.R.NETS, twins),
                         records={n+"/"+c: ref for n in r.R.NETS for c in B.CASES})
            doc = r.analyse(old, new, cfg, prior, files)
            self.assertEqual((doc["frames"], doc["combined_frames"]), (2304, 8640))
            self.assertEqual(doc["cached"], list(r.PRIOR[1:]))
            self.assertEqual(len(doc["records"]), 12)
            for rec in doc["records"].values():
                self.assertEqual(len(rec["contrasts"]), 105)
                self.assertEqual(rec["scores"]["fake3"], ref["scores"]["pinion"])
            for key, v in (("frames", 8640), ("plan_sha256", "other"), ("manifest_sha256", r.PINS["manifest"])):
                with self.assertRaises(ValueError):
                    r.verify(dict(doc, **{key: v}), prior)
            hit = doc["records"]["alt/missing/late"]["detail"]["x"]["line"]["stats"]["pinion"]["added"]
            hit[0] += 1
            with self.assertRaisesRegex(ValueError, "cached result"):
                r.verify(doc, prior)
            hit[0] -= 1
            cap = doc["twins"]["base"]["spill"][0]
            cap["windows"]["pinion"]["residual"]["post"]["moving"] += 1
            with self.assertRaisesRegex(ValueError, "cached guide"):
                r.verify(doc, prior)
            cap["windows"]["pinion"]["residual"]["post"]["moving"] -= 1
            cap["windows"]["fake3"]["residual"]["post"]["moving"] += 1
            with self.assertRaisesRegex(ValueError, "post split"):
                r.verify(doc, prior)


if __name__ == "__main__":
    unittest.main()
