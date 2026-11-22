#!/usr/bin/env python3
"""Assemble the 2.3.1 final from one clean source revision."""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

if __name__ == "__main__":
    sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SHARED = HERE.parent / "v20"
RECOVERY_DOCS = ROOT / "docs/releases/2.3.1"
RECOVERY_NOTES = ("SOURCE-RECOVERY.md", "KNOWN-LIMITATIONS.md", "2.3.1-YENILIKLER.md",
                  "FG-UYUMLULUK.md", "DANIEL-KURULUM.md")
SELECTION_SPEC = HERE / "installer-model-selection.patch.json"
DEPENDENCY_LOCK = HERE / "upstream-lock.json"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# A private module instance lets 2.3 reuse the exact archive, source, ABI,
# and installer patch gates. Independent 2.0 imports keep their own defaults.
release = load("release231_identity", HERE / "release_identity.py")
daniel_setup = load("release231_daniel_setup", HERE / "daniel_setup.py")
mfg172 = load("release231_mfg172", HERE / "mfg172.py")
VERSION, RELEASE_BUILD = release.VERSION, release.RELEASE_BUILD
EVIDENCE = Path("evidence") / VERSION
identity = load("release231_source_identity", ROOT / "packaging/h025/rebuild/source_identity.py")
release20 = load("release231_shared_contracts", SHARED / "build.py")
legacy = release20.legacy
legacy.VERSION, legacy.RELEASE_BUILD = VERSION, RELEASE_BUILD
release20.VERSION, release20.SELECTION_SPEC = VERSION, SELECTION_SPEC
common = release20.common
sha, read, write, require = common.sha, common.read, common.write, common.require
BASE_VERSION = release20.BASE_VERSION
BASE_REVISION = release20.BASE_REVISION
BASE_PACKAGE_SHA256 = release20.BASE_PACKAGE_SHA256
BASE_MANIFEST_SHA256 = release20.BASE_MANIFEST_SHA256
BASE_CRITICAL_SHA256 = release20.BASE_CRITICAL_SHA256
ROUTES = release20.ROUTES
verify_base = release20.verify_base
notice_rows = release20.notice_rows
read_provider_archive = release20.read_provider_archive
stage_provider = release20.stage_provider
apply_verified_dependency_metadata = release20.apply_verified_dependency_metadata
patch_installer_model_aliases = release20.patch_installer_model_aliases
patch_installer_model_selection = release20.patch_installer_model_selection

USER_PRESERVATION = {
    "base_sha256": release20.BASE_TRANSACTION_SHA256,
    "helper_sha256": "e1ab10ebd9a1a012f9a689d3d5e4f51c96aaa7359fbcdcc489d2baceb3b83a0c",
    "pre_version_label_sha256": "ad13ec69933a1de18bc7e6f08c63796b902725df9faece8cef60568b93034501",
    "packaged_sha256": "b3e0fc17db51b76e2f87aa919863dd2e4f21d2e53120bc2310f31056a2011d74",
    "scope": "Retain private models and latest user settings on undo/uninstall",
}

NR_BASE_EXPORTS = "29b5e51d178982de1a38952548e729d7875e5f1b844503802276e5bc468f6966"
# Existing ordinals 1..7 are unchanged; MochizukiNrReleaseIdle is ordinal 8.
NR_IDLE_EXPORTS = "ddf0fa03926d8bb339b0a1313deba31d38aa7a1a22ea4bac8ea93ce44b751269"


def release_version(header=None, *, snapshot=None):
    return release.require_release_header(header or ROOT / release.RESOURCE, snapshot)


def frozen_source_snapshot(repo):
    repo = repo.resolve()
    require((repo / '.git').exists(), 'Installer verification requires the frozen Git worktree')
    require(not subprocess.check_output(['git', '-C', str(repo), 'status', '--porcelain=v1', '--untracked-files=all']),
            'Installer verification source worktree must be clean')
    snapshot = identity.source_snapshot(repo)
    release.require_release_header(repo / release.RESOURCE, snapshot)
    return snapshot


