"""Sabit Fener baytları ve yapay girdiler. Aygıt veya ağ çağrısı yoktur."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import rerunlantern27 as r


class Replay(unittest.TestCase):
    def test_manifest(self):
        args = r.parse(["manifest", "m.json", "--a=/tmp/a", "b=/tmp/b", "--source", "b=test.comp"])
        self.assertEqual(args.methods, ["a=/tmp/a", "b=/tmp/b"])
        self.assertEqual(args.source, ["b=test.comp"])
        rows = r.fixed()
        self.assertEqual(r.select(rows), rows[:1])
        self.assertEqual(r.select(rows+[dict(name="sample")]), [rows[0], dict(name="sample")])
        for bad in (rows[1:], rows[::-1], [*rows, rows[-1]], [*rows, dict(name="../bad")],
                    [*rows[:-1], dict(rows[-1], source_sha256="0"*64)]):
            with self.assertRaises(ValueError):
                r.select(bad)
        with self.assertRaises(ValueError):
            r.save_manifest([], "unused", {"filament": "override"})

    def test_sentinel(self):
        x = np.zeros((8, 2, 6, 3, 3), np.uint8)
        y = x[:1].copy()
        old = Path("original")
        rows = [tag+"flare fps30 V3 0" for tag in r.B.TAGS]
        fresh = rows.copy()
        def stream(path, names):
            yield r.B.CASES[0], x if path.parent == old else y
        probe = r.H.bind(r.sentinel, lines=lambda path: rows if path.parent == old else fresh)
        with patch.object(r.B, "blocks", stream):
            probe(old, Path("out"), "base", ["V3"])
            for side in (0, 1):
                y[0, side, 5, -1, -1] = 1
                with self.assertRaisesRegex(ValueError, "V3 bytes"):
                    probe(old, Path("out"), "base", ["V3"])
                y.fill(0)
            for j in range(3):
                fresh[j] += "9"
                with self.assertRaisesRegex(ValueError, "V3 measurement"):
                    probe(old, Path("out"), "base", ["V3"])
                fresh[j] = rows[j]

    def test_last_frame_and_detail(self):
        spec = r.H.scene()
        case = "shadow/fps60"
        xyz, context = r.alignment(case, spec["cases"][case])
        self.assertEqual(len(xyz), 7272)
        v3 = np.zeros((2, 6, len(xyz), 3), np.uint8)
        candidate = v3.copy()
        i = np.flatnonzero(xyz[:, 2] == 14)[0]
        candidate[0, -1, i, 0] = 1
        rec = r.metrics(xyz, {"V3": v3, "sample": candidate}, context)
        self.assertEqual(rec["peaks"]["sample"]["channel"]["frame"], 19)
        self.assertEqual(rec["small_steps"]["sample"]["colour_any"], [0, 0, 0, 0, 1])
        self.assertEqual(rec["jumps"]["sample"]["scene"]["colour"]["new"], [0]*5)
        self.assertEqual(rec["patches"], 2010)
        for axis in ("x", "y"):
            for label in ("dark", "line"):
                self.assertEqual(rec["detail"][axis][label]["pairs"],
                                 spec["cases"][case]["detail"][axis][label]["n"])

    def test_no_render(self):
        seen = []
        def fake(*args, env):
            seen.append(env)
            return "mock"
        with tempfile.TemporaryDirectory() as d, patch.object(r.R, "invoke", fake), \
                patch.object(r.R, "files", return_value={"trace": "mock"}):
            probe = r.H.bind(r.capture, sentinel=lambda *args: None)
            files = probe(Path(d), Path(d), {"methods": [{"name": "V3"}]})
        self.assertEqual(tuple(files), r.R.NETS)
        self.assertEqual(len(seen), 2)
        for env in seen:
            self.assertEqual(env["LP_NUM_THREADS"], "1")
            self.assertEqual(env["NR_RDX_DIRECT_READBACK"], "1")
            self.assertFalse(any(k.startswith("NR_IL_") for k in env))

    def test_lighting(self):
        spec = r.H.scene()
        data = {case: np.zeros((1, 2, 6, row["n"], 3), np.uint8) for case, row in spec["cases"].items()}
        for left, right in r.H.TWINS["lighting"]:
            data[right][0, :, 2, 0, 0] = 255
        twins = r.H.twin_rows(data, ["V3"], spec)["lighting"]
        self.assertEqual([row["n"] for row in twins], [9101, 7272])
        for row in twins:
            hit = row["scores"]["V3"]
            self.assertEqual(hit["event"]["peak"], 255)
            self.assertEqual(hit["bare"], hit["event"])
            self.assertEqual(hit["residual"]["peak"], 0)


@unittest.skipUnless(os.getenv("LANTERN27_ARCHIVE"), "LANTERN27_ARCHIVE tam tekrar için gerekli")
class Archive(unittest.TestCase):
    def test_replay_filament(self):
        # Use a test alias and old bytes. Never start run() or a rendering subprocess.
        old = Path(os.environ["LANTERN27_ARCHIVE"]).resolve()
        with tempfile.TemporaryDirectory(prefix="lantern27-replay-") as d:
            manifest = Path(d)/"methods.json"
            out = Path(d)/"replay"
            pin = r.save_manifest([("example", old/"methods/filament")], manifest)
            prep = r.stage(old, manifest, pin, out)
            cfg, prior = r.inspect(old, out, pin)
            self.assertEqual([m["name"] for m in cfg["methods"]], ["V3", "example"])
            files = {}
            for net in r.R.NETS:
                with (out/(net+".bin")).open("xb") as stream:
                    for _, block in r.B.blocks(old/(net+".bin"), r.PRIOR):
                        stream.write(block[[0, -1]].tobytes())
                rows = (old/(net+".txt")).read_text().splitlines()
                selected = [line.replace(" filament ", " example ") for line in rows
                            if line.startswith(r.B.TAGS) and line.split()[3] in ("V3", "filament")]
                (out/(net+".txt")).write_text("\n".join([rows[0], *selected, "ADONE 320 frames 4 scenes 0 locked", ""]))
                files[net] = r.R.files(out, net, cfg)
            r.R.write(out/"record.json", dict(**cfg, files=files, prepared_sha256=prep))
            doc = r.analyse(old, out, cfg, prior, files)
            self.assertEqual(doc["frames"], 640)
            self.assertEqual(len(doc["records"]), 8)
            self.assertEqual(doc["cached"], list(r.PRIOR[1:]))
            for rec in doc["records"].values():
                self.assertEqual(rec["scores"]["filament"], rec["scores"]["example"])
                self.assertEqual(rec["small_steps"]["filament"], rec["small_steps"]["example"])
                self.assertEqual(len(rec["contrasts"]), 36)
                for axis in ("x", "y"):
                    for label in ("dark", "line"):
                        values = rec["detail"][axis][label]["stats"]
                        self.assertEqual(values["filament"], values["example"])
            for section in doc["twins"].values():
                for twin in section["lighting"]:
                    self.assertEqual(twin["scores"]["filament"], twin["scores"]["example"])
            first = doc["records"]["base/flare/fps30"]
            first["detail"]["y"]["line"]["stats"]["filament"]["added"][0] += 1
            with self.assertRaisesRegex(ValueError, "previous data"):
                r.verify(doc, prior)
            first["detail"]["y"]["line"]["stats"]["filament"]["added"][0] -= 1
            doc["twins"]["base"]["lighting"][0]["scores"]["filament"]["event"]["peak"] += 1
            with self.assertRaisesRegex(ValueError, "cached twins"):
                r.verify(doc, prior)


if __name__ == "__main__":
    unittest.main()
