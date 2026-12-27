"""Yalnız sentetik işaretli izler. İlk Harbor puanını ve ham arşivini açmaz."""
from copy import deepcopy
from unittest.mock import patch
import unittest

import numpy as np
import harborread29 as m


def synthetic(width, pulse):
    n = width*5
    xyz = np.array([(x+70, y+50, 22) for y in range(5) for x in range(width)], "<i4")
    pix = {k: np.zeros((2, 6, n, 3), np.uint8) for k in m.SHOW}
    for k, red in (("V3", 3), ("rivet", 3), ("tenon", 4)):
        pix[k][0, :, :, 0] = red
    if pulse:
        pix["shuttle"][0, 5, 12] = (2, 8, 0)
    rec = m.h.F.H.analyse(xyz, pix)
    rec["small_steps"] = m.h.L.T.small_steps(pix, rec["jumps"])
    return rec


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        small, big = synthetic(5, True), synthetic(7, False)
        cls.records = {tag: small if tag.endswith("fps24") else big for tag in m.TAGS}
        cls.spec = dict(cases={tag.split("/", 1)[1]: dict(n=rec["n"], starts=[0]*21+[rec["n"]])
                                for tag, rec in cls.records.items()})
        cls.data = m.summary(cls.records, cls.spec)

    def test_pooled(self):
        result = self.data
        self.assertEqual((result["conditions"], result["n"]), (8, 240))
        totals = result["totals"]
        self.assertEqual(totals["V3"]["means"]["mae"], 1)
        shuttle = totals["shuttle"]
        self.assertEqual(shuttle["means"], dict(mae=40/(18*240), temporal=(272/(15*240))**.5,
                                                chroma=(400/(12*240))**.5))
        self.assertEqual(shuttle["new"], dict(scene_colour=4, halo=4))
        self.assertEqual(shuttle["losses"], 4)
        self.assertEqual(shuttle["versus_V3"]["temporal"], dict(wins=0, ties=4, losses=4))
        self.assertEqual(totals["tenon"]["losses"], 8)
        self.assertEqual(totals["rivet"]["losses"], 0)
        self.assertEqual(totals["filament"]["losses"], 0)
        for tag, r in result["records"].items():
            self.assertEqual(r["values"]["shuttle"]["higher"], ["temporal"] if tag.endswith("fps24") else [])

    def test_positions(self):
        peak = self.data["worst"]["V3/shuttle"]["worst_step"]
        for label in ("pixel", "patch"):
            loc = peak[label]
            self.assertEqual((loc["x"], loc["y"], loc["frame"], loc["age"]), (72, 52, 27, 6))
            self.assertEqual(loc["screen_x"], 70)
            self.assertEqual(loc["tag"], m.TAGS[0])
            self.assertEqual(loc["delta"], 68)
        self.assertEqual(peak["frame"]["mean"], 68/25)
        self.assertEqual(self.data["worst"]["V3/filament"]["worst"]["pixel"]["delta"], -3)
        self.assertEqual(self.data["worst"]["shuttle"]["worst_chroma"]["patch"]["delta"], 100)

    def test_frame_ranking(self):
        def entry(total, n):
            return {"worst": {"hit": {"marker": {
                key: dict(delta=total, count=n) if key == "frame" else dict(delta=total) for key in m.SIZES}}}}
        data = {m.TAGS[0]: entry(100, 25), m.TAGS[1]: entry(120, 35), m.TAGS[2]: entry(200, 50)}
        best = m.worst(data)["hit"]["marker"]
        self.assertEqual(best["frame"]["delta"], 100)
        self.assertEqual(best["pixel"]["delta"], 200)

    def test_tampering(self):
        with self.assertRaisesRegex(ValueError, "eight Harbor"):
            m.summary(dict(list(self.records.items())[:-1]), self.spec)
        for path in (("means", "rivet", "mae"), ("regressions", "shuttle", "new", "halo"),
                     ("regressions", "shuttle", "new", "scene_colour"),
                     ("contrasts", "V3/shuttle", "worst_step", "pixel", "delta"),
                     ("contrasts", "V3/shuttle", "worst_step", "patch", "age"),
                     ("contrasts", "V3/shuttle", "worst_step", "frame", "mean"),
                     ("peaks", "shuttle", "worst", "frame", "count")):
            row = deepcopy(self.records[m.TAGS[0]])
            value = row
            for k in path[:-1]:
                value = value[k]
            value[path[-1]] += 1
            with self.subTest(path=path), self.assertRaises(ValueError):
                m.summary({**self.records, m.TAGS[0]: row}, self.spec)

    def test_external_sha(self):
        with patch.object(m, "sha", return_value="1"*64), patch.object(m, "read") as reader:
            with self.assertRaisesRegex(ValueError, "score SHA"):
                m.report(score_sha="2"*64)
            reader.assert_not_called()
        with patch.object(m, "sha", return_value="1"*64), patch.object(m, "read",
                side_effect=[dict(files={}), {}]), patch.object(m.h.R, "verify"):
            with self.assertRaisesRegex(ValueError, "record SHA"):
                m.report(record_sha="2"*64)


if __name__ == "__main__":
    unittest.main()
