"""Harbor kaynak kimlikleri ve yapay girdiler. Aygıt veya ağ çağrısı yoktur."""
import shutil
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import harborrun29 as r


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
            r.save_manifest([], "unused", {"shuttle": "override"})

    def test_sentinel(self):
        x = np.zeros((len(r.PRIOR), 2, 6, 3, 3), np.uint8)
        y = x[:1].copy()
        old = Path("original")
        rows = [tag+"beam fps24 V3 0" for tag in r.B.TAGS]
        fresh = rows.copy()
        def stream(path, names):
            yield r.B.CASES[0], x if path.parent == old else y
        probe = r.bind(r.sentinel, lines=lambda path: rows if path.parent == old else fresh)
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
        spec = r.scene()
        case = "shade/fps48"
        xyz, context = r.alignment(case, spec["cases"][case])
        self.assertEqual(len(xyz), 14463)
        v3 = np.zeros((2, 6, len(xyz), 3), np.uint8)
        candidate = v3.copy()
        i = np.flatnonzero(xyz[:, 2] == 22)[0]
        candidate[0, -1, i, 0] = 1
        rec = r.metrics(xyz, {"V3": v3, "sample": candidate}, context)
        self.assertEqual(rec["peaks"]["sample"]["channel"]["frame"], 27)
        self.assertEqual(rec["small_steps"]["sample"]["colour_any"], [0, 0, 0, 0, 1])
        self.assertEqual(rec["jumps"]["sample"]["scene"]["colour"]["new"], [0]*5)
        self.assertEqual(rec["patches"], 3054)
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
            probe = r.bind(r.capture, sentinel=lambda *args: None)
            files = probe(Path(d), Path(d), {"methods": [{"name": "V3"}]})
        self.assertEqual(tuple(files), r.R.NETS)
        self.assertEqual(len(seen), 2)
        for env in seen:
            self.assertEqual(env["LP_NUM_THREADS"], "1")
            self.assertEqual(env["NR_RDX_DIRECT_READBACK"], "1")
            self.assertFalse(any(k.startswith("NR_IL_") for k in env))

    def test_lighting(self):
        spec = r.scene()
        data = {case: np.zeros((1, 2, 6, row["n"], 3), np.uint8) for case, row in spec["cases"].items()}
        for left, right in r.F.H.TWINS["lighting"]:
            data[right][0, :, 2, 0, 0] = 255
        twins = r.F.H.twin_rows(data, ["V3"], spec)["lighting"]
        self.assertEqual([row["n"] for row in twins], [16890, 14463])
        for row in twins:
            hit = row["scores"]["V3"]
            self.assertEqual(hit["event"]["peak"], 255)
            self.assertEqual(hit["bare"], hit["event"])
            self.assertEqual(hit["residual"]["peak"], 0)

    def test_pins_and_static_sources(self):
        self.assertEqual(r.sources()["harbor28fix.py"], r.CODE["harbor28fix.py"])
        self.assertEqual(len(r.PRIOR), 11)
        self.assertEqual(r.scene()["centers"], 62706)
        self.assertEqual(r.F.H.QUIET, 1807110)
        with tempfile.TemporaryDirectory() as d, patch.object(r.F, "verify_capture",
                side_effect=AssertionError("no raw input")), patch.object(r.R, "invoke",
                side_effect=AssertionError("no host")):
            folder = Path(d)
            rows = r.fixed()
            path = folder/"combined.json"
            pin = r.save_manifest([("synthetic", rows[-1]["directory"])], path)
            self.assertEqual([m["name"] for m in r.select(r.R.checked_manifest(path, pin))],
                             ["V3", "synthetic"])
            self.assertEqual(r.R.read(path)[:-1], rows)
            cfg = r.parse(["verify", "old", str(path), pin, "new",
                           "--old-record-sha", "a"*64, "--old-score-sha", "b"*64])
            self.assertEqual(cfg.old_record_sha, "a"*64)
            for bad in (None, "", "0"*63, "z"*64):
                for args in ((bad, "a"*64), ("b"*64, bad)):
                    with self.assertRaises(ValueError):
                        r.runner(*args)
            for src, name in ((r.INPUT, "input"), (r.F.METHODS, "manifest"), (r.PREPARED, "prepared")):
                shutil.copyfile(src, folder/(name+".json"))
            record = r.R.write(folder/"record.json", {})
            score = r.R.write(folder/"score.json", {})
            for args in ((record, "b"*64), ("a"*64, score)):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    r.runner(*args, folder/"score.json").archive(folder)

    def test_log_and_trace(self):
        spec = r.scene()
        cfg = dict(methods=[dict(name=n) for n in ("V3", "synthetic")], device="mock")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            trace, log = root/"base.bin", root/"base.txt"
            rows = ["mock"]
            with trace.open("xb") as handle:
                for i, (case, data) in enumerate(spec["cases"].items()):
                    n = data["n"]
                    for j, method in enumerate(cfg["methods"]):
                        tag = case.replace("/", " ")+" "+method["name"]
                        rows += ["RROW "+tag+f" {n*3}"+" 0"*8+" 1"+" 0"*10,
                                 "AAGE "+tag+" 0"*6, "AROW "+tag+f" 0 0 {n}"+" 0"*11+" 1807110"+" 0"*5]
                        handle.write(bytes([2*i+j])*n*36)
            text = "\n".join([*rows, "ADONE 448 frames 4 scenes 0 locked"])
            log.write_text(text)
            files = r.R.files(root, "base", cfg)
            self.assertEqual(tuple(files["cases"]), r.B.CASES)
            self.assertEqual(trace.stat().st_size, 2*spec["bytes_per_method"])
            self.assertEqual(len({h for case in files["cases"].values() for h in case.values()}), 8)
            for wrong in ("1807110", "448 frames", "4 scenes", "AAGE ", " V3 "):
                log.write_text(text.replace(wrong, " 0 ", 1))
                with self.assertRaises(ValueError):
                    r.R.files(root, "base", cfg)
            log.write_text(text)
            with trace.open("ab") as handle:
                handle.write(b"x")
            with self.assertRaisesRegex(ValueError, "byte count"):
                r.R.files(root, "base", cfg)

    def test_merge(self):
        # Four identical toy 5x5 areas. Only layout, address and archive pins are synthetic.
        xyz = np.array([(x+42, y+17, 22) for y in range(5) for x in range(5)], "<i4")
        pair = np.zeros((2, 6, 25, 3), np.uint8)
        def blocks(path, names):
            raw = np.fromfile(path, np.uint8).reshape(4, len(names), *pair.shape)
            return zip(r.B.CASES, raw, strict=True)
        def edges(case, axis):
            i, j = r.F.H.geometry(xyz)["edges"][axis]
            pairs = np.stack((i, j), axis=1)
            return dict(all=pairs, line=pairs[:7], dark=pairs[7:])
        detail = {a: {k: dict(n=len(v), sha256=r.S.digest(v)) for k, v in edges(None, a).items()}
                  for a in ("x", "y")}
        spec = dict(order=list(r.B.CASES), cases={}, frames_per_method=224, bytes_per_method=4*pair.nbytes)
        for case in r.B.CASES:
            spec["cases"][case] = dict(n=25, detail=detail, address_sha256=r.S.digest(xyz),
                groups={}, masks_sha256="x", layers_sha256="y", starts=[25],
                frames_sha256=dict(event=case, control=case))
        check = r.bind(r._check, scene=lambda: spec)
        with tempfile.TemporaryDirectory() as d, patch.object(r.B, "RECORD", Path(d)/"spec.json"), \
                patch.object(r.B, "blocks", blocks), patch.object(r.F.B, "detail_pairs", edges), \
                patch.object(r._H, "alignment", return_value=(xyz, {})), \
                patch.object(r._H, "scene", return_value=spec), patch.object(r, "_check", check), \
                patch.object(r, "check_previous", return_value=None):
            r.R.write(r.B.RECORD, spec)
            old, out = Path(d)/"old", Path(d)/"new"
            old.mkdir()
            out.mkdir()
            manifest = [*r.fixed(), dict(name="synthetic")]
            pin = r.R.write(out/"manifest.json", manifest)
            cfg = dict(methods=r.select(manifest), host="mock", device="mock", manifest_sha256=pin)
            r.R.write(out/"prepared.json", cfg)
            r.R.write(out/"record.json", {})
            def log(folder, names):
                rows = ["mock"]
                for case in r.B.CASES:
                    for name in names:
                        tag = case.replace("/", " ")+" "+name
                        rows += ["RROW "+tag+" 75"+" 0"*8+" 1"+" 0"*10,
                                 "AAGE "+tag+" 0"*6, "AROW "+tag+" 0 0 25"+" 0"*11+" 1807110"+" 0"*5]
                for net in r.R.NETS:
                    (folder/(net+".txt")).write_text("\n".join(rows+[f"ADONE {224*len(names)} frames 4 scenes 0 locked"]))
                    (folder/(net+".bin")).write_bytes(pair.tobytes()*(4*len(names)))
            log(old, r.PRIOR)
            log(out, ("V3", "synthetic"))
            host = {}
            for row in r.lines(old/"base.txt"):
                tag, _, _, name, *values = row.split()
                host.setdefault(name, {})[tag] = list(map(float, values))
            ref = r.metrics(xyz, dict.fromkeys(r.PRIOR, pair), (r.B.CASES[0], {}))
            ref["host_rows"] = host
            twins = r.F.H.twin_rows({case: [pair]*len(r.PRIOR) for case in r.B.CASES}, r.PRIOR, spec)
            prior = dict(host="mock", files={}, twins=dict.fromkeys(r.R.NETS, twins),
                         records={net+"/"+c: ref for net in r.R.NETS for c in r.B.CASES})
            files = {net: r.R.files(out, net, cfg) for net in r.R.NETS}
            job = r.runner("a"*64, "b"*64)
            result = job.analyse(old, out, cfg, prior, files)
            self.assertEqual(result["frames"], 896)
            self.assertEqual(result["cached"], list(r.PRIOR[1:]))
            self.assertEqual(len(result["records"]), 8)
            for rec in result["records"].values():
                self.assertEqual(len(rec["contrasts"]), 66)
                self.assertEqual(rec["scores"]["synthetic"], ref["scores"]["shuttle"])
            rec["detail"]["y"]["line"]["stats"]["tenon"]["added"][0] += 1
            with self.assertRaisesRegex(ValueError, "cached result changed"):
                job.verify(result, prior)
            rec["detail"]["y"]["line"]["stats"]["tenon"]["added"][0] -= 1
            result["twins"]["alt"]["lighting"][1]["scores"]["shuttle"]["event"]["peak"] += 1
            with self.assertRaisesRegex(ValueError, "cached lighting changed"):
                job.verify(result, prior)


if __name__ == "__main__":
    unittest.main()