def validate_core_version(data):
    label = VERSION + ' ' + RELEASE_BUILD
    require(('Lemmylevni ' + label + '\0').encode('ascii') in data, 'core candidate menu title differs')
    require(b'Lemmylevni 1.4.0' not in data, 'obsolete live menu title remains')
    # ProductVersion is a UTF-16 VERSIONINFO String with an aligned value after its key.
    version_entry = ('ProductVersion\0' + label + '-lemmylevni (').encode('utf-16-le')
    pe_offset, = struct.unpack_from('<I', data, 0x3c)
    section_count, = struct.unpack_from('<H', data, pe_offset + 6)
    optional_size, = struct.unpack_from('<H', data, pe_offset + 20)
    sections = pe_offset + 24 + optional_size
    for offset in range(sections, sections + 40 * section_count, 40):
        if data[offset:offset + 8] != b'.rsrc\0\0\0':
            continue
        size, start = struct.unpack_from('<II', data, offset + 16)
        if start + size <= len(data) and version_entry in data[start:start + size]:
            return
    raise RuntimeError('core candidate ProductVersion differs')


# collect_builds calls this gate through its private historical helper instance.
legacy.validate_core_version = validate_core_version


def validate_match_shader(binary, report):
    recipe = load("release231_match_identity", legacy.ROOT / "tools/build-f5-smooth-shader.py")
    shader, bytecode = recipe.read_checked(legacy.ROOT, "Match")
    verified = report.get("f5_match_shader", {})
    require(all(verified.get(key) is True for key in ("passed", "shader_compiled", "source_unchanged"))
            and all(verified.get(key) == shader[key] for key in
                    ("profile", "entrypoint", "bytecode_sha256", "bytes", "compiler"))
            and bytecode in Path(binary).read_bytes(), "core Match shader was not recompiled and linked")


_historical_validate_binary = legacy.validate_binary


def validate_binary(binary, report, revision, role, expected_sources, *, baseline_exports=None):
    result = _historical_validate_binary(binary, report, revision, role, expected_sources,
                                         baseline_exports=baseline_exports)
    if role == "core":
        validate_match_shader(binary, report)
    return result


# This private v23 helper instance retains the existing Smooth and six-component
# checks, then adds Match. Historical v20/v21/v22 imports keep their own gates.
legacy.validate_binary = validate_binary


def catalog_with_idle_exports(catalog):
    updated = copy.deepcopy(catalog)
    rows = [row for component in updated["components"] for row in component["files"]
            if row["source"] == ROUTES["nr-runtime"]]
    require(len(rows) == 1 and rows[0]["exports_sha256"] == NR_BASE_EXPORTS,
            "NR baseline export contract differs")
    rows[0]["exports_sha256"] = NR_IDLE_EXPORTS
    return updated


def validate_cpu_report(report, revision, evidence_dir, *, expected_source_digest, workflow=None):
    require(report.get("schema") == 1 and report.get("version") == VERSION, "CPU report release version differs")
    release20.validate_cpu_report(report, revision, evidence_dir, expected_source_digest=expected_source_digest,
                                  workflow=workflow)


def patch_installer_user_files(tree):
    helper = SHARED / "installer-user-files.ps1"
    require(helper.is_file() and not helper.is_symlink() and sha(helper) == USER_PRESERVATION["helper_sha256"],
            "Installer preservation helper identity differs")
    record = release20.patch_installer_user_files(tree)
    require(record == {key: value for key, value in USER_PRESERVATION.items() if key != "packaged_sha256"},
            "Installer preservation patch identity differs")
    return record


def verify_user_preservation(tree, record):
    require(record == USER_PRESERVATION
            and sha(tree / "installer/h024/transaction.ps1") == USER_PRESERVATION["packaged_sha256"],
            "Installer preservation provenance differs")


def verify_model_selection(tree, record):
    spec = read(SELECTION_SPEC)
    expected = release20.selection_provenance(spec)
    require(record == expected and sha(tree / EVIDENCE / SELECTION_SPEC.name) == expected["patch_spec_sha256"]
            and sha(tree / spec["helper"]["destination"]) == expected["helper_sha256"],
            "Model selection helper/spec provenance differs")
    for name, target in expected["targets"].items():
        require(sha(tree / name) == target["packaged_sha256"], "Model selection packaged target differs: " + name)


def verify_report_copy(path, canonical):
    # Compare JSON values with their types (Python's True == 1).
    require(path.is_file() and json.dumps(read(path), sort_keys=True) == json.dumps(canonical, sort_keys=True),
            "Evidence report missing or different: " + path.name)


