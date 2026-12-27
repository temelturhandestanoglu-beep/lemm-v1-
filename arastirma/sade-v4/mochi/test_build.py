"""CPU-only tests. No archive, real weights, GPU or live executable required."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

spec = importlib.util.spec_from_file_location("mochi_test_build", Path(__file__).with_name("build.py"))
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


def digest(data):
    return hashlib.sha256(data).hexdigest()


class HostTests(unittest.TestCase):
    def test_defines(self):
        src = 'x\r\nset "NR_DEFINES=/DNR_A=1 /DNR_B=47"\r\n'
        self.assertEqual(b.defines(src), ["-DNR_INT4=1", "-DNR_A=1", "-DNR_B=47"])
        for bad in (src * 2, "", src.replace("47", "-x"), src.replace("NR_B", "NR_A")):
            with self.assertRaises(ValueError):
                b.defines(bad)

    def test_source_contract(self):
        text = (b.REAL / "trained.cpp").read_text()
        for part in ("checkWave(gpu);", "if(probe) return 0;", "if(mask!=0xffffffffu)",
                     "s.fast_sade=3;", "stage.sade_active()==3", "dispatches>0",
                     "rt.network_note().empty()", "TRAINED_SMOKE_PASS"):
            self.assertIn(part, text)
        self.assertLess(text.index("checkWave(gpu);"), text.index("if(probe) return 0;"))
        self.assertIn("subgroupShuffle(lane + 100u, 31u - lane)", (b.REAL / "wave32.comp").read_text())
        self.assertTrue(all(x.is_file() for x in b.SOURCES + b.SHADERS))

    def test_commands(self):
        out, assets = Path("/build"), Path("/assets")
        overlays = {k: {"directory": f"/shaders/{k}"} for k in b.PAIRS}
        c = b.commands(out, assets, overlays, 4)
        self.assertEqual(len(c), 8)
        for cmd in c:
            self.assertEqual(cmd["env"], {"SADE_STRENGTH": "3"})
            m, variant = cmd["model"], cmd["method"]
            self.assertEqual(cmd["argv"], ["/build/trained", f"/assets/{m}",
                                            f"/shaders/{variant}", m, "4"])
        for invalid in (0, 3, 10001):
            with self.assertRaises(ValueError):
                b.commands(out, assets, overlays, invalid)


class OverlayTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.assets, self.pairs, self.out = (self.root / x for x in ("assets", "pairs", "out"))
        source = dict(zip(b.PAIR, [b"base1", b"base2"]))
        source["common.txt"] = b"common"
        model = {}
        for name in ("small", "silver"):
            base = self.assets / name / "dlssnr-amd"
            path = base / "shaders/renodx"
            path.mkdir(parents=True)
            for key, payload in source.items():
                (path / key).write_bytes(payload)
            (base / "model.bin").write_bytes(name.encode())
            model[name] = ("model.bin", digest(name.encode()))
        archive = self.assets / b.ARCHIVE
        with zipfile.ZipFile(archive, "w") as z:
            for k, v in source.items():
                z.writestr("dlssnr-amd/shaders/renodx/" + k, v)
        methods = {}
        for name, payloads in (("v3", (b"base1", b"base2")), ("new", (b"new1", b"new2"))):
            (self.pairs / name).mkdir(parents=True)
            for k, data in zip(b.PAIR, payloads):
                (self.pairs / name / k).write_bytes(data)
            methods[name] = (name, *map(digest, payloads))
        for obj in (patch.object(b, "MODEL", model), patch.object(b, "PAIRS", methods),
                    patch.object(b, "ZIP_SHA", b.sha(archive)), patch.object(b.subprocess, "run")):
            obj.start()
            self.addCleanup(obj.stop)

    def prepare(self, **kwargs):
        return b.stage(self.out, self.assets, self.pairs, **kwargs)

    def test_isolated_and_identical_common(self):
        rows = self.prepare()
        self.assertEqual(rows, self.prepare(verify=True))
        self.assertEqual(rows["new"]["shaders"]["common.txt"], digest(b"common"))
        self.assertEqual(rows["new"]["shaders"][b.PAIR[1]], digest(b"new2"))
        f = self.out / "renodx/new" / b.PAIR[0]
        f.write_bytes(b"broken")
        self.assertEqual((self.pairs / "new" / b.PAIR[0]).read_bytes(), b"new1")
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertEqual(f.read_bytes(), b"broken")

    def test_stale_alternate_pair(self):
        (self.pairs / "new" / b.PAIR[1]).write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "Unexpected SPIR-V"):
            self.prepare()

    def test_altered_archive(self):
        (self.assets / b.ARCHIVE).write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "Unexpected installer"):
            self.prepare()

    def test_wrong_model(self):
        (self.assets / "silver/dlssnr-amd/model.bin").write_bytes(b"small")
        with self.assertRaisesRegex(ValueError, "Incorrect model"):
            self.prepare()

    def test_different_common(self):
        (self.assets / "silver/dlssnr-amd/shaders/renodx/other").write_bytes(b"unexpected")
        with self.assertRaisesRegex(ValueError, "Altered RenoDX"):
            self.prepare()


if __name__ == "__main__":
    unittest.main()
