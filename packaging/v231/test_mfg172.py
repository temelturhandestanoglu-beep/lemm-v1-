"""Pinned MFG archive, ABI, route and notice gates; no runtime DLL execution."""
import copy
import hashlib
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import build
import mfg172


class Mfg172(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        pe = build.load("mfg_test_pe", build.ROOT / "packaging/v164/test_builder.py").pe
        self.dll = pe(0x8664, True)
        self.payload = self.root / "payload.dll"
        self.payload.write_bytes(self.dll)
        self.lock = build.read(build.HERE / "upstream-lock.json")
        self.item = next(row for row in self.lock["components"] if row["id"] == "mfg")
        self.identity = build.common.file_identity(self.payload)
        self.item["exports_sha256"] = self.identity["exports_sha256"]
        self.item["package_files"][0].update(sha256=self.identity["sha256"], bytes=len(self.dll))
        self.archive = self.root / "mfg.zip"
        self.archive_pin = next(row for row in self.lock["official"]["mfg"]["assets"] if row["name"].endswith(".zip"))
        self.write_archive([("MFGUnlocker.dll", self.dll)])

    def write_archive(self, members):
        with zipfile.ZipFile(self.archive, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in members:
                archive.writestr(name, data)
        self.archive_pin.update(bytes=self.archive.stat().st_size, sha256=build.sha(self.archive))

    def read(self):
        return mfg172.read_archive(self.archive, self.lock, build.common)

    def test_exact_single_x64_dll_is_accepted(self):
        self.assertEqual(self.read(), self.dll)

    def test_archive_hash_mismatch_is_rejected_before_staging(self):
        self.archive.write_bytes(self.archive.read_bytes() + b"changed")
        with self.assertRaisesRegex(RuntimeError, "archive identity"):
            self.read()

    def test_extra_or_unsafe_member_is_rejected_even_with_matching_archive_pin(self):
        for members in ([('MFGUnlocker.dll', self.dll), ('extra.ini', b'x')],
                        [('../MFGUnlocker.dll', self.dll)], [('mfgunlocker.dll', self.dll)]):
            with self.subTest(members=[name for name, _ in members]):
                self.write_archive(members)
                with self.assertRaisesRegex(RuntimeError, "exactly one"):
                    self.read()

    def test_symbolic_link_member_is_rejected(self):
        member = zipfile.ZipInfo("MFGUnlocker.dll")
        member.create_system = 3
        member.external_attr = (stat.S_IFLNK | 0o777) << 16
        self.write_archive([(member, self.dll)])
        with self.assertRaisesRegex(RuntimeError, "regular unencrypted"):
            self.read()

    def test_dll_hash_and_export_contract_are_required(self):
        self.item["package_files"][0]["sha256"] = "0" * 64
        with self.assertRaisesRegex(RuntimeError, "DLL identity"):
            self.read()
        self.item["package_files"][0]["sha256"] = self.identity["sha256"]
        self.item["exports_sha256"] = "a" * 64
        with self.assertRaisesRegex(RuntimeError, "ABI"):
            self.read()

    def test_x86_payload_is_rejected_even_with_updated_hash(self):
        pe = build.load("mfg_test_pe32", build.ROOT / "packaging/v164/test_builder.py").pe
        self.dll = pe(0x14c, True)
        self.item["package_files"][0].update(bytes=len(self.dll), sha256=hashlib.sha256(self.dll).hexdigest())
        self.write_archive([("MFGUnlocker.dll", self.dll)])
        with self.assertRaisesRegex(RuntimeError, "x64"):
            self.read()

    def fixture_package(self):
        tree = self.root / "package"
        (tree / "mfg").mkdir(parents=True)
        (tree / "mfg/MFGUnlocker.dll").write_bytes(b"old dependency")
        rows = []
        for asset in self.item["package_files"]:
            source = asset["path"]
            name = Path(source).name
            route = "MFGUnlocker.asi" if name.endswith(".dll") else "MFGUnlocker-" + name
            rows.append(dict(source=source, scope="runtime", path="OptiScaler/plugins/" + route,
                             selector="", architecture="x64" if name.endswith(".dll") else "data"))
        catalog = dict(components=[dict(id="mfg", version="1.7.1", abi="MFG1.7.0",
                                       requires=dict(xefg="XeFG1.3", xell="XeLL1.3"), files=rows)])
        manifest = dict(runtime=[dict(source=row["source"], destination=row["path"], sha256="old") for row in rows])
        return tree, catalog, manifest

    def test_staging_updates_bytes_and_hashes_but_preserves_routes_and_abi(self):
        tree, catalog, manifest = self.fixture_package()
        before = copy.deepcopy(catalog)
        record = mfg172.stage(self.archive, tree, catalog, manifest, self.lock, build.common)
        self.assertEqual((tree / "mfg/MFGUnlocker.dll").read_bytes(), self.dll)
        self.assertEqual(record["version"], "1.7.2")
        self.assertTrue(record["archive_supplied"])
        for prior, after in zip(before["components"][0]["files"], catalog["components"][0]["files"]):
            for field in ("source", "scope", "path", "selector", "architecture"):
                self.assertEqual(after[field], prior[field])
        self.assertEqual(catalog["components"][0]["abi"], "MFG1.7.0")
        mfg172.verify(tree, catalog, manifest, record, self.lock, build.common)
        (tree / "mfg/NOTICE.md").write_bytes(b"changed notice")
        with self.assertRaisesRegex(RuntimeError, "payload identity"):
            mfg172.verify(tree, catalog, manifest, record, self.lock, build.common)

    def test_absent_archive_cannot_silently_keep_old_dll(self):
        tree, catalog, manifest = self.fixture_package()
        with self.assertRaisesRegex(RuntimeError, "--mfg"):
            mfg172.stage(None, tree, catalog, manifest, self.lock, build.common)

    def test_changed_destination_is_rejected(self):
        tree, catalog, manifest = self.fixture_package()
        catalog["components"][0]["files"][0]["path"] = "MFGUnlocker.dll"
        with self.assertRaisesRegex(RuntimeError, "route"):
            mfg172.stage(self.archive, tree, catalog, manifest, self.lock, build.common)

    def test_source_notice_tampering_is_rejected(self):
        tree, catalog, manifest = self.fixture_package()
        source = self.root / "source/notices/mfg"
        source.mkdir(parents=True)
        (source / "NOTICE.md").write_bytes(b"different source notice")
        with patch.object(mfg172, "HERE", self.root / "source"):
            with self.assertRaisesRegex(RuntimeError, "source notice"):
                mfg172.stage(self.archive, tree, catalog, manifest, self.lock, build.common)


if __name__ == "__main__":
    unittest.main(verbosity=2)
