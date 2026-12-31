import tempfile
import unittest
from pathlib import Path

from tools.common import WORK, ROOT
from tools.delivery import check_weights
from tools.evaluate import choose, summarize


class Delivery(unittest.TestCase):
    def test_identity_pin(self):
        self.assertTrue(check_weights(ROOT / "model/A1.lnm"))
        with tempfile.TemporaryDirectory(dir=WORK) as d:
            p = Path(d) / "A1.lnm"
            p.write_bytes((ROOT / "model/random.lnm").read_bytes())
            p.with_suffix(".json").write_bytes((ROOT / "model/A1.json").read_bytes())
            with self.assertRaises(ValueError):
                check_weights(p)

    def test_decision(self):
        data = {
            str(i): {
                k: {"mae": 0.05 if k in ("raw", "classic", "random") else 0.01, "mae_n": 200}
                for k in ("raw", "classic", "random", "A1", "A2", "A3", "A4")
            }
            for i in range(8)
        }
        self.assertEqual(choose(data), ("A1", True))
        self.assertEqual(summarize(data, "A1")["learning"]["raw"]["status"], "GEÇTİ")
        data["5"]["A1"]["mae"] = 0.06
        self.assertEqual(choose(data), ("A2", True))
        self.assertEqual(summarize(data, "A1")["learning"]["raw"]["status"], "KALDI")
        del data["5"]
        self.assertEqual(summarize(data, "A1")["learning"]["raw"]["status"], "BELİRSİZ")

    def test_configured_set(self):
        from tools.common import read
        from tools.evaluate import variants

        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            methods = variants(ROOT / "model", Path(tmp))
            self.assertEqual(
                set(read(ROOT / "configs/exam.json")["candidates"]), {"raw", "classic", *methods}
            )

    def test_model_metadata(self):
        from tools.common import read
        import json

        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            p = Path(tmp) / "A1.lnm"
            p.write_bytes((ROOT / "model/A1.lnm").read_bytes())
            info = read(ROOT / "model/A1.json")
            info["tensors"][0][1][0] = 11
            p.with_suffix(".json").write_text(json.dumps(info))
            with self.assertRaises(ValueError):
                check_weights(p)
