from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.bench import HEADER, _inspect, _pattern, _summarize


class BenchTests(unittest.TestCase):
    def test_statistics(self):
        rows = [
            dict(id=i, total_ms=t, model_ms=t / 2, heap_bytes=None)
            for i, t in enumerate([100.0, 12.0, 17.0, 18.0, 16.667, 30.0])
        ]
        result = _summarize(rows, 1, 16.667)
        self.assertEqual(result["warmup_ms"]["max"], 100.0)
        self.assertEqual(result["total_ms"]["max"], 30.0)
        self.assertEqual(result["model_ms"]["p50"], 8.5)
        self.assertEqual(result["spikes"], 3)
        self.assertEqual(result["longest_streak"], 2)
        self.assertEqual(result["consecutive"], 1)
        self.assertIsNone(result["heap_bytes"])
        rows[2]["model_ms"] = float("nan")
        with self.assertRaises(ValueError):
            _summarize(rows, 1, 16.667)

    def test_short_stream(self):
        Path(".work").mkdir(exist_ok=True)
        with TemporaryDirectory(dir=".work") as tmp:
            p = Path(tmp) / "input.lnr"
            _pattern(p, 13, 67)
            rows, _ = _inspect(p, 1)
            self.assertEqual(rows, [(0, 13, 67, 1, 15)])
            with self.assertRaises(ValueError):
                _inspect(p, 1120)
            payload = p.read_bytes()
            for bad in (
                payload[:-1],
                payload * 2,
                payload[:4],
                payload[: HEADER.size] + b"\0\0\xc0\x7f" + payload[HEADER.size + 4 :],
            ):
                p.write_bytes(bad)
                with self.assertRaises(ValueError):
                    _inspect(p)

    def test_paired_order_on_fixture(self):
        """Exercise orchestration only. Timing values are test fixtures, never evidence."""
        from json import dumps
        from types import SimpleNamespace
        from unittest.mock import patch
        from tools.bench import bench, MAGIC
        from tools.common import WORK

        WORK.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=WORK) as tmp:
            out = Path(tmp)
            path = out / "tiny.lnr"
            with path.open("wb") as f:
                for k in range(1120):
                    f.write(HEADER.pack(MAGIC, 1, 1, k, 1, int(k == 0), 0, 0, k / 60, 1, 0, 0))
                    f.write(bytes(28))

            def synthetic(args, **kwargs):
                frames = [
                    dict(id=k, w=1, h=1, total_ms=2 + int(args[4]), model_ms=1) for k in range(1120)
                ]
                return SimpleNamespace(returncode=0, stdout=dumps(dict(precision="fp32", frames=frames)))

            with patch("tools.bench.subprocess.run", side_effect=synthetic):
                result = bench(out, path, path, 2, False, "fp32", True, path)
            self.assertEqual("".join(r["label"] for r in result["runs"]), "ABBAAB")
            self.assertEqual(result["paired_p99_ms_B_minus_A"], [2, 2, 2])
            self.assertTrue(all(r["summary"]["n"] == 1000 for r in result["runs"]))
