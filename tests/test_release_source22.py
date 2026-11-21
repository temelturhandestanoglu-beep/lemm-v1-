#!/usr/bin/env python3
"""2.2 release identity, installer byte pins and evidence rejection boundaries."""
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


class Release22(unittest.TestCase):
    def setUp(self):
        path = ROOT / "packaging/v22/build.py"
        self.assertTrue(path.is_file(), "2.2 release builder is missing")
        self.builder = load("release22_under_test", path)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tree = Path(temporary.name)

    def test_current_and_historical_version_gates_remain_exact(self):
        self.assertEqual(self.builder.release_version(), "2.2.0")
        self.assertEqual(self.builder.RELEASE_BUILD, "candidate.1")
        header = self.tree / "resource.h"
        header.write_text('#define VER_FORK_VERSION "2.1.0"\n')
        with self.assertRaisesRegex(RuntimeError, "exactly 2.2.0"):
            self.builder.release_version(header)
        previous = load("release21_exact_gate", ROOT / "packaging/v21/build.py")
        self.assertEqual(previous.release_version(header), "2.1.0")
        with self.assertRaisesRegex(RuntimeError, "exactly 2.1.0"):
            previous.release_version()

    def test_installer_selection_patch_matches_actual_22_bytes(self):
        folder = self.tree / "installer/h024"
        folder.mkdir(parents=True)
        fixtures = ROOT / "packaging/v20/tests/fixtures"
        for name in ("assets.ps1", "components.ps1"):
            shutil.copyfile(fixtures / ("base164-" + name), folder / name)
        self.builder.patch_installer_model_aliases(self.tree)
        record = self.builder.patch_installer_model_selection(self.tree)
        path = folder / "components.ps1"
        path.write_bytes(path.read_bytes().replace(b"1.6.4", b"2.2.0"))
        self.assertEqual(sha(path), "8a937a0df1a73069bb562a4694d2e1be9ea6930d50f6d9a9066b400f4ff49231")
        evidence = self.tree / "evidence/2.2.0/installer-model-selection.patch.json"
        evidence.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "packaging/v22/installer-model-selection.patch.json", evidence)
        self.builder.verify_model_selection(self.tree, record)
        path.write_bytes(path.read_bytes().replace(b"2.2.0", b"2.1.0"))
        with self.assertRaisesRegex(RuntimeError, "Model selection packaged target differs"):
            self.builder.verify_model_selection(self.tree, record)

    def test_cpu_gate_rejects_old_version_and_modified_log(self):
        workflow = self.tree / "workflow.yml"
        workflow.write_text("jobs:\n  test:\n    steps:\n      - name: real test\n        run: |\n          exit 0\n")
        script, log = self.tree / "01.sh", self.tree / "01.log"
        script.write_text("exit 0\n")
        log.write_text("actual execution\n")
        revision, snapshot = "a" * 40, "b" * 64
        report = dict(schema=1, version="2.1.0", passed=True, fixture=False,
                      source_commit=revision, source_unchanged=True, source_manifest_sha256=snapshot,
                      source_manifest_sha256_after=snapshot, workflow_sha256=sha(workflow),
                      steps=[dict(name="real test", exit=0, script=script.name, script_sha256=sha(script),
                                  log=log.name, log_sha256=sha(log))])

        def verify():
            self.builder.validate_cpu_report(report, revision, self.tree,
                                             expected_source_digest=snapshot, workflow=workflow)

        with self.assertRaisesRegex(RuntimeError, "CPU report release version differs"):
            verify()
        report["version"] = "2.2.0"
        verify()
        log.write_text("replaced after execution\n")
        with self.assertRaisesRegex(RuntimeError, "CPU evidence file changed"):
            verify()

    def test_relabelled_21_upgrade_input_is_rejected(self):
        installer = load("release22_installer_preflight_test", ROOT / "packaging/v22/test_install.py")
        target = self.tree / "installer/release-manifest.json"
        target.parent.mkdir(parents=True)
        target.write_text('{"version":"2.1.0","release_build":"recovery.1","package_kind":"full"}')
        with self.assertRaisesRegex(RuntimeError, "2.1.0 upgrade baseline identity differs"):
            installer.verify_base21(self.tree)

    def test_nr_export_extension_requires_the_pinned_base(self):
        catalog = {"components": [{"files": [
            {"source": self.builder.ROUTES["nr-runtime"], "exports_sha256": "0" * 64}
        ]}]}
        with self.assertRaisesRegex(RuntimeError, "NR baseline export contract differs"):
            self.builder.catalog_with_idle_exports(catalog)
        catalog["components"][0]["files"][0]["exports_sha256"] = \
            "29b5e51d178982de1a38952548e729d7875e5f1b844503802276e5bc468f6966"
        updated = self.builder.catalog_with_idle_exports(catalog)
        self.assertEqual(updated["components"][0]["files"][0]["exports_sha256"],
                         "ddf0fa03926d8bb339b0a1313deba31d38aa7a1a22ea4bac8ea93ce44b751269")
        self.assertEqual(catalog["components"][0]["files"][0]["exports_sha256"],
                         "29b5e51d178982de1a38952548e729d7875e5f1b844503802276e5bc468f6966")


if __name__ == "__main__":
    unittest.main(verbosity=2)
