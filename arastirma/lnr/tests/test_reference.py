"""Schema-only fixtures on flat arrays. Never a measured Silver capture."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from tools.reference import compare


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fixture(path):
    shape = (4, 12, 12)
    a = np.full(shape + (3,), 0.2, np.float32)
    mv = np.zeros(shape + (2,), np.float32)
    mv[:, :, 6:, 0] = 1.0
    for name, arr in dict(
        x=a,
        r=a + 0.03,
        repeat=a + 0.031,
        mv=mv,
        valid=np.ones(shape),
        hud=np.zeros(shape),
        skin=np.zeros(shape),
    ).items():
        np.save(path / (name + ".npy"), arr.astype("float32"))
    settings = dict(
        family="CC_SILVER_AARDWOLD_OPTIMIZED",
        optimized_layers=0,
        reno_passes_mode=1,
        reno_fast_method=4,
        reno_fast_interleaved_passes=2,
        reno_fast_interleaved_preset=2,
        reno_fast_sade=3,
        power=2.0,
        profile="Original",
        tone=0,
        person=0,
        skin=0,
        exposure=1,
        sharpness=0,
        protection=0,
        boiling=False,
        filter503=False,
        frame_reuse=False,
        scale=1,
        other={},
    )
    pair = dict(
        scene="SCHEMA_ONLY",
        stage="pre_sr",
        width=12,
        height=12,
        frames=4,
        warmup=1,
        hud_included=False,
        color="linear709-full",
        fg=False,
        settings=settings,
        model_size=[12, 12],
        x_sha256=sha(path / "x.npy"),
        first_id=7,
    )
    rows = [
        dict(
            id=k + 7,
            time_us=k * 16667,
            phase="steady" if k else "startup",
            history=bool(k),
            info_size=376,
            pass_path=7 if k else 2,
            depth_path=0,
            frame_calls=1,
            optimized=1,
            aco=True,
            fallback=False,
        )
        for k in range(4)
    ]
    for name in ("r", "repeat"):
        log = dict(
            pair=pair, session="schema-" + name, rows=rows, rgb_sha256=sha(path / (name + ".npy"))
        )
        (path / (name + ".json")).write_text(json.dumps(log))
    return dict(
        format="LNR-R1",
        pair=pair,
        authorized=True,
        provenance="SCHEMA_ONLY",
        mask_source="fixture geometry",
    )


def manifest(path, m):
    m["sha256"] = {p.name: sha(p) for p in path.iterdir() if p.name != "capture.json"}
    (path / "capture.json").write_text(json.dumps(m))


class Capture(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1] / ".work"
        root.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=root)
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.m = fixture(self.dir)
        manifest(self.dir, self.m)

    def test_shape_and_isolation(self):
        def model(d):
            self.assertEqual(set(d), {"x", "cut"})
            self.assertEqual(d["cut"].tolist(), [1, 0, 0, 0])
            return d["x"]

        result = compare(self.dir, model)
        self.assertEqual(result["r_static_n"], 216)
        self.assertAlmostEqual(result["r_moving_mae"], 0.03, places=6)
        self.assertAlmostEqual(result["repeat_static_mae"], 0.001, places=6)
        self.assertEqual(result["r_static_gain"], 0.0)

    def test_no_fallback_or_desync(self):
        log = self.dir / "repeat.json"
        raw = log.read_text()
        for field, value in dict(
            pass_path=5,
            info_size=364,
            optimized=0,
            fallback=True,
            aco=False,
            frame_calls=0,
            history=False,
            id=10,
            time_us=42,
        ).items():
            obj = json.loads(raw)
            obj["rows"][1][field] = value
            log.write_text(json.dumps(obj))
            manifest(self.dir, self.m)
            with self.subTest(field=field), self.assertRaises(ValueError):
                compare(self.dir, lambda d: self.fail("ran before validating"))

    def test_effective_settings(self):
        for mode, value in [("power", 1.0), ("optimized_layers", 1), ("reno_fast_sade", 2)]:
            self.m = fixture(self.dir)
            for name in ("r", "repeat"):
                log = self.dir / (name + ".json")
                obj = json.loads(log.read_text())
                obj["pair"]["settings"][mode] = value
                log.write_text(json.dumps(obj))
            self.m["pair"]["settings"][mode] = value
            manifest(self.dir, self.m)
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                compare(self.dir, lambda d: self.fail("invalid settings"))

    def test_bad_hash(self):
        with (self.dir / "x.npy").open("ab") as fp:
            fp.write(b"bad")
        with self.assertRaises(ValueError):
            compare(self.dir, lambda d: self.fail("corrupt"))

    def test_weighted_series(self):
        valid = np.ones((4, 12, 12), dtype="f")
        valid[1, 6:] = 0.0
        np.save(self.dir / "valid.npy", valid)
        manifest(self.dir, self.m)

        def model(d):
            out = d["x"].copy()
            out[1] += 0.06
            return out

        result = compare(self.dir, model)
        self.assertEqual(result["r_static_n"], 180)
        self.assertAlmostEqual(result["r_static_gain"], 0.4, places=5)
        self.assertAlmostEqual(result["r_moving_energy"], 0.8, places=5)
        self.assertAlmostEqual(result["r_static_orthogonal"], 0.024, places=5)
        self.assertAlmostEqual(result["r_static_cos"], 0.4 / 0.8**0.5, places=5)
