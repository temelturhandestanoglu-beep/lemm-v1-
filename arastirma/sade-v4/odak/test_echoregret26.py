import unittest
import numpy as np
import echoregret26 as e


class EchoRegret(unittest.TestCase):
    def test_first_return_and_slot(self):
        d = np.array([[0, -1, 2], [1, 0, 0], [0, 0, 1], [0, 2, 1], [-2, 0, 0]])
        self.assertEqual(e.first_turn(d).tolist(), [4, 3, -1])
        self.assertEqual(e.timing(d != 0, np.array([1, 2, 3])), [[1, 0, 0, 1, 0], [1, 1, 1, 1, 1]])

    def test_chroma_is_not_rgb_stability(self):
        base = np.array([[0, 0, 0], [3, 3, 3], [0, 1, 0], [0, 0, 0]], np.int32)
        trial = np.array([[1, -1, 0], [2, 0, 1], [2, -1, 0], [2, 2, 3]], np.int32)
        a = e.jumps(trial, base)
        self.assertEqual(a["over"].tolist(), [True, True, False, False])
        self.assertEqual(a["rgb_stationary"].tolist(), [True, False, False, False])
        self.assertEqual(a["rgb_one"].tolist(), [True, False, False, False])

    def test_same_delta_does_not_mean_equal_endpoints(self):
        z = np.zeros((4, 1, 3), int)
        y = z.copy()
        y[:2, 0, 0] = 2
        self.assertEqual(e.same_pair(z, y).ravel().tolist(), [False, False, True])

    def test_replay(self):
        d = e.R.read(e.OUT)
        self.assertEqual(d["evidence"], e.PINS)
        for name, h in d["sources"].items():
            e.R.verify(e.D/name, h)
        data = d["cases"]
        self.assertEqual(len(data), 20)
        r = data["base/strand/brake"]["sites"]["movement"]["patch"]
        self.assertEqual(tuple(r[k] for k in e.POINT), (134, 119, 6, 2, 10045))
        self.assertEqual((r["vs_v3"], r["vs_witness"]), (6, -10039))
        self.assertEqual(sum(q["methods"]["echo"]["over"] for q in data.values()), 6985)
        for q in data.values():
            echo = q["methods"]["echo"]
            for k, a in q["methods"].items():
                self.assertEqual(sum(map(sum, a["at"])), a["turns"])
                self.assertEqual(sum(map(sum, a["age"])), a["over"])
                if k == "echo":
                    continue
                b = q["versus"][k]
                self.assertEqual(a["turns"]+b["new_turns"]-b["removed_turns"], echo["turns"])
                self.assertEqual(a["over"]+sum(map(sum, b["added"]))-sum(map(sum, b["removed"])), echo["over"])
            if "inlay" in q:
                self.assertEqual(sum(sum(map(sum, v)) for v in q["inlay"]["groups"].values()), echo["over"])


if __name__ == "__main__":
    unittest.main()
