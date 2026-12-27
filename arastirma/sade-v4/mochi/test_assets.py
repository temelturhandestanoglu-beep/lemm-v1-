"""Sadece küçük yapay ZIP'ler kullanılır."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import stat
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

import assets as a


class AssetTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.archive = self.root / "sample.zip"
        self.shader = "shaders-rdna2/runtime/runtime_prep.spv"
        self.files = {v[0]: k.encode("ascii") for k, v in a.MODELS.items()}
        self.files[self.shader] = b"runtime"

    def fixture(self, extra=()):
        with ZipFile(self.archive, "w") as z:
            for k, data in self.files.items():
                z.writestr(a.BASE + "/" + k, data)
            for item in extra:
                z.writestr(item, b"other")
        models = {k: (v[0], sha256(k.encode("ascii")).hexdigest()) for k, v in a.MODELS.items()}
        common = a.common_hash({self.shader: sha256(b"runtime").hexdigest()})
        p = patch.multiple(a, ARCHIVE=sha256(self.archive.read_bytes()).hexdigest(),
                           COMMON=common, MODELS=models)
        p.start()
        self.addCleanup(p.stop)

    def prepare(self, verify=False):
        return a.prepare(self.archive, self.root, verify)

    def test_runtime_cache(self):
        self.fixture()
        self.prepare()
        root = self.root / "small"
        cache = root / a.BASE / "pipeline-rdna2.cache"
        cache.write_bytes(bytes.fromhex("2000000001000000050001000000000032352e322e3861616161616161616161"))
        with self.assertRaises(ValueError):
            a.check_tree(root, "small")
        a.check_tree(root, "small", runtime=True)
        for bad in (bytes(32), bytes(33)):
            cache.write_bytes(bad)
            with self.assertRaises(ValueError):
                a.check_tree(root, "small", runtime=True)

    def test_pins(self):
        a.check_models()
        with patch.object(a, "MODELS", {}), self.assertRaises(ValueError):
            a.check_models()

    def test_selective_extraction(self):
        self.fixture(["dlssnr-amd/../escape", "dlssnr-amd/shaders-rdna2/runtime/../bad.spv",
                      "/bad.spv", "setup.exe", "dlssnr-amd/shaders-rdna2/..\\bad.spv"])
        self.assertEqual(self.prepare(), {"small": (1, 12), "silver": (1, 13)})
        self.prepare(True)
        self.assertEqual(len([f for f in self.root.rglob("*") if f.is_file()]), 5)
        for m, (name, _) in a.MODELS.items():
            self.assertEqual((self.root / m / a.BASE / name).read_bytes(), m.encode())
        with self.assertRaises(FileExistsError):
            self.prepare()

    def test_whole_archive_pin(self):
        self.fixture()
        with self.archive.open("ab") as f:
            f.write(b"changed")
        with self.assertRaisesRegex(ValueError, "ZIP"):
            self.prepare()

    def test_model_mismatch_no_output(self):
        self.files["dlssnr.bin"] = b"small"
        self.fixture()
        with self.assertRaisesRegex(ValueError, "silver"):
            self.prepare()
        self.assertEqual(list(self.root.iterdir()), [self.archive])

    def test_size_limit(self):
        self.fixture()
        with patch.object(a, "LIMIT", 12), self.assertRaises(ValueError):
            self.prepare()

    def test_duplicate_case(self):
        self.fixture(["dlssnr-amd/shaders-rdna2/runtime/RUNTIME_PREP.spv"])
        with self.assertRaises(ValueError):
            self.prepare()

    def test_link_in_archive(self):
        link = ZipInfo("dlssnr-amd/shaders-rdna2/runtime/alias.spv")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        self.fixture([link])
        with self.assertRaisesRegex(ValueError, "Güvensiz"):
            self.prepare()

    def test_target_link(self):
        self.fixture()
        (self.root / "silver").symlink_to(self.root / "missing")
        with self.assertRaises(FileExistsError):
            self.prepare()

    def test_mutated_tree(self):
        self.fixture()
        self.prepare()
        root = self.root / "silver" / a.BASE
        path = root / self.shader
        path.write_bytes(b"edited")
        with self.assertRaises(ValueError):
            self.prepare(True)
        path.write_bytes(b"runtime")
        (root / "dlssnr-small.bin").write_bytes(b"small")
        with self.assertRaises(ValueError):
            self.prepare(True)


if __name__ == "__main__":
    unittest.main()
