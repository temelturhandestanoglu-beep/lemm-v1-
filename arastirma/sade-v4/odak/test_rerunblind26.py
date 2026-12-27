"""Device-free checks. The optional integration replays recorded RGB8, never a network."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import rerunblind26 as r


class Controls(unittest.TestCase):
    def test_cli_and_fixed_prefix(self):
        a = r.parse(["manifest", "m.json", "--alpha=/tmp/a", "beta=/tmp/b", "--source", "beta=b.comp"])
        self.assertEqual(a.methods, ["alpha=/tmp/a", "beta=/tmp/b"])
        self.assertEqual(a.source, ["beta=b.comp"])
        fixed = r.fixed()
        self.assertEqual(r.select(fixed), fixed[:1])
        self.assertEqual(r.select(fixed+[dict(name="sample")]), [fixed[0], dict(name="sample")])
        for rows in (fixed[1:], fixed[::-1], fixed + [fixed[-1]], fixed + [dict(name="../bad")],
                     [*fixed[:-1], dict(fixed[-1], source_sha256="0"*64)]):
            with self.assertRaises(ValueError):
                r.select(rows)
        with self.assertRaises(ValueError):
            r.save_manifest([], "unused", {"V3": "override"})

    def test_raw_and_every_host_row(self):
        x = np.zeros((len(r.PRIOR), 2, 6, 3, 3), np.uint8)
        y = x[:1].copy()
        old = Path("original")
        lines = ["AROW warm_near clear V3 0", "RROW warm_near clear V3 1", "AAGE warm_near clear V3 0"]
        fresh = lines.copy()
        def stream(path, names):
            yield r.B.CASES[0], x if path.parent == old else y
        def tags(path):
            return lines if path.parent == old else fresh
        probe = r.B.bind(r.sentinel, lines=tags)
        with patch.object(r.B, "blocks", stream):
            probe(old, Path("new"), "base", ["V3"])
            for side in (0, 1):
                y[0, side, 5, -1, -1] = 1
                with self.assertRaisesRegex(ValueError, "V3 bytes"):
                    probe(old, Path("new"), "base", ["V3"])
                y.fill(0)
            for idx in range(len(lines)):
                fresh[idx] += "9"
                with self.assertRaisesRegex(ValueError, "V3 measurement"):
                    probe(old, Path("new"), "base", ["V3"])
                fresh[idx] = lines[idx]

    def test_one_code_is_retained(self):
        xyz = np.array([[x, y, 2] for y in range(7, 14) for x in range(8, 15)], np.int32)
        pixels = {k: np.zeros((2, 6, len(xyz), 3), np.uint8) for k in (*r.PRIOR, "added")}
        pixels["added"][0, 0, 7, 0] = 1
        row = r.with_small_steps(xyz, pixels, {"all": np.ones(len(xyz), bool)})
        self.assertEqual(row["small_steps"]["added"]["colour_any"], [1, 0, 0, 0, 0])
        self.assertEqual(row["jumps"]["added"]["scene"]["colour"]["new"], [0]*5)
        self.assertIn("echo/added", row["contrasts"])

    def test_translation_order_and_spatial_split(self):
        # The original scene guarantees exactly 5,120 addresses change group.
        n = 8486
        v = {k: np.zeros((1, 2, 6, n, 3), np.uint8) for k in r.B.CASES}
        v[r.B.CASES[1]][0, 0, 2, :, 1] = 2
        twins = r.z.twin_rows(v, ["V3"])
        shift = twins["translation"][0]["scores"]["V3"]
        self.assertEqual(shift["crossed"]["mae_units"][2], 2*5120)
        self.assertEqual(shift["internal"]["mae_units"][2], 2*(n-5120))
        self.assertEqual(tuple(twins), ("translation", "motion", "color"))

    def test_capture_settings_without_render(self):
        seen = []
        def fake(*args, env):
            seen.append(env)
            return "mock"
        with tempfile.TemporaryDirectory() as d, patch.object(r.R, "invoke", fake), \
                patch.object(r.R, "files", return_value={"trace": "mock"}):
            run = r.B.bind(r.capture, sentinel=lambda *args: None)
            out = run(Path(d), Path(d), {"methods": [{"name": "V3"}]})
            self.assertEqual(tuple(out), r.H.NETS)
            self.assertEqual(len(seen), 2)
            for env in seen:
                self.assertEqual(env["LP_NUM_THREADS"], "1")
                self.assertEqual(env["NR_RDX_DIRECT_READBACK"], "1")
                self.assertFalse(any(k.startswith("NR_IL_") for k in env))


@unittest.skipUnless(os.getenv("BLIND26_ARCHIVE"), "set BLIND26_ARCHIVE for full RGB8 replay")
class ExistingCapture(unittest.TestCase):
    def test_frozen_v3_with_relabelled_echo(self):
        # Test-only alias. Reuse the exact old bytes and text, do not call run/capture.
        old = Path(os.environ["BLIND26_ARCHIVE"]).resolve()
        with tempfile.TemporaryDirectory(prefix="rb26-test.", dir=old.parent) as d:
            root = Path(d)
            manifest = root/"methods.json"
            output = root/"replay"
            pin = r.save_manifest([("example", old/"methods/echo")], manifest)
            stage_pin = r.stage(old, manifest, pin, output)
            cfg, prior = r.inspect(old, output, pin)
            self.assertEqual([q["name"] for q in cfg["methods"]], ["V3", "example"])
            files = {}
            for net in r.H.NETS:
                with (output/(net+".bin")).open("xb") as f:
                    for _, block in r.B.blocks(old/(net+".bin"), r.PRIOR):
                        f.write(block[[0, -1]].tobytes())
                lines = (old/(net+".txt")).read_text().splitlines()
                keep = [q.replace(" echo ", " example ") for q in lines if q.startswith(r.B.TAGS)
                        and q.split()[3] in ("V3", "echo")]
                (output/(net+".txt")).write_text("\n".join([lines[0], *keep, "ADONE 384 frames 8 scenes 0 locked", ""]))
                files[net] = r.R.files(output, net, cfg)
                r.sentinel(old, output, net, ["V3", "example"])
            r.R.write(output/"record.json", dict(**cfg, files=files, prepared_sha256=stage_pin))
            record = r.analyse(old, output, cfg, prior, files)
            self.assertEqual(record["frames"], 768)
            self.assertEqual(len(record["records"]), 16)
            for row in record["records"].values():
                self.assertEqual(row["scores"]["echo"], row["scores"]["example"])
                self.assertEqual(row["small_steps"]["echo"], row["small_steps"]["example"])
            for types in record["twins"].values():
                for twins in types.values():
                    for row in twins:
                        self.assertEqual(row["scores"]["echo"], row["scores"]["example"])
            twin = record["twins"]["base"]["translation"][0]["scores"]["echo"]["crossed"]
            twin["peak"] += 1
            with self.assertRaisesRegex(ValueError, "cached twins"):
                r.verify(record, prior)
            twin["peak"] -= 1
            first = next(iter(record["records"].values()))
            first["small_steps"]["echo"]["step_any"][0] += 1
            with self.assertRaisesRegex(ValueError, "previous data"):
                r.verify(record, prior)


if __name__ == "__main__":
    unittest.main()
