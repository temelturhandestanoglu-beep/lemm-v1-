#!/usr/bin/env python3
"""2.0 release contracts: real archive parsing, file updates and evidence rejection."""
import copy
import hashlib
import importlib.util
import json
import shutil
from pathlib import Path
import tempfile
import unittest
import zipfile

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("release20_under_test", HERE / "build.py")
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)


class Release20(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def make_archive(self, members=None):
        members = members or {"A/provider.dat": b"new provider", "README.txt": b"upstream notice"}
        archive = self.root / "addon.zip"
        with zipfile.ZipFile(archive, "w") as z:
            for name, data in members.items():
                z.writestr(name, data)
        rows = [dict(source="anr-addon/" + name, destination="OptiScaler/custom/Apex Neural Rendering FG/dlssg/" + name,
                     sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), artifact="anr")
                for name, data in members.items()]
        lock = dict(schema=1, artifact=dict(id="anr", version="V.B20", extract_to="anr-addon",
                    sha256=builder.sha(archive), bytes=archive.stat().st_size), files=rows, licenses=[])
        return archive, lock, members

    def test_current_version_and_baseline_pins(self):
        self.assertEqual(builder.VERSION, "2.0.0")
        self.assertEqual(builder.BASE_VERSION, "1.6.4")
        self.assertEqual(builder.RELEASE_BUILD, "candidate.1")
        header = self.root / "resource.h"
        header.write_text('#define VER_FORK_VERSION "2.0.0"\n')
        self.assertEqual(builder.release_version(header), "2.0.0")
        header.write_text('#define VER_FORK_VERSION "1.6.4"\n')
        with self.assertRaises(Exception):
            builder.release_version(header)

    def test_provider_archive_checks_every_asset(self):
        archive, lock, members = self.make_archive()
        assets = builder.read_provider_archive(archive, lock)
        self.assertEqual(assets, {row["destination"]: members[row["source"].removeprefix("anr-addon/")]
                                 for row in lock["files"]})
        for key, bad in (("sha256", "0" * 64), ("bytes", 12345)):
            changed = copy.deepcopy(lock)
            changed["files"][0][key] = bad
            with self.subTest(key=key), self.assertRaises(Exception):
                builder.read_provider_archive(archive, changed)

    def test_provider_archive_rejects_missing_or_unexpected_payload(self):
        archive, lock, _ = self.make_archive()
        changed = copy.deepcopy(lock)
        changed["files"][0]["source"] = "anr-addon/missing.nrx"
        with self.assertRaises(Exception):
            builder.read_provider_archive(archive, changed)
        changed = copy.deepcopy(lock)
        changed["files"].pop()
        with self.assertRaises(Exception):
            builder.read_provider_archive(archive, changed)

    def test_provider_archive_rejects_paths_case_collisions_and_tampering(self):
        for members in ({"../escape": b"bad"}, {"A": b"a", "a": b"b"}):
            archive, lock, _ = self.make_archive(members)
            with self.assertRaises(Exception):
                builder.read_provider_archive(archive, lock)
        archive, lock, _ = self.make_archive()
        with archive.open("ab") as f:
            f.write(b"tampered")
        with self.assertRaises(Exception):
            builder.read_provider_archive(archive, lock)

    def test_provider_whole_set_update_adds_new_routes_and_removes_only_old_managed(self):
        tree = self.root / "package"
        tree.mkdir()
        prefix = "OptiScaler/custom/Apex Neural Rendering FG/dlssg/"
        old_names = [prefix + "old.dat", prefix + "keep.ini"]
        old_rows = []
        for name in old_names:
            path = tree / "bundled" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"old bytes")
            old_rows.append(dict(scope="runtime", path=name, source="bundled/" + name, selector="",
                                 **builder.common.file_identity(path)))
        sentinel = tree / "unrelated-user.bin"
        sentinel.write_bytes(b"unchanged")
        catalog = {"components": [{"id": "anr", "version": "V.B18", "files": old_rows}]}
        manifest = {"runtime": [dict(source=r["source"], destination=r["path"], sha256=r["sha256"]) for r in old_rows]}
        data = {prefix + "keep.ini": b"new defaults", prefix + "new.nrx": b"new program"}
        lock = {"artifact": {"id": "anr", "version": "V.B20"}, "files": [
            dict(destination=name, source="anr-addon/" + Path(name).name, artifact="anr",
                 sha256=hashlib.sha256(payload).hexdigest(), bytes=len(payload))
            for name, payload in data.items()], "licenses": []}
        builder.stage_provider(tree, catalog, manifest, lock, data)
        self.assertEqual(catalog["components"][0]["version"], "V.B20")
        self.assertEqual({r["destination"] for r in manifest["runtime"]}, set(data))
        self.assertFalse((tree / "bundled" / old_names[0]).exists())
        self.assertEqual(sentinel.read_bytes(), b"unchanged")
        for name, payload in data.items():
            self.assertEqual((tree / "bundled" / name).read_bytes(), payload)
        self.assertEqual({r["path"] for r in catalog["components"][0]["files"]}, set(data))

    def test_provider_update_rejects_dirty_baseline_before_any_write(self):
        tree = self.root / "package"
        path = tree / "bundled/provider.dat"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"unexpected")
        catalog = {"components": [{"id": "anr", "version": "V.B18", "files": [
            dict(path="provider.dat", source="bundled/provider.dat", sha256="0"*64)]}]}
        before = path.read_bytes()
        with self.assertRaises(Exception):
            builder.stage_provider(tree, catalog, {"runtime": []},
                                   {"artifact": {"id": "anr", "version": "V.B20"}, "files": [], "licenses": []}, {})
        self.assertEqual(path.read_bytes(), before)

    def test_baseline_identity_rejects_unpinned_manifest(self):
        (self.root / "installer").mkdir()
        (self.root / "installer/release-manifest.json").write_text("{}")
        (self.root / "installer/critical-files.txt").write_text("")
        with self.assertRaises(Exception):
            builder.verify_base(self.root)

    def test_installer_patch_rejects_unknown_or_linked_transaction_without_writing(self):
        path = self.root / "installer/h024/transaction.ps1"
        path.parent.mkdir(parents=True)
        original = b"function Invoke-H024 { # unknown engine }\n"
        path.write_bytes(original)
        with self.assertRaises(Exception):
            builder.patch_installer_user_files(self.root)
        self.assertEqual(path.read_bytes(), original)
        target = path.with_name("external.ps1")
        path.rename(target)
        path.symlink_to(target)
        with self.assertRaises(Exception):
            builder.patch_installer_user_files(self.root)
        self.assertEqual(target.read_bytes(), original)

    def test_model_alias_patch_uses_exact_delivered_assets_and_rejects_tampering(self):
        path = self.root / "installer/h024/assets.ps1"
        path.parent.mkdir(parents=True)
        original = (HERE / "tests/fixtures/base164-assets.ps1").read_bytes()
        path.write_bytes(original + b"\n# unexpected change\n")
        with self.assertRaises(Exception):
            builder.patch_installer_model_aliases(self.root)
        self.assertFalse(path.with_name("model-aliases.ps1").exists())
        path.write_bytes(original)
        record = builder.patch_installer_model_aliases(self.root)
        self.assertEqual(record["base_sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual(record["patched_sha256"], builder.read(HERE / "installer-model-aliases.patch.json")["patched_sha256"])
        self.assertEqual((self.root / "Tarihsel/1.6.4/installer/h024/assets.ps1").read_bytes(), original)
        self.assertEqual(path.with_name("model-aliases.ps1").read_bytes(), (HERE / "installer-model-aliases.ps1").read_bytes())
        with self.assertRaises(Exception):
            builder.patch_installer_model_aliases(self.root)

    def test_selection_patch_preflights_both_scripts_before_writing(self):
        directory = self.root / "installer/h024"
        directory.mkdir(parents=True)
        for target in ("assets", "components"):
            (directory / (target + ".ps1")).write_bytes((HERE / ("tests/fixtures/base164-" + target + ".ps1")).read_bytes())
        builder.patch_installer_model_aliases(self.root)
        assets, components = directory / "assets.ps1", directory / "components.ps1"
        original_assets, original_components = assets.read_bytes(), components.read_bytes()
        components.write_bytes(original_components + b"# modified")
        with self.assertRaises(Exception):
            builder.patch_installer_model_selection(self.root)
        self.assertEqual(assets.read_bytes(), original_assets)
        self.assertFalse((directory / "model-selection.ps1").exists())
        components.write_bytes(original_components)
        record = builder.patch_installer_model_selection(self.root)
        self.assertEqual(record["targets"]["installer/h024/assets.ps1"]["patched_sha256"], builder.sha(assets))
        self.assertEqual(record["targets"]["installer/h024/components.ps1"]["patched_sha256"], builder.sha(components))
        self.assertEqual(record["helper_sha256"], builder.sha(directory / "model-selection.ps1"))

        components.write_bytes(components.read_bytes().replace(b"1.6.4", b"2.0.0"))
        evidence = self.root / "evidence/2.0.0" / builder.SELECTION_SPEC.name
        evidence.parent.mkdir(parents=True)
        shutil.copyfile(builder.SELECTION_SPEC, evidence)
        builder.verify_model_selection(self.root, record)
        for target in (assets, components, evidence, directory / "model-selection.ps1"):
            with self.subTest(target=target.name):
                packaged = target.read_bytes()
                target.write_bytes(packaged + b"changed")
                with self.assertRaises(Exception):
                    builder.verify_model_selection(self.root, record)
                target.write_bytes(packaged)

    def test_cpu_evidence_rejects_absent_changed_or_failed_steps(self):
        workflow = self.root / "workflow.yml"
        workflow.write_text("jobs:\n  test:\n    steps:\n      - name: real test\n        run: |\n          exit 0\n")
        script = self.root / "01.sh"
        script.write_text("exit 0\n")
        log = self.root / "01.log"
        log.write_text("actual output\n")
        report = dict(passed=True, source_commit="a"*40, source_unchanged=True,
                      source_manifest_sha256="c"*64, source_manifest_sha256_after="c"*64,
                      workflow_sha256=builder.sha(workflow),
                      steps=[dict(name="real test", exit=0, script="01.sh", script_sha256=builder.sha(script),
                                  log="01.log", log_sha256=builder.sha(log))])
        builder.validate_cpu_report(report, "a"*40, self.root, expected_source_digest="c"*64, workflow=workflow)
        for change in ("absent", "failed", "wrong-source", "changed-script", "changed-log", "wrong-manifest", "source-mutated"):
            changed = copy.deepcopy(report)
            if change == "absent": changed["steps"] = []
            if change == "failed": changed["steps"][0]["exit"] = 1
            if change == "wrong-source": changed["source_commit"] = "b"*40
            if change == "changed-script": changed["steps"][0]["script_sha256"] = "0"*64
            if change == "changed-log": changed["steps"][0]["log_sha256"] = "0"*64
            if change == "wrong-manifest": changed["source_manifest_sha256"] = "d"*64
            if change == "source-mutated": changed["source_manifest_sha256_after"] = "d"*64
            with self.subTest(change=change), self.assertRaises(Exception):
                builder.validate_cpu_report(changed, "a"*40, self.root, expected_source_digest="c"*64, workflow=workflow)


if __name__ == "__main__":
    unittest.main(verbosity=2)
