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


if __name__ == "__main__":
    unittest.main(verbosity=2)
