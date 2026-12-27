"""Synthetic traces only. No rendering, device, capture or model imports."""
import ast
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest

import numpy as np

D = Path(__file__).resolve().parent
S = SimpleNamespace(**runpy.run_path(str(D/"phaseveilscore.py")))


def original(module, names, **kwargs):
    """Read only the named standalone arithmetic functions, without capture-module imports."""
    path = D/(module+".py")
    body = [node for node in ast.parse(path.read_text()).body
            if isinstance(node, ast.FunctionDef) and node.name in names]
    if {node.name for node in body} != set(names):
        raise RuntimeError("legacy metrics not found")
    scope = dict(np=np, **kwargs)
    exec(compile(ast.Module(body=body, type_ignores=[]), str(path), "exec"), scope)
    return SimpleNamespace(**scope)


def toy(size=7):
    xyz = np.array([(x+5, y+5, 1) for y in range(size) for x in range(size)], np.int32)
    pixels = np.full((2, 6, len(xyz), 3), 100, np.uint8)
    return xyz, pixels


class PhaseveilScore(unittest.TestCase):
    def test_legacy_metrics_and_extremes(self):
        g = original("gladesurface", ("errors", "means", "worst"))
        sp = original("stillpair", ("fields", "reduce_metrics"), g=g)
        cs = original("centerstats", ("edge_values", "neighbours"))
        xyz, a = toy(11)
        xyz[xyz[:, 0] >= 10, 2] = 3
        rng = np.random.default_rng(182)
        data = {k: rng.integers(0, 256, size=a.shape, dtype=np.uint8) for k in ("V3", "probe", "other")}
        rec = S.analyse(xyz, data)
        self.assertEqual(rec, json.loads(json.dumps(rec, allow_nan=False)))
        self.assertEqual(rec["patches"], 21)
        for k, pair in data.items():
            ref, f = sp.fields(pair), S.fields(pair)
            for key in ref:
                np.testing.assert_array_equal(ref[key], f[key])
            score = sp.reduce_metrics(ref, {})
            self.assertEqual(score["all"], rec["scores"][k]["all"])
            self.assertEqual(score["peak"], rec["scores"][k]["peak"])
            self.assertEqual(score["peak"], rec["peaks"][k]["channel"]["peak"])
            self.assertEqual(g.means(score["all"], len(xyz)), rec["means"][k])
            for axis in ("x", "y"):
                i, j = cs.neighbours(xyz, axis)
                e = rec["edges"][axis]
                self.assertEqual(e["pairs"], len(i))
                for m, vals in cs.edge_values(pair, i, j).items():
                    self.assertEqual(vals.sum(1).tolist(), e["stats"][k][m])
        for tag, result in rec["contrasts"].items():
            u, v = (sp.fields(data[name]) for name in tag.split("/"))
            for k, label in S.WORST.items():
                diff = v[k]-u[k]
                for size, peak in g.worst(diff, xyz).items():
                    actual = result[label][size]
                    self.assertEqual(peak, {field: actual[field] for field in peak})
                self.assertEqual(result[k]["total"], diff.sum())

    def test_trajectory(self):
        paths = np.array([[6, 0, 0, 0, 0, 0], [0, 0, 0, 2, 2, 4], [3, 1, 1, -2, -1, 0],
                          [4, 0, 0, -3, 0, 2], [-6, -5, -4, -4, -2, -1], [255, -255]*3], np.int32)
        r = [S.trajectory(v.reshape(6, 1, 1)) for v in paths]
        self.assertEqual((r[0]["fade"], r[0]["monotone"], r[0]["reborn"]), (6, 1, 0))
        self.assertEqual((r[1]["late"], r[1]["grow"], r[1]["turns"]), (1, 4, 0))
        self.assertEqual((r[2]["tv"], r[2]["cross"], r[2]["back"]), (7, 1, 2))
        self.assertEqual((r[3]["reborn"], r[3]["reborn2"], r[3]["flips"]), (1, 1, 1))
        self.assertEqual((r[4]["fade"], r[4]["away"], r[4]["monotone"]), (5, 0, 1))
        self.assertEqual((r[5]["tv"], r[5]["cross"], r[5]["back"]), (2550, 1275, 1020))

    def test_jumps_include_opponent_only(self):
        xyz, blank = toy()
        a = blank.copy()
        a[0, 1:, 0] = [101, 99, 101]
        a[:, 3:, 1] = [100, 103, 104]
        a[0, 3:, 2] = [103, 103, 103]
        j = S.jumps(xyz, {"V3": blank, "probe": a})["probe"]
        self.assertEqual(j["paired"]["step"]["new"], [0, 0, 1, 0, 0])
        self.assertEqual(j["paired"]["colour"]["new"], [1, 0, 0, 0, 0])
        self.assertEqual(j["control"]["colour"]["new"], [0, 0, 1, 0, 0])
        self.assertEqual(j["scene"]["colour"]["new"], [1, 0, 1, 0, 0])
        self.assertEqual(j["new_area"], [0, 0, 0, 1, 1, 1])
        self.assertEqual(j["paired"]["colour"]["worst"], dict(x=5, y=5, age=2, frame=2, peak=2))
        self.assertEqual(S.jumps(xyz, {"V3": a, "probe": a})["probe"]["paired"]["colour"]["new"], [0]*5)

    def test_halo_and_edges(self):
        xyz, blank = toy()
        a = blank.copy()
        a[0, 0, 24] = 101
        a[0, 1, 24] = 102
        a[:, 2, 23] = 102
        a[0, 2, 24] = 102
        r = S.spatial(S.geometry(xyz), {"V3": blank, "probe": a})
        self.assertEqual(r["halo"]["patches"], 25)
        halo = r["halo"]["stats"]["probe"]
        self.assertEqual(halo["added"], [0, 1, 0, 0, 0, 0])
        self.assertEqual(halo["worst_added"], dict(x=8, y=8, age=2, frame=2, peak=20000))
        for values in r["edges"].values():
            self.assertEqual(values["pairs"], 42)
            self.assertEqual(values["stats"]["probe"]["added"][:2], [2, 2])

    def test_frame_weight_and_timing(self):
        xyz, blank = toy(5)
        xyz[-1, 2] = 3
        a = blank.copy()
        a[0, 0, :-1, 1] = 102
        a[0, -1, -1, 1] = 103
        r = S.analyse(xyz, {"V3": blank, "probe": a})
        hit = r["contrasts"]["V3/probe"]
        self.assertIsNone(hit["worst"]["patch"])
        self.assertEqual(hit["worst"]["frame"], dict(frame=8, count=1, mean=3., delta=3,
                                                     scores={"V3": 0, "probe": 3}))
        self.assertEqual(hit["worst_step"]["pixel"]["age"], 6)
        self.assertEqual(hit["worst_step"]["frame"]["frame"], 8)
        self.assertEqual(r["spots"]["9/9"]["signed"]["probe"][-1], [0, 3, 0])
        self.assertEqual(hit["movement"]["total"], 105)

    def test_zero_log_and_corruption(self):
        xyz, a = toy(5)
        rec = S.analyse(xyz, {"V3": a})
        ar = [0]*20
        ar[2], ar[14] = 25, 11*206*49*3
        rr = [0]*20
        rr[0], rr[9] = 75, 1
        rows = {("V3", "AAGE"): [0]*6, ("V3", "RROW"): rr, ("V3", "AROW"): ar}
        S.check_rows(rows, rec, {"V3": a})
        for k, pos in (("AAGE", 2), ("RROW", 9), ("AROW", 15), ("AROW", 19)):
            bad = {name: list(v) for name, v in rows.items()}
            bad["V3", k][pos] = .001
            with self.assertRaises(ValueError):
                S.check_rows(bad, rec, {"V3": a})

    def test_signed_nonzero_log(self):
        xyz, blank = toy(5)
        pair = blank.copy()
        pair[0, :, 0, 0] = [104, 100, 100, 97, 100, 102]
        pixels = {"V3": blank, "probe": pair}
        rec = S.analyse(xyz, pixels)
        p, d = 75, 375
        ar = [3, 0, 25, 4/p, 4/(3*p), 9/450, 5/(3*p), (29/450)**.5, 4, 3, 2/150, (38/d)**.5,
              0, 0, 11*206*49*3, (29/300)**.5, 9/450, 0, 9/450, 4/p]
        rr = [p, 4/p, 2/p, 7/d, 5/d, 0, 5/d, 12/d, 5/d, 74/p, 1/p, 1/p, 1/p, 0, 1/p, 0, 0, 3/p, 0, 2/p]
        rec["scores"].pop("V3")
        S.check_rows({("probe", "AAGE"): [4/p, 0, 0, 3/p, 0, 2/p],
                      ("probe", "RROW"): rr, ("probe", "AROW"): ar}, rec, pixels)

    def test_alignment_failures(self):
        xyz, a = toy()
        with self.assertRaises(ValueError):
            S.geometry(xyz[::-1])
        with self.assertRaises(ValueError):
            S.analyse(xyz, {"V3": a[:, :, :-1]})
        with self.assertRaises(ValueError):
            S.analyse(xyz, {"probe": a})
        with self.assertRaises(ValueError):
            S.fields(a.astype(np.int32))
        c = S.P.CASES[0]
        spec = S.R.read(S.P.RECORD)["cases"][c]
        S.alignment(c, spec)
        for key in ("layers_sha256", "address_sha256", "masks_sha256"):
            with self.assertRaises(ValueError):
                S.alignment(c, dict(spec, **{key: "0"*64}))


if __name__ == "__main__":
    unittest.main()
