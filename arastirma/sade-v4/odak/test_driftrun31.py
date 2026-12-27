"""Yapay verilerle Drift bağlama, metrikler, ikizler ve kimlik denetimi."""
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np
import driftrun31 as r

B = r.B
NAMES = [*r.CONTROL, "artificial"]


def fake_spec():
    p = r.plan()
    cases = {}
    for case in B.CASES:
        mode, path = B.parts(case)
        last = B.LAST_MOVING[path]
        g = dict(during=100*(last-5), straddle=500, at_stop=100, after=(17-last)*100,
                 would_edit=200, moving_unedited=last*100-200)
        cases[case] = dict(n=1800, starts=[100]*18, groups=g, detail={}, address_sha256="array",
            layers_sha256="same", masks_sha256=path, tracked_screen_x_sha256=path, sentinels_sha256=path,
            guide_support=[0]+[10]*last+[0]*(23-last), frames_sha256=dict(event=case, control=path),
            plane_sha256=dict(event=dict(rgb_depth=path, motion=mode)))
    pins = dict(host=p["host"], cpu=p["cpu"], scene=p["scene"], fixture=p["fixture_include"],
                fast=B.L.FAST_PIN, reversal=p["sources"]["../denge/reversal.inc"],
                generator=p["sources"]["drift30.py"], phaseveil=p["sources"]["phaseveil.py"],
                blind26=p["sources"]["blind26.py"], harbor28=p["sources"]["harbor28.py"])
    return dict(size=[448, 256], frames=24, paired_ages=6, margin=5, fixture="drift30", quiet_start=330,
                address="world", last_moving=B.LAST_MOVING.copy(), frames_per_method=288, order=list(B.CASES),
                cases=cases, manifest_sha256="fake", plan_sha256=r.PLAN_PIN, sha256=pins, centers=10800,
                paired_observations=64800, bytes_per_method=388800)


def log():
    lines = ["mock"]
    for case in B.CASES:
        for name in NAMES:
            tag = case.replace("/", " ")+" "+name
            lines.extend(["RROW "+tag+" 5400"+" 0"*8+" 1"+" 0"*10, "AAGE "+tag+" 0"*6,
                          "AROW "+tag+" 0 0 1800"+" 0"*11+" 1918062"+" 0"*5])
    return "\n".join([*lines, "ADONE 3456 frames 6 scenes 0 locked"])


def twin_fixture():
    spec = fake_spec()
    xyz = np.array([(60+i, 55, t) for i, t in enumerate((8, 14, 18))], "<i4")
    for case in B.CASES:
        spec["cases"][case].update(n=3, starts=np.bincount(xyz[:, 2])[1:].tolist(),
                                   address_sha256=r.S.digest(xyz))
    blocks = {case: np.zeros((2, 2, 6, 3, 3), np.uint8) for case in B.CASES}
    # First stop at frame 9. Same world address has its first observation at frame 8.
    blocks["spill/early"][1, 0, 1, 0, 0] = 40
    blocks["spill/early"][1, 1, 1, 0, 0] = 10
    # Frame 16 is one frame past the other stop. Bare output is unchanged here.
    blocks["missing/late"][1, 0, 2, 1, 2] = 3
    with patch.object(B, "coordinates", return_value=xyz):
        twins = r.twin_rows(blocks, ["V3", "artificial"], spec)
    return spec, twins


