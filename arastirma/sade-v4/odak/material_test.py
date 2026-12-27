"""Yapay örneklerle ölçü denetimi ve arşivin yeniden özetlenmesi."""
import json
import unittest
import material as m

np = m.np


def field(colour):
    return np.full((1, 7, 7, 3), colour, dtype=float) / 255.


def score(image, target, ref=None):
    t = m.features(target, True)
    return m.distance(m.features(image), t, m.features(ref) if ref is not None else t)


class Measurement(unittest.TestCase):
    def test_exact(self):
        x = field([110, 84, 75])
        x[:, 3, 3, :] += .05
        result = score(x, x)
        for k in m.LOSSES:
            self.assertEqual(result[k], [0.], k)
        self.assertEqual(result["eligible"], [9])

    def test_local_windows(self):
        x = np.random.default_rng(1).random((3, 8, 9, 3))
        result = m.features(x, True)
        y = (x @ m.stills.axis.L)*255.
        windows = np.lib.stride_tricks.sliding_window_view(y, (5, 5), axis=(1, 2))
        for k, op in (("light", np.mean), ("contrast", np.std), ("low", np.min), ("high", np.max)):
            np.testing.assert_allclose(result[k], op(windows, axis=(-2, -1)), rtol=0., atol=1.e-10)
        self.assertEqual(result["detail"].shape, (3, 4, 5))

    def test_offset(self):
        x = field(90.)
        result = score(field(94.), x)
        for k in ("rgb", "light", "light_bias", "range", "peak"):
            self.assertAlmostEqual(result[k][0], 4., msg=k)
        for k in ("contrast", "detail"):
            self.assertAlmostEqual(result[k][0], 0., msg=k)
        self.assertEqual(result["above"], [9])
        self.assertEqual(result["introduced"], [9])
        self.assertEqual(score(x, x, field(94.))["removed"], [9])
        self.assertEqual(score(field(89.), x)["below"], [0])
        self.assertEqual(score(field(88.), x)["below"], [9])

    def test_texture_loss(self):
        x = field(90.)
        y = x.copy()
        y[:, 3, 3, :] += 25./255.
        lost, gained = score(x, y), score(y, x)
        self.assertGreater(lost["detail"][0], 0.)
        self.assertAlmostEqual(lost["contrast_loss"][0], 24.**.5)
        self.assertEqual(lost["contrast_gain"], [0.])
        self.assertAlmostEqual(gained["contrast_gain"][0], 24.**.5)
        self.assertEqual(gained["above"], [1])

    def test_direction(self):
        x = field([108, 100, 100])
        self.assertAlmostEqual(score(field([92, 100, 100]), x)["direction"][0], 180.)
        self.assertAlmostEqual(score(field([100, 100, 108]), x)["direction"][0], 90.)
        self.assertEqual(score(field(90.), x)["undefined"], [9])
        self.assertEqual(score(field(90.), x)["direction"], [None])
        self.assertEqual(score(x, field([107, 100, 100]))["eligible"], [0])

    def test_invalid(self):
        with self.assertRaises(ValueError):
            m.features(field(np.nan))
        with self.assertRaises(ValueError):
            m.features(field(256))
        with self.assertRaises(ValueError):
            score(field(0.)[:, :-1], field(0.))

    def test_candidate(self):
        f, extras = m.modules([m.D / "openingmodel.py"])
        x, p, q = field([17, 26, 31]), field([19, 29, 36]), field([21, 31, 41])
        outputs = m.predict((x, p, q), dict(V3=q, shield=q), f, extras)
        self.assertEqual(list(outputs), [*m.CONTROL, "joint", "radial", "collar", "rebuild"])
        for name in list(outputs)[-4:]:
            np.testing.assert_array_equal(outputs[name], outputs["settle"])
        with self.assertRaises(ValueError):
            m.predict((x, p, q), dict(V3=q), {}, [lambda *_: {"v3": q}])

    def test_archive(self):
        archive = json.loads((m.E/"material.json").read_text())
        self.assertEqual(archive["sha256"], m.sources([]))
        self.assertEqual(set(archive["targets"]), {"N3", "N1"})
        for block in archive["targets"].values():
            rows = block["groups"]
            self.assertEqual(len(rows), 9)
            self.assertEqual(m.summarize(rows), block["all"])
            self.assertEqual(block["all"]["centres"], 3115008)
            for style in m.stills.STYLES:
                groups = [g for g in rows if g["style"] == style]
                self.assertEqual(m.summarize(groups), block["styles"][style])
                ids = [i for g in groups for i in g["ids"]]
                self.assertEqual(sorted(ids), [i for i in range(128) if (i%16+2*(i//16))%4])


if __name__ == "__main__":
    unittest.main()
