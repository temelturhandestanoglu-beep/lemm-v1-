#!/usr/bin/env python3
"""Exercise the pinned baseline and B20-to-B20 installer preflight."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import test_install


class UpgradePreflight(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.current = Path(temp.name) / "current"
        self.baseline = Path(temp.name) / "baseline"
        self.lock = dict(artifact=dict(version="V.B20"), files=[], notices=[])
        for group, count in (("files", 30), ("notices", 2)):
            for index in range(count):
                relative = f"anr/{group}/{index}.bin"
                data = f"{group}:{index}".encode()
                row = dict(destination=relative, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
                self.lock[group].append(row)
                for root in (self.current, self.baseline):
                    target = root / "bundled" / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)

    def test_complete_b20_pair_is_preserved(self):
        record = test_install.verify_preserved_anr(self.current, self.baseline, self.lock)
        self.assertEqual(record["previous_version"], "V.B20")
        self.assertEqual(record["added_runtime_files"], 0)
        self.assertEqual(record["files"], 32)
        self.assertTrue(record["whole_set_verified"])

    def test_identical_but_tampered_b20_notice_is_rejected(self):
        for root in (self.current, self.baseline):
            (root / "bundled/anr/notices/0.bin").write_bytes(b"notices:X")
        with self.assertRaisesRegex(RuntimeError, "ANR B20 file changed or missing"):
            test_install.verify_preserved_anr(self.current, self.baseline, self.lock)

    def test_missing_b20_baseline_asset_is_rejected(self):
        (self.baseline / "bundled/anr/files/2.bin").unlink()
        with self.assertRaisesRegex(RuntimeError, "ANR B20 file changed or missing"):
            test_install.verify_preserved_anr(self.current, self.baseline, self.lock)

    def test_relabelled_20_baseline_is_rejected(self):
        target = self.baseline / "installer/release-manifest.json"
        target.parent.mkdir(parents=True)
        target.write_text('{"version": "2.0.0", "release_build": "candidate.1", "package_kind": "full"}')
        with self.assertRaisesRegex(RuntimeError, "2.0.0 upgrade baseline identity differs"):
            test_install.verify_base20(self.baseline)

    def test_relabelled_c4_baseline_is_rejected(self):
        target = self.baseline / "installer/release-manifest.json"
        target.parent.mkdir(parents=True)
        target.write_text('{"version":"2.2.0","release_build":"candidate.4","package_kind":"full"}')
        with self.assertRaisesRegex(RuntimeError, "candidate.4 upgrade baseline identity differs"):
            test_install.verify_base22(self.baseline)

    def test_c4_gate_checks_release_and_source_after_the_seal(self):
        builder = test_install.builder
        for build, revision in (("candidate.4", test_install.BASE22_REVISION),
                                ("candidate.3", test_install.BASE22_REVISION),
                                ("candidate.4", "a" * 40)):
            with self.subTest(build=build, revision=revision):
                builder.legacy.seal(self.baseline, dict(version="2.2.0", release_build=build,
                                    source_revision=revision, package_kind="full", runtime=[]))
                pins = {name: builder.sha(self.baseline / name) for name in test_install.BASE22_PINS}
                with patch.object(test_install, "BASE22_PINS", pins):
                    if build == "candidate.4" and revision == test_install.BASE22_REVISION:
                        test_install.verify_base22(self.baseline)
                    else:
                        with self.assertRaisesRegex(RuntimeError, "candidate.4 upgrade baseline release differs"):
                            test_install.verify_base22(self.baseline)

    def test_relabelled_23_baseline_is_rejected(self):
        self.assertTrue(hasattr(test_install, "verify_base23"), "2.3.0 upgrade gate is missing")
        target = self.baseline / "installer/release-manifest.json"
        target.parent.mkdir(parents=True)
        target.write_text('{"version":"2.3.0","release_build":"final","package_kind":"full"}')
        with self.assertRaisesRegex(RuntimeError, "2.3.0 final upgrade baseline identity differs"):
            test_install.verify_base23(self.baseline)

    def test_23_gate_rejects_wrong_source_build_or_package_kind_after_valid_seal(self):
        self.assertTrue(hasattr(test_install, "verify_base23"), "2.3.0 upgrade gate is missing")
        builder = test_install.builder
        expected = "a0674f5098cbf20cd5b397abcad5d9c543c1c973"
        for build, revision, kind in (("final", expected, "full"),
                                       ("home-test", expected, "full"),
                                       ("final", "a" * 40, "full"),
                                       ("final", expected, "patch")):
            with self.subTest(build=build, revision=revision, kind=kind):
                builder.legacy.seal(self.baseline, dict(version="2.3.0", release_build=build,
                                    source_revision=revision, package_kind=kind, runtime=[]))
                pins = {name: builder.sha(self.baseline / name) for name in test_install.BASE23_PINS}
                with patch.object(test_install, "BASE23_PINS", pins):
                    if (build, revision, kind) == ("final", expected, "full"):
                        test_install.verify_base23(self.baseline)
                    else:
                        with self.assertRaisesRegex(RuntimeError, "2.3.0 final upgrade baseline release differs"):
                            test_install.verify_base23(self.baseline)

    def test_23_upgrade_requires_new_core_and_preserves_complete_provider_set(self):
        self.assertTrue(hasattr(test_install, "verify_upgrade23"), "2.3.0 upgrade preflight is missing")
        builder = test_install.builder
        pe = builder.load("upgrade23_fixture_pe", builder.ROOT / "packaging/v164/test_builder.py").pe(0x8664, True)
        for root in (self.current, self.baseline):
            core = root / "opennr/OptiScaler.dll"
            core.parent.mkdir(parents=True)
            core.write_bytes(pe + b"previous full release core")
        builder.legacy.seal(self.baseline, dict(version="2.3.0", release_build="final",
                            source_revision="a0674f5098cbf20cd5b397abcad5d9c543c1c973",
                            package_kind="full", runtime=[]))
        pins = {name: builder.sha(self.baseline / name) for name in test_install.BASE23_PINS}
        with patch.object(test_install, "BASE23_PINS", pins):
            with self.assertRaisesRegex(RuntimeError, "newly built core"):
                test_install.verify_upgrade23(self.current, self.baseline, self.lock)
            (self.current / "opennr/OptiScaler.dll").write_bytes(pe + b"fresh 2.3.1 build")
            record = test_install.verify_upgrade23(self.current, self.baseline, self.lock)
            self.assertTrue(record["core_changed"])
            self.assertEqual(record["baseline_release_build"], "final")
            self.assertEqual(record["files"], 32)
            self.assertEqual(record["added_runtime_files"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