def verify_package(tree, expected_snapshot, anr_lock):
    revision = expected_snapshot['revision']
    manifest = legacy.verify_seal(tree)
    info = read(tree / "BUILD-INFO.json")
    catalog = read(tree / "installer/components.json")
    require(info == read(tree / "installer/h024/payload.json"), "Installer payload provenance differs")
    daniel_setup.verify(tree, info.get("daniel_integration", {}).get("setup_companion"))
    require(info["daniel_integration"]["runtime_bundled"] is False
            and info["daniel_integration"]["user_runtime_updated"] is False,
            "Optional vendor setup cannot claim an installed Daniel runtime")
    require(manifest["version"] == info["product_version"] == VERSION
            and manifest["release_build"] == info["release_build"] == RELEASE_BUILD
            and manifest["package_kind"] == "full" and info.get("original_21_tree_verified") is False,
            "2.3.1 release identity differs")
    require(info.get("runtime_rows") == len(manifest["runtime"]), "Runtime inventory count differs")
    require(manifest.get("base_package_sha256") == manifest.get("base_release_package_sha256")
            == info.get("base_package_sha256") == info.get("installer_base_package_sha256")
            == info.get("base_release_package_sha256") == BASE_PACKAGE_SHA256,
            "Immediate baseline package identities differ")
    require(sha(tree / "Licenses/Mochizuki/LICENSE.txt") == sha(ROOT / "third_party/mochizuki/LICENSE"),
            "Mochizuki source license is absent or differs from binary distribution notice")
    for name in RECOVERY_NOTES:
        require(sha(tree / name) == sha(RECOVERY_DOCS / name), "Recovery note identity differs: " + name)
    require(manifest["source_revision"] == info["source_revision"] == info["binary_source_revision"]
            == catalog["source_revision"] == revision == (tree / "SOURCE_REVISION.txt").read_text().strip(),
            "Release source identities differ")
    snapshot = read(tree / EVIDENCE / "source-manifest.json")
    require(snapshot == expected_snapshot, "Release source snapshot differs from the frozen source")
    files = {row["path"]: row for row in manifest["files"]}
    require(files[ROUTES["nr-runtime"]]["exports_sha256"] == NR_IDLE_EXPORTS,
            "NR idle export contract differs")
    validate_core_version((tree / ROUTES['core']).read_bytes())
    require(info.get("source_ancestor") == "a0674f5098cbf20cd5b397abcad5d9c543c1c973"
            and info.get("adapted_upstream") ==
            "janblade/OptiScaler-F5-DLSSNR-Multipass@956bb7198e819da857710f7f9ace223790a7ba55",
            "2.3.1 source lineage differs")
    for component in catalog["components"]:
        for row in component["files"]:
            require(row["source"] in files, "Catalog asset absent")
            require(all(row[key] == files[row["source"]][key] for key in
                        ("sha256", "bytes", "architecture", "exports_sha256")),
                    "Catalog asset identity differs: " + row["source"])
    for role, source in ROUTES.items():
        matches = [r for c in catalog["components"] for r in c["files"] if r["source"] == source]
        require(len(matches) == 1, "Rebuilt role absent")
        report = info["builds"][role]
        require(report["source_revision"] == revision and report["sha256"] == files[source]["sha256"]
                and report["source_unchanged"] is True, "Rebuilt role provenance differs")
        verify_report_copy(tree / EVIDENCE / (role + "-build.json"), report)
        if role == "core":
            validate_match_shader(tree / source, report)
    anr, = [c for c in catalog["components"] if c["id"] == "anr"]
    requested = anr_lock["files"] + notice_rows(anr_lock)
    require(anr["version"] == "V.B20" and len(anr["files"]) == len(requested) == 32,
            "Whole ANR B20 provider set required")
    for row in requested:
        require(files["bundled/" + row["destination"]]["sha256"] == row["sha256"], "ANR file identity differs")
    require(sha(tree / "TEST-SONUCLARI.json") == info["test_report_sha256"], "CPU report identity differs")
    verify_user_preservation(tree, info["installer_user_preservation"])
    aliases = info["installer_model_aliases"]
    selection = info["installer_model_selection"]
    verify_model_selection(tree, selection)
    require(selection["targets"]["installer/h024/assets.ps1"]["base_sha256"] == aliases["patched_sha256"]
            and sha(tree / "installer/h024/model-aliases.ps1") == aliases["helper_sha256"]
            and sha(tree / EVIDENCE / "installer-model-aliases.patch.json") == aliases["patch_spec_sha256"],
            "Model discovery provenance differs")
    require(info["regression_evidence_directory"] == (EVIDENCE / "cpu").as_posix()
            and info["installer_validation"] == "packaging/v231/test_install.py", "Evidence route differs")
    cpu_report = read(tree / "TEST-SONUCLARI.json")
    validate_cpu_report(cpu_report, revision, tree / EVIDENCE / "cpu",
                        expected_source_digest=identity.snapshot_digest(expected_snapshot))
    verify_report_copy(tree / EVIDENCE / "cpu/results.json", cpu_report)
    for name in ("BUILD-INFO.json", "installer/h024/payload.json", "installer/components.json"):
        require((tree / name).stat().st_size <= 4194304, "Installer metadata exceeds supported size")
    require(info["windows_gpu_verified"] is False and info["stable_release_accepted"] is False,
            "Release identity cannot claim unexecuted physical GPU acceptance")
    dependencies = read(DEPENDENCY_LOCK)
    require(info.get("upstream") == dependencies, "Release dependency lock differs")
    verify_report_copy(tree / EVIDENCE / "upstream-lock.json", dependencies)
    mfg172.verify(tree, catalog, manifest, info.get("mfg_upgrade"), dependencies, common)
    return manifest


