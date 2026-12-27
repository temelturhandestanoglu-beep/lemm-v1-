"""Sadece küçük yapay diziler ve bellekteki kayıtlar. Tam sahne ya da gerçek puan açılmaz."""
from hashlib import sha256
import json
import unittest
from unittest.mock import patch, Mock

import numpy as np
import cutread35 as R

S = R.S


class Reader(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def tiny():
            return {k: np.zeros((S.B.offset(k)+128, 16, 17, 3), np.uint8) for k in S.B.ARMS}
        v3, a, g = tiny(), tiny(), tiny()
        v3["b"][32, 5, 5] = [2, 0, 0]
        a["b"][32, 5, 5] = [7, 1, 0]
        a["b"][32+16:32+32, 6, 6, 1] = 5
        a["a"][0, 6, 6] = 200
        a["repeat_a"][:] = a["a"]
        a["join"][32, 5, 5, 2] = 10
        a["b"][32+96:, 5, 5] = [0, 3, 0]
        a["b"][[32+96, 32+100, 32+127], 5, 6] = [0, 0, 3]
        a["b"][[32+94, 32+96], 5, 7] = [0, 0, 3]
        cls.size = (7, 6)
        with patch.object(S.B, "planes", side_effect=AssertionError("tam sahne yasak")):
            cls.v = S.compare_method(v3, v3, g)
            cls.a = S.compare_method(a, v3, g)

    def test_summary(self):
        data = R.method(self.a, self.v, self.size)
        self.assertIsNone(data["b_a"]["0-0"]["temporal"])
        self.assertEqual(data["b_a"]["0-0"]["mae"], 8/126)
        self.assertEqual(data["minus_V3"]["0-0"]["mae"], 8/126-2/126)
        self.assertEqual(data["worst"]["trail"]["delta"]["pixel"]["value"], 6)
        self.assertEqual(data["worst"]["trail"]["peak"]["patch"]["value"], 9)
        self.assertEqual(data["worst"]["trail"]["peak"]["frame"]["frame"], 96)
        self.assertEqual(data["arms"]["b"]["new_colour"]["common"]["entry"]["added"], 3)
        self.assertEqual(data["decay"]["returns_in_stop"], 1)
        self.assertEqual(data["decay"]["returns_including_travel"], 3)
        self.assertEqual(data["decay"]["return_events"], 4)
        self.assertEqual(data["decay"]["never_extinguished"], 1)
        self.assertEqual(data["decay"]["j127"], 2)
        self.assertEqual(data["arms"]["a"]["effect"]["prefix"]["max_channel"], 200)
        self.assertNotIn("prefix", data["arms"]["cold"]["effect"])
        cycles = data["arms"]["b"]["cycles"]
        self.assertGreater(cycles["previous"]["rms_by_cycle"][1], cycles["first"]["rms_by_cycle"][1])
        self.assertEqual(cycles["previous"]["rms_by_cycle"][-2], 0)
        self.assertEqual(R.method(self.v, self.v, self.size)["decay"]["last"], 0)

    def test_peak_and_period(self):
        d, v = self.a["pairs"]["b-a"], self.v["pairs"]["b-a"]
        for section, key, wrong in ((d["periods"]["all"], "rms", -1),
                                    (d["worst"]["step"]["delta"]["frame"], "frame", 999),
                                    (d, "area", 1), (d, "signed_sha256", "tampered")):
            with patch.dict(section, {key: wrong}), self.assertRaises(ValueError):
                R.series(d, v, self.size, 128)
        d["local"]["colour"]["peak"][0][4] = 5
        try:
            with self.assertRaises(ValueError):
                R.series(d, v, self.size, 128)
        finally:
            d["local"]["colour"]["peak"][0][4] = 7

    def test_bad_mask(self):
        d = self.a["pairs"]["b-a"]
        with patch.dict(d["decay"]["returns_in_stop"], n=2), self.assertRaises(ValueError):
            R.decay(d)
        with patch.dict(d["decay"], stop_last=125), self.assertRaises(ValueError):
            R.decay(d)

    def test_bad_colour_and_cycle(self):
        x = self.a["new_colour"]["b"]["common"]
        with patch.dict(x["periods"]["all"], added=1_000_000), self.assertRaises(ValueError):
            R.jumps(x, self.v["new_colour"]["b"]["common"], 42, 128, False)
        z = self.a["cycles"]["a"]["first"]
        with patch.dict(z["phases"][0], mae=-1), self.assertRaises(ValueError):
            R.series(z, self.v["cycles"]["a"]["first"], self.size, 80)
        with patch.dict(self.a["repeat_a"], changed=1), self.assertRaises(ValueError):
            R.method(self.a, self.v, self.size)

    def test_signed_consistency(self):
        # İki geçerli kolu yer değiştirmek tek tek ölçüleri değiştirmez, oyun eşliğini bozar.
        d = self.a["pairs"]
        with patch.dict(d, {"a-cold": d["join-a"]}), self.assertRaisesRegex(ValueError, "kol işareti"):
            R.method(self.a, self.v, self.size)

    def test_document(self):
        fake = Mock()
        fake.name = "test"
        fake.read_bytes.return_value = b'{"input":1}'
        sha = sha256(fake.read_bytes.return_value).hexdigest()
        self.assertEqual(R.load(fake, sha), {"input": 1})
        with self.assertRaises(ValueError):
            R.load(fake, "1"*64)
        names = ["V3", "other"]
        methods = [dict(name=k) for k in names]
        prep = dict(methods=methods, candidate="other", strength=3., version=3,
                    calls=3092, frames=3072, sources=S.sources(), input_sha256=sha)
        files = {n: dict(trace=sha, log=sha, arms={m: dict.fromkeys(S.B.ARMS, sha)
                                                   for m in names}) for n in R.NETS}
        raw = (json.dumps({**prep, "prepared_sha256": sha, "files": files}, indent=2)+"\n").encode()
        doc = dict(names=names, methods=methods, strength=3., version=3, scope="Cut 33",
                   area=[214, 118], computations_per_method_and_net=dict(frames=768, calls=773),
                   columns=list(S.COLUMNS), peak_columns=list(S.PEAK), V3_columns=list(S.METRICS),
                   frame_mean_columns=["method", "V3", "delta"], sources=S.sources(),
                   candidate="other", inputs_sha256=sha, prepared_sha256=sha, files=files,
                   records={n: dict.fromkeys(names) for n in R.NETS}, record_sha256=sha256(raw).hexdigest())
        R.header(doc, prep, sha)
        for key, value in (("record_sha256", sha), ("strength", 2.), ("names", names[::-1])):
            with patch.dict(doc, {key: value}), self.assertRaises(ValueError):
                R.header(doc, prep, sha)
        files["alt"]["arms"]["other"]["repeat_a"] = "0"*64
        doc["record_sha256"] = R.record_pin(prep, sha, files)
        with self.assertRaisesRegex(ValueError, "A′"):
            R.header(doc, prep, sha)


if __name__ == "__main__":
    unittest.main()
