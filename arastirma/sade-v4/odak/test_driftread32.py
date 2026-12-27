"""Yalnız bellek içi yapay diziler. Drift 31 dosyaları ve sahnesi açılmaz."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
import unittest
from unittest.mock import patch

import numpy as np
import driftread32 as d

r, B = d.r, d.B
NAMES = ["V3", "extra", "shuttle", "pinion"]


def fake():
    starts = (1, 8, 9, 14, 15, 18)
    xyz = np.array([(x+100, y+20+i*10, t) for i, t in enumerate(starts)
                    for y in range(5) for x in range(5)], "<i4")
    t = xyz[:, 2]
    n = len(xyz)
    spec = dict(cases={}, bytes_per_method=36*n*6)
    geometry, records, data, parts = {}, {}, {}, []
    for case in B.CASES:
        mode, path = B.parts(case)
        last = B.LAST_MOVING[path]
        g = dict(during=t+5 <= last, straddle=(t <= last) & (t+5 > last), at_stop=t == last+1, after=t > last+1)
        geometry[case] = xyz, g
        spec["cases"][case] = dict(n=n, starts=np.bincount(t)[1:].tolist(),
                                   groups={k: int(v.sum()) for k, v in g.items()})
        z = data[case] = {k: np.zeros((2, 6, n, 3), np.uint8) for k in NAMES}
        z["V3"][0, :, :, 0] = 2
        z["shuttle"][:] = z["V3"]
        j = np.flatnonzero(t == last)[12]
        if mode == "spill":
            z["pinion"][0, 1, j, 1] = 4
        if mode == "missing":
            z["pinion"][0, 1, j, 1] = 2
            z["pinion"][1, 1, j, 1] = 1
        rec = records[case] = r.analyse(xyz, z, g)
        rec["small_steps"] = r.L.T.small_steps(z, rec["jumps"])
        parts.extend(a.tobytes() for a in z.values())
    raw = b"".join(parts)
    info = dict(trace=sha256(raw).hexdigest(), cases={k: row["sha"] for k, row in records.items()})
    twins = {}
    for mode, pairs in B.TWINS.items():
        twins[mode] = []
        for a, b in pairs:
            last = B.LAST_MOVING[B.parts(a)[1]]
            masks = r.periods(t+np.arange(6)[:, None], last)
            scores, windows = {}, {}
            for m in NAMES:
                scores[m], windows[m] = r.twins(data[a][m], data[b][m], masks)
            twins[mode].append(dict(left=a, right=b, first_stopped=last+1,
                                    unmatched_bare=[m for m in NAMES if scores[m]["bare"]["peak"]],
                                    windows=windows, scores=scores))
    doc = dict(names=NAMES, strength=3., frames=576*len(NAMES), files=dict.fromkeys(r.NETS, info),
               records={net+"/"+k: rec for net in r.NETS for k, rec in records.items()},
               twins=dict.fromkeys(r.NETS, twins))
    return raw, spec, doc, geometry


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw, cls.spec, cls.doc, cls.geom = fake()

    def test_summary_no_traces(self):
        with patch.object(r, "alignment", side_effect=AssertionError("no fixture")), \
                patch.object(Path, "read_bytes", side_effect=AssertionError("no file")):
            result = d.summary(self.doc, self.spec)
        self.assertFalse(result["traces_verified"])
        self.assertEqual(result["overall"]["conditions"], 12)
        self.assertEqual(len(result["records"]), 12)
        z = result["by_mode"]["spill"]["methods"]["pinion"]
        self.assertNotIn("windows", z)
        self.assertEqual(z["losses"], 4)
        self.assertEqual(z["new"], dict(scene_colour=8, halo=4))
        self.assertEqual(z["cohorts"]["straddle"]["n"], 100)
        self.assertEqual(z["means"]["temporal"], (32/(150*15))**.5)
        hit = result["overall"]["worst"]["V3/pinion"]["worst_step"]["patch"]
        self.assertEqual((hit["x"], hit["y"], hit["age"], hit["frame"], hit["screen_x"]), (102, 32, 2, 9, 78))
        first = result["overall"]["worst"]["V3/pinion"]["worst_step"]["frame"]
        self.assertEqual(first["mean"], first["delta"]/first["count"])

    def test_twin_time(self):
        z = d.sensitivity(self.doc["twins"])
        t = z["spill"]["methods"]["pinion"]["residual"]
        self.assertEqual(t["all"]["n"], 4*150*6)
        self.assertEqual(t["all"]["transitions"], 4*150*5)
        self.assertEqual(t["moving"]["changed"], 0)
        self.assertEqual(t["stop"]["moving"], 64)
        self.assertEqual(t["after"]["moving"], 64)
        self.assertEqual(t["post"]["moving"], 128)
        self.assertEqual(t["all"]["moving"], 128)
        self.assertEqual(t["post"]["chroma"], 128)
        missing = z["missing"]["methods"]["pinion"]
        self.assertEqual(missing["bare"]["all"]["peak"], 1)
        self.assertEqual(missing["event"]["all"]["peak"], 2)
        self.assertEqual(missing["residual"]["all"]["peak"], 1)
        self.assertEqual(z["missing"]["pairs"]["base/missing/early"]["unmatched_bare"], ["pinion"])

    def test_trace_summary(self):
        with patch.object(Path, "read_bytes", return_value=self.raw) as calls, \
                patch.object(r, "alignment", side_effect=lambda case, _: self.geom[case]):
            result = d.summary(self.doc, self.spec, Path("invented"), brief=True)
        self.assertEqual(calls.call_count, 2)
        self.assertTrue(result["traces_verified"])
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        self.assertNotIn("records", result)
        m = result["by_mode"]["spill"]["methods"]["pinion"]
        v = m["windows"]
        self.assertEqual(v["moving"]["moving"], 0)
        self.assertEqual(v["all"]["moving"], m["sums"]["temporal"])
        self.assertEqual(v["post"]["moving"], 128)
        self.assertEqual(v["stop"]["scene_colour"], 4)
        self.assertEqual(v["after"]["scene_colour"], 4)
        self.assertEqual(v["post"]["halo"], 4)
        self.assertEqual(v["all"]["means"]["chroma"], m["means"]["chroma"])

    def test_trace_identity(self):
        info = self.doc["files"]["base"]
        bad = self.raw[:-1]+bytes([self.raw[-1] ^ 1])
        with self.assertRaisesRegex(ValueError, "trace SHA"):
            list(d.read_blocks(bad, info, self.spec, NAMES))
        with self.assertRaisesRegex(ValueError, "trace block"):
            list(d.read_blocks(bad, dict(info, trace=sha256(bad).hexdigest()), self.spec, NAMES))
        with self.assertRaisesRegex(ValueError, "length"):
            list(d.read_blocks(bad[:-1], dict(info, trace=sha256(bad[:-1]).hexdigest()), self.spec, NAMES))

    def test_tampering(self):
        doc = deepcopy(self.doc)
        doc["records"]["base/exact/early"]["groups"]["during"]["sums"]["pinion"]["absolute"][0] += 1
        with self.assertRaisesRegex(ValueError, "age partition"):
            d.summary(doc, self.spec)
        doc = deepcopy(self.doc)
        doc["twins"]["base"]["spill"][0]["windows"]["pinion"]["event"]["post"]["changed"] += 1
        with self.assertRaisesRegex(ValueError, "post = stop"):
            d.sensitivity(doc["twins"])

    def test_raw_energy(self):
        doc = deepcopy(self.doc)
        doc["records"]["base/exact/early"]["scores"]["V3"]["all"]["movement"][0] += 1
        with patch.object(r, "alignment", side_effect=lambda case, _: self.geom[case]):
            with self.assertRaisesRegex(ValueError, "raw score mismatch"):
                d.trace_network(self.raw, "base", doc, self.spec)
        doc = deepcopy(self.doc)
        doc["twins"]["base"]["missing"][1]["windows"]["pinion"]["residual"]["post"]["moving"] += 1
        with patch.object(r, "alignment", side_effect=lambda case, _: self.geom[case]):
            with self.assertRaisesRegex(ValueError, "trace twin mismatch"):
                d.trace_network(self.raw, "base", doc, self.spec)

    def test_file_chain(self):
        methods = [dict(name=k, source_sha256=k, spv_sha256={"a.spv": k}) for k in d.NAMES]
        pins = dict(prepared="prepared", record="record", input="input", score="score", methods="list")
        generated = {"input.json": "input", "manifest.json": "list", "surface.cpp": "cpp"}
        for label in d.NAMES:
            for key in ("v.comp", "a.spv"):
                generated[f"methods/{label}/{key}"] = label
        prep = dict(host="host", sources={}, manifest_sha256="list", methods=methods, generated=generated)
        cap = dict(**prep, prepared_sha256="prepared", files={"plain": 1})
        doc = {**cap, "names": list(d.NAMES)}
        spec = dict(sha256={"host": "cpp"})
        files = dict(prepared=prep, record=cap, methods=methods, score=doc, input=spec)
        with patch.object(r, "json_pin", return_value=r.history.BASE["manifest"]), patch.object(r, "verify") as f:
            self.assertEqual(d.checked(files, pins), (doc, spec))
            f.assert_called_once_with(doc, spec, "prepared", "record", "input")
            with self.assertRaisesRegex(ValueError, "capture identity"):
                d.checked(dict(files, record={}), pins)
            generated["methods/pinion/a.spv"] = "other"
            with self.assertRaisesRegex(ValueError, "method identity"):
                d.checked(files, pins)

    def test_input_hashes(self):
        with patch.object(Path, "read_bytes", return_value=b"{}"):
            with self.assertRaisesRegex(ValueError, "record SHA"):
                d.load("a"*64, "a"*64)
            with self.assertRaisesRegex(ValueError, "score SHA"):
                d.load(sha256(b"{}").hexdigest(), "a"*64)


if __name__ == "__main__":
    unittest.main()