def assemble(args):
    base, output = args.base.resolve(), args.out.resolve()
    common.assert_new_output(output)
    require(not output.is_relative_to(base), "Output must be outside baseline")
    baseline = verify_base(base)
    catalog = catalog_with_idle_exports(read(base / "installer/components.json"))
    revision, replacements, snapshot = legacy.collect_builds(args, catalog)
    release_version(snapshot=snapshot)
    tests = read(args.tests)
    validate_cpu_report(tests, revision, args.tests.parent,
                        expected_source_digest=identity.snapshot_digest(snapshot))
    anr_lock = read(SHARED / "anr-b20.json")
    require(anr_lock["artifact"]["version"] == "V.B20" and len(anr_lock["files"]) == 30
            and len(notice_rows(anr_lock)) == 2, "Committed complete ANR B20 lock required")
    assets = read_provider_archive(args.addon, anr_lock)
    daniel_setup.validate(args.daniel_setup)
    dependencies = read(DEPENDENCY_LOCK)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="release231-", dir=output.parent) as temporary:
        tree = Path(temporary) / "release"
        shutil.copytree(base, tree)
        verify_base(tree)
        legacy.preserve_history(tree)
        info = read(tree / "BUILD-INFO.json")
        base_info = copy.deepcopy(info)
        manifest = copy.deepcopy(baseline)
        legacy.replace_binaries(tree, catalog, info, replacements, revision)
        stage_provider(tree, catalog, manifest, anr_lock, assets)
        setup_companion = daniel_setup.stage(args.daniel_setup, tree)
        legacy.update_vendor_metadata(info, manifest, dict(anr_lock, licenses=notice_rows(anr_lock)))
        mfg_upgrade = mfg172.stage(getattr(args, "mfg", None), tree, catalog, manifest, dependencies, common)
        apply_verified_dependency_metadata(tree, catalog, dependencies)
        installer_user_preservation = patch_installer_user_files(tree)
        installer_model_aliases = patch_installer_model_aliases(tree)
        installer_model_selection = patch_installer_model_selection(tree)
        mochi_license = tree / "Licenses/Mochizuki/LICENSE.txt"
        mochi_license.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "third_party/mochizuki/LICENSE", mochi_license)
        write(tree / "installer/components.json", catalog)
        for name in legacy.LABELS:
            path = tree / name
            data = path.read_bytes()
            require(BASE_VERSION.encode() in data, "Baseline label missing: " + name)
            path.write_bytes(data.replace(BASE_VERSION.encode(), VERSION.encode()))
        installer_user_preservation["packaged_sha256"] = sha(tree / "installer/h024/transaction.ps1")
        for name in (VERSION + "-OKU.md", "OKU-BENI.md", "KULLANIM.md"):
            shutil.copyfile(HERE / "OKU.md", tree / name)
        for name in ("OLCUM.md", "BLACK-FLAG-OLCUM.md"):
            shutil.copyfile(HERE / "OLCUM.md", tree / name)
        for name in RECOVERY_NOTES:
            shutil.copyfile(RECOVERY_DOCS / name, tree / name)
        (tree / "SOURCE_REVISION.txt").write_text(revision + "\n", encoding="ascii")
        shutil.copyfile(args.tests, tree / "TEST-SONUCLARI.json")
        evidence = tree / EVIDENCE
        evidence.mkdir(parents=True, exist_ok=False)
        for role, (_, report, _) in replacements.items():
            write(evidence / (role + "-build.json"), report)
        write(evidence / "source-manifest.json", snapshot)
        write(evidence / "anr-b20-lock.json", anr_lock)
        write(evidence / "upstream-lock.json", dependencies)
        shutil.copyfile(SHARED / "installer-model-aliases.patch.json", evidence / "installer-model-aliases.patch.json")
        shutil.copyfile(SELECTION_SPEC, evidence / SELECTION_SPEC.name)
        regression = evidence / "cpu"
        regression.mkdir()
        for step in tests["steps"]:
            for field in ("script", "log"):
                shutil.copyfile(args.tests.parent / step[field], regression / step[field])
        write(regression / "results.json", tests)
        info.update(
            product="Lemmylevni " + VERSION, product_version=VERSION, release_build=RELEASE_BUILD,
            runtime_rows=len(manifest["runtime"]),
            source_revision=revision, binary_source_revision=revision,
            builds={role: report for role, (_, report, _) in replacements.items()},
            base_installer_source_revision=BASE_REVISION,
            base_package_sha256=BASE_PACKAGE_SHA256, installer_base_package_sha256=BASE_PACKAGE_SHA256,
            base_test_report_sha256=sha(base / "TEST-SONUCLARI.json"),
            base_release_validation=copy.deepcopy(base_info["release_validation"]),
            base_release_package_sha256=BASE_PACKAGE_SHA256, base_release_manifest_sha256=BASE_MANIFEST_SHA256,
            base_critical_sha256=BASE_CRITICAL_SHA256, historical_provenance="Tarihsel/" + BASE_VERSION,
            base_provenance=dict(version=BASE_VERSION, release_build="D1-preview", source_revision=BASE_REVISION,
                                 package_sha256=BASE_PACKAGE_SHA256, manifest_sha256=BASE_MANIFEST_SHA256,
                                 critical_sha256=BASE_CRITICAL_SHA256),
            test_report_sha256=sha(tree / "TEST-SONUCLARI.json"),
            regression_evidence_directory=(EVIDENCE / "cpu").as_posix(),
            installer_validation="packaging/v231/test_install.py",
            installer_user_preservation=installer_user_preservation,
            installer_model_aliases=installer_model_aliases, installer_model_selection=installer_model_selection,
            release_validation=dict(passed=True, scope="same-source CPU workflow and sealed package identity",
                                    cpu_steps=len(tests["steps"]), installer_tested=False,
                                    installer_evidence="Separate final-package PowerShell matrix required",
                                    game_tested=False, physical_gpu_tested=False),
            windows_gpu_verified=False, fps_gain_verified=False, ghosting_elimination_verified=False,
            release_channel="final", stable_release_accepted=False,
            source_lineage="2.3.1 final from verified 2.3.0 final a0674f5098cbf20cd5b397abcad5d9c543c1c973; inherited recovery limits",
            source_ancestor="a0674f5098cbf20cd5b397abcad5d9c543c1c973",
            adapted_upstream="janblade/OptiScaler-F5-DLSSNR-Multipass@956bb7198e819da857710f7f9ace223790a7ba55",
            original_21_tree_verified=False,
            upstream=dependencies,
            mfg_upgrade=mfg_upgrade,
        )
        info.pop("baseline_restoration", None)
        info.pop("inherited_binary_base_revision", None)
        info["nr_replay_build"].update(inherited_from_package_sha256=BASE_PACKAGE_SHA256,
                                      rebuilt_for_231=False)
        info["daniel_integration"].update(
            runtime_version="v0.10.0-pre.1", runtime_bundled=False,
            runtime_sha256="2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89",
            runtime_bytes=15724544, host_abi=1, previous_runtime_supported="v0.9.0-pre3",
            user_runtime_updated=False, game_verified=False, first_present_queue_association_verified=False,
            setup_companion=setup_companion)
        for name in ("BUILD-INFO.json", "installer/h024/payload.json"):
            write(tree / name, info)
        manifest.update(version=VERSION, release_build=RELEASE_BUILD, source_revision=revision,
                        package_kind="full", base_release_manifest_sha256=BASE_MANIFEST_SHA256,
                        base_release_package_sha256=BASE_PACKAGE_SHA256, base_package_sha256=BASE_PACKAGE_SHA256)
        legacy.seal(tree, manifest)
        verify_package(tree, snapshot, anr_lock)
        legacy.support.require_source(revision)
        require(identity.source_snapshot(ROOT) == snapshot, "Source changed during assembly")
        common.assert_new_output(output)
        tree.rename(output)
    print(json.dumps(dict(package=str(output), version=VERSION, source_revision=revision, passed=True)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "core", "host-build", "dxgi-proxy-build", "d3d9-proxy-build",
                 "opengl32-proxy-build", "nr-runtime-build", "addon", "daniel-setup", "tests", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--mfg", type=Path,
                        help="Pinned official MFGUnlocker-v1.7.2.zip; required unless the exact new DLL is already present")
    assemble(parser.parse_args())


if __name__ == "__main__":
    main()