class Drift(unittest.TestCase):
    def setUp(self):
        guard = ExitStack()
        self.addCleanup(guard.close)
        for module, key in [(B, k) for k in ("check", "planes", "layers", "positions", "blocks", "wall")] + [
                (r.R, "invoke"), (r.R, "manifest")]:
            guard.enter_context(patch.object(module, key, side_effect=AssertionError("no execution")))

    def test_pins(self):
        pins = r.sources()
        self.assertEqual(pins["evidence/drift30_plan.json"], r.PLAN_PIN)
        self.assertEqual(pins["evidence/harbor28_record.json"], r.RECORD)
        self.assertEqual(pins["evidence/harbor28_score.json"], r.SCORE)
        self.assertEqual(r.names_only(NAMES)[:-1], r.history.PRIOR)
        for bad in (NAMES[1:], NAMES[:-1], NAMES+["extra"], NAMES[::-1], [*r.CONTROL, "V3"]):
            with self.assertRaises(ValueError):
                r.names_only(bad)
        old = [dict(name=k) for k in r.CONTROL]
        new = dict(name=NAMES[-1], source_sha256="0"*64, spv_sha256=dict.fromkeys(r.R.PAIR, "a"*64))
        with patch.object(r, "fixed", return_value=old):
            self.assertEqual(r.validate_methods([*old, new])[-1], new)
            for rows in ([*old, dict(new, spv_sha256={})], [dict(old[0], changed=True), *old[1:], new]):
                with self.assertRaises(ValueError):
                    r.validate_methods(rows)

    def test_private_scope(self):
        rt = r._runtime(Path.cwd(), {})
        self.assertEqual(rt.build.__globals__["P"].LENGTH, 24)
        self.assertIs(rt.build.__globals__["P"].harness, B.harness)
        self.assertIs(rt.build.__globals__["checked_manifest"], r.checked_manifest)
        self.assertIs(rt.build.__code__, r.R.prepare.__code__)
        self.assertIs(rt.inspect.__globals__["checked_manifest"], r.checked_manifest)
        self.assertIs(rt.collect.__globals__["alignment"], r.alignment)
        self.assertIs(rt.collect.__globals__["analyse"], r.analyse)
        self.assertIs(rt.collect.__globals__["check_rows"], r.check_rows)
        self.assertIs(rt.files.__globals__["validate_log"], r.validate_log)
        self.assertIs(rt.capture.__globals__["inspect"], rt.inspect)
        self.assertIs(rt.verify_capture.__globals__["files"], rt.files)
        self.assertIs(r.collect.__globals__["twin_rows"], r.twin_rows)
        self.assertIs(r.analyse.__globals__["_pool"].__globals__["P"], B)
        self.assertEqual(r.H.B.LENGTH, 28)
        self.assertEqual(r.S.P.LENGTH, 12)

    def test_inputs(self):
        spec = fake_spec()
        r.check_input(spec, "fake")
        for key in ("centers", "manifest_sha256", "frames_per_method", "frames", "plan_sha256"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                r.check_input(dict(spec, **{key: None}), "fake")
        wrong = deepcopy(spec)
        for mode in B.SURFACES:
            wrong["cases"][mode+"/early"]["guide_support"][9] = 5
        with self.assertRaisesRegex(ValueError, "guide support"):
            r.check_input(wrong, "fake")
        wrong = deepcopy(spec)
        wrong["cases"]["missing/late"]["plane_sha256"]["event"]["rgb_depth"] = "new"
        with self.assertRaisesRegex(ValueError, "guide twins"):
            r.check_input(wrong, "fake")

    def test_log(self):
        text, spec = log(), fake_spec()
        r.validate_log(text, "mock", NAMES, spec)
        for wrong in ("1918062", "3456 frames", "6 scenes", "RROW ", "AAGE ", " V3 ", " exact "):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                r.validate_log(text.replace(wrong, " 0 ", 1), "mock", NAMES, spec)

    def test_metrics(self):
        xy = np.array([(x+75, y+20, 18) for y in range(5) for x in range(5)], "<i4")
        base = np.zeros((2, 6, 25, 3), np.uint8)
        b = base.copy()
        b[0, 5, 12, 0] = 2
        rec = r.analyse(xy, {"V3": base, "artificial": b})
        self.assertEqual(rec["patches"], 1)
        hit = rec["contrasts"]["V3/artificial"]["worst_step"]
        self.assertEqual([hit[k]["frame"] for k in ("pixel", "patch", "frame")], [23]*3)
        self.assertEqual(rec["jumps"]["artificial"]["scene"]["colour"]["new"], [0, 0, 0, 0, 1])
        with self.assertRaises(ValueError):
            r.geometry(xy+[0, 0, 1])
        lines = {("V3", "RROW"): [75]+[0]*8+[1]+[0]*10, ("V3", "AAGE"): [0]*6,
                 ("V3", "AROW"): [0, 0, 25]+[0]*11+[1918062]+[0]*5}
        data = {"V3": base}
        zero = r.analyse(xy, data)
        r.check_rows(lines, zero, data)
        lines["V3", "AAGE"][0] = 1.e-10
        with self.assertRaises(ValueError):
            r.check_rows(lines, zero, data)

    def test_twins_and_stop(self):
        spec, twins = twin_fixture()
        self.assertEqual(tuple(twins), ("spill", "missing"))
        for row, pair in r.paired_rows(twins):
            self.assertEqual(pair, (row["left"], row["right"]))
            r.verify_phases(row, ["V3", "artificial"], spec["cases"][row["left"]])
        hit = twins["spill"][0]
        self.assertEqual(hit["unmatched_bare"], ["artificial"])
        z = hit["windows"]["artificial"]["residual"]
        self.assertEqual(z["moving"]["changed"], 0)
        self.assertEqual(z["stop"]["mae_units"], 30)
        self.assertEqual(z["stop"]["moving"], 900)
        self.assertEqual(z["after"]["moving"], 900)
        self.assertEqual(z["post"]["moving"], 1800)
        self.assertEqual(z["post"]["chroma"], 900)
        self.assertEqual(z["post"]["n"], 17)
        self.assertEqual(z["post"]["transitions"], 15)
        hit = twins["missing"][1]
        self.assertFalse(hit["unmatched_bare"])
        self.assertEqual(hit["scores"]["artificial"]["residual"]["peak"], 3)
        self.assertEqual(hit["windows"]["artificial"]["event"]["after"]["squared"], 9)

    def test_full_schema_on_zeros(self):
        # No source directory, manifest file, host, scene or readback.
        spec = fake_spec()
        old = [dict(name=k) for k in r.CONTROL]
        methods = old+[dict(name=NAMES[-1], source_sha256="a"*64, spv_sha256=dict.fromkeys(r.R.PAIR, "b"*64))]
        spec["manifest_sha256"] = r.json_pin(methods)
        n = 1800
        zero = np.zeros((2, 6, n, 3), np.uint8)
        total = r.S.totals(r.S.fields(zero))
        def mapped(value):
            return dict.fromkeys(NAMES, value)
        digest = mapped(r.S.digest(zero))
        step = dict(new=[0]*5)
        record = dict(n=n, sha=digest, patches=1, scores=mapped(dict(all=total)),
                      means=mapped(r.S.means(total, n)), peaks=mapped({}), regressions=mapped({}),
                      jumps=mapped(dict(scene=dict(step=step, colour=step))),
                      small_steps=mapped(dict(step_any=[0]*5, colour_any=[0]*5)),
                      host_rows=mapped(dict(AROW=[0]*14+[B.QUIET])),
                      contrasts={a+"/"+b: {} for j, b in enumerate(NAMES) for a in NAMES[:j]})
        cases = dict.fromkeys(B.CASES, digest)
        files = dict.fromkeys(r.NETS, dict(cases=cases))
        twins = {}
        for mode, pairs in B.TWINS.items():
            twins[mode] = []
            for left, right in pairs:
                last = B.LAST_MOVING[B.parts(left)[1]]
                t = np.repeat(np.arange(1, 19), 100)+np.arange(6)[:, None]
                scores, windows = r.twins(zero, zero, r.periods(t, last))
                twins[mode].append(dict(left=left, right=right, n=n, scores=mapped(scores),
                    windows=mapped(windows), first_stopped=last+1, unmatched_bare=[]))
        inp = r.json_pin(spec)
        doc = dict(sources={}, names=NAMES, methods=methods, manifest_sha256=spec["manifest_sha256"],
                   prepared_sha256="p", record_sha256="r", input_sha256=inp, plan_sha256=r.PLAN_PIN,
                   records={net+"/"+case: record for net in r.NETS for case in B.CASES},
                   frames=6912, strength=3., files=files, twins=dict.fromkeys(r.NETS, twins))
        schema = r.bind(r._base_verify, sources=lambda: {})
        with patch.object(r, "_base_verify", schema), patch.object(r, "fixed", return_value=old):
            self.assertTrue(r.verify(doc, spec, "p", "r", inp))
            for wrong in (dict(doc, frames=6911), dict(doc, manifest_sha256="other"), dict(doc, strength=2.),
                          dict(doc, records=dict(list(doc["records"].items())[:-1]))):
                with self.assertRaises(ValueError):
                    r.verify(wrong, spec, "p", "r", inp)
            twins["missing"][0]["scores"]["V3"]["event"]["changed"] = [0]*5
            with self.assertRaisesRegex(ValueError, "twin ranges"):
                r.verify(doc, spec, "p", "r", inp)

    def test_twin_tampering(self):
        spec, twins = twin_fixture()
        row = twins["spill"][0]
        info = spec["cases"][row["left"]]
        for key in ("n", "changed", "peak", "moving", "mae_units", "squared", "chroma", "transitions"):
            wrong = deepcopy(row)
            wrong["windows"]["artificial"]["residual"]["post"][key] += 1
            with self.subTest(key=key), self.assertRaises(ValueError):
                r.verify_phases(wrong, ["V3", "artificial"], info)
        with self.assertRaisesRegex(ValueError, "control flag"):
            r.verify_phases(dict(row, unmatched_bare=[]), ["V3", "artificial"], info)


if __name__ == "__main__":
    unittest.main()
