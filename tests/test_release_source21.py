#!/usr/bin/env python3
"""Historical recovery release identity and installer/CPU evidence boundaries."""
import hashlib
import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


Identity = load("release21_source_identity_cases", ROOT / "tests/test_release_source163.py").Identity


class Release21(unittest.TestCase):
    def setUp(self):
        path = ROOT / "packaging/v21/build.py"
        self.assertTrue(path.is_file(), "2.1 recovery package builder is missing")
        self.builder = load("release21_under_test", path)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tree = Path(temp.name)

    def test_current_version_and_historical_builder_are_independent(self):
        header = self.tree / "resource.h"
        header.write_text('#define VER_FORK_VERSION "2.1.0"\n')
        self.assertEqual(self.builder.release_version(header), "2.1.0")
        self.assertEqual(self.builder.RELEASE_BUILD, "recovery.1")
        header.write_text('#define VER_FORK_VERSION "2.0.0"\n')
        with self.assertRaisesRegex(RuntimeError, "exactly 2.1.0"):
            self.builder.release_version(header)
        old = load("release20_version_control", ROOT / "packaging/v20/build.py")
        self.assertEqual(old.release_version(header), "2.0.0")

    def test_selected_models_have_pinned_21_installer_bytes(self):
        folder = self.tree / "installer/h024"
        folder.mkdir(parents=True)
        fixtures = ROOT / "packaging/v20/tests/fixtures"
        for name in ("assets.ps1", "components.ps1"):
            shutil.copyfile(fixtures / ("base164-" + name), folder / name)

        self.builder.patch_installer_model_aliases(self.tree)
        record = self.builder.patch_installer_model_selection(self.tree)
        components = folder / "components.ps1"
        components.write_bytes(components.read_bytes().replace(b"1.6.4", b"2.1.0"))
        self.assertEqual(sha(components), "62889f5dde996b81e7a11e5405a4b712be4256ba81bb3d9f59cf6bd965398d20")
        self.assertEqual(record["targets"]["installer/h024/components.ps1"]["packaged_sha256"], sha(components))
        evidence = self.tree / "evidence/2.1.0/installer-model-selection.patch.json"
        evidence.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "packaging/v21/installer-model-selection.patch.json", evidence)
        self.builder.verify_model_selection(self.tree, record)

        components.write_bytes(components.read_bytes().replace(b"2.1.0", b"2.0.0"))
        with self.assertRaisesRegex(RuntimeError, "Model selection packaged target differs"):
            self.builder.verify_model_selection(self.tree, record)

    def test_cpu_gate_rejects_old_release_evidence_and_changed_logs(self):
        workflow = self.tree / "workflow.yml"
        workflow.write_text("jobs:\n  test:\n    steps:\n      - name: real test\n        run: |\n          exit 0\n")
        script, log = self.tree / "01.sh", self.tree / "01.log"
        script.write_text("exit 0\n")
        log.write_text("actual output\n")
        revision, snapshot = "a" * 40, "b" * 64
        report = dict(schema=1, version="2.0.0", passed=True, fixture=False,
                      source_commit=revision, source_unchanged=True, source_manifest_sha256=snapshot,
                      source_manifest_sha256_after=snapshot, workflow_sha256=sha(workflow),
                      steps=[dict(name="real test", exit=0, script=script.name, script_sha256=sha(script),
                                  log=log.name, log_sha256=sha(log))])

        def verify():
            self.builder.validate_cpu_report(report, revision, self.tree, expected_source_digest=snapshot,
                                             workflow=workflow)

        with self.assertRaisesRegex(RuntimeError, "CPU report release version differs"):
            verify()
        report["version"] = "2.1.0"
        verify()
        log.write_text("changed after execution\n")
        with self.assertRaisesRegex(RuntimeError, "CPU evidence file changed"):
            verify()


if __name__ == "__main__":
    unittest.main(verbosity=2)
