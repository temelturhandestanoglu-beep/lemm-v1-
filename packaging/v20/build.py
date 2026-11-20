#!/usr/bin/env python3
"""Assemble the complete 2.0 candidate from verified source builds and pinned assets."""
from __future__ import annotations
import argparse
import copy
import importlib.util
import json
from pathlib import Path
import re
import shutil
import tempfile
import zipfile
import yaml

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
VERSION, BASE_VERSION, RELEASE_BUILD = "2.0.0", "1.6.4", "candidate.1"
BASE_REVISION = "fc2bf1b9bf5bfb6fa4f29a0b649d706d27a749b0"
BASE_PACKAGE_SHA256 = "f05585af1c4cb738e9bd07759c41693f2bbecce4a0672bf7b072ac024ade4691"
BASE_MANIFEST_SHA256 = "30df893628d2aa4a115d04b14cbd88339d9afa6ff1970436f9deb58889bd2319"
BASE_CRITICAL_SHA256 = "40a4dc0e00b294539e67618f2b5dd8c2931fe258218ccff02b0e0c42231ec004"
BASE_TRANSACTION_SHA256 = "c2aff6ca33e55437032c6bfd3d06cab8452841c6e2c1b19a7df1a1fbcce8c672"
BASE_ASSETS_SHA256 = "c97f9248d508acca6392610f7ed335dfc9ea88e0bf8f2148541654d41593bf24"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Reuse the established binary/PE/source/seal checks in an isolated module.
# Historical 1.6.4 builder invocations retain their original constants.
legacy = load("release20_binary_contracts", ROOT / "packaging/v164/build.py")
legacy.VERSION, legacy.BASE_VERSION, legacy.RELEASE_BUILD = VERSION, BASE_VERSION, RELEASE_BUILD
common = legacy.common
sha, read, write, require = common.sha, common.read, common.write, common.require
ROUTES, PROXIES = legacy.ROUTES, legacy.PROXIES
release_version = legacy.release_version


def notice_rows(lock):
    # These upstream records are notices, not an invented redistribution grant.
    return lock.get("notices", lock.get("licenses", []))


def verify_base(base):
    base = Path(base)
    for name, digest in (("installer/release-manifest.json", BASE_MANIFEST_SHA256),
                         ("installer/critical-files.txt", BASE_CRITICAL_SHA256)):
        path = base / name
        require(path.is_file() and not path.is_symlink() and sha(path) == digest,
                "Pinned 1.6.4 baseline identity differs: " + name)
    manifest = legacy.verify_seal(base)
    require(manifest.get("version") == BASE_VERSION and manifest.get("source_revision") == BASE_REVISION
            and manifest.get("package_kind") == "full", "Baseline release identity differs")
    return manifest


def read_provider_archive(archive, lock):
    archive = Path(archive)
    artifact = lock["artifact"]
    require(archive.is_file() and not archive.is_symlink() and sha(archive) == artifact["sha256"]
            and archive.stat().st_size == artifact["bytes"], "Provider archive identity differs")
    rows = lock["files"] + notice_rows(lock)
    prefix = artifact["extract_to"] + "/"
    requested = {}
    destinations = set()
    for row in rows:
        require(row["source"].startswith(prefix) and row["artifact"] == artifact["id"],
                "Provider source route differs")
        member = str(common.safe_relative(row["source"][len(prefix):]))
        destination = str(common.safe_relative(row["destination"]))
        require(member.casefold() not in requested and destination.casefold() not in destinations,
                "Provider lock route collision")
        requested[member.casefold()] = (member, destination, row)
        destinations.add(destination.casefold())
    require(requested, "Empty provider lock")
    with zipfile.ZipFile(archive) as z:
        entries = [entry for entry in z.infolist() if not entry.is_dir()]
        names = [str(common.safe_relative(entry.filename)) for entry in entries]
        require(len({name.casefold() for name in names}) == len(names), "Archive path collision")
        require(all((entry.external_attr >> 16) & 0o170000 != 0o120000 for entry in entries),
                "Linked archive member")
        scripts = {action + suffix for action in ("install", "uninstall") for suffix in (".ps1", ".cmd", ".sh")}
        members = {x[0] for x in requested.values()}
        require(members <= set(names) and set(names) <= members | scripts,
                "Provider archive file set differs")
        assets = {}
        for member, destination, row in requested.values():
            data = z.read(member)
            require(len(data) == row["bytes"] and common.sha_bytes(data) == row["sha256"],
                    "Provider file identity differs: " + member)
            assets[destination] = data
        return assets


def stage_provider(tree, catalog, manifest, lock, assets):
    artifact = lock["artifact"]
    components = [c for c in catalog["components"] if c["id"] == artifact["id"]]
    require(len(components) == 1, "Provider component missing or duplicated")
    component = components[0]
    old = component["files"]
    old_sources = set()
    # Validate the complete source set and all destinations before any write.
    for row in old:
        relative = str(common.safe_relative(row["source"]))
        require(relative.startswith("bundled/") and relative not in old_sources, "Provider source route differs")
        old_sources.add(relative)
        path = tree / relative
        require(path.is_file() and not path.is_symlink() and sha(path) == row["sha256"],
                "Dirty starting provider component: " + relative)
    rows = lock["files"] + notice_rows(lock)
    names = [str(common.safe_relative(row["destination"])) for row in rows]
    require(len(set(name.casefold() for name in names)) == len(names) and set(names) == set(assets),
            "Provider destination inventory differs")
    other_sources = {row["source"] for c in catalog["components"] if c is not component for row in c["files"]}
    proposed = []
    for row in rows:
        dest = row["destination"]
        source = "bundled/" + dest
        require(source not in other_sources, "Provider would replace another component")
        data = assets[dest]
        require(len(data) == row["bytes"] and common.sha_bytes(data) == row["sha256"],
                "Provider input changed before copy")
        proposed.append(dict(scope="runtime", path=dest, source=source, selector=""))
    other_runtime = [row for row in manifest["runtime"] if row["source"] not in old_sources]
    all_destinations = [row["destination"].casefold() for row in other_runtime] + [name.casefold() for name in names]
    require(len(set(all_destinations)) == len(all_destinations), "Runtime destination collision")
    # Every new byte belongs to this component. User files are never part of this package tree.
    for row in proposed:
        path = tree / row["source"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(assets[row["path"]])
        identity = common.file_identity(path)
        if path.suffix.lower() in (".dll", ".asi"):
            require(identity["architecture"] == "x64", "Provider must be AMD64")
        row.update(identity)
    new_sources = {row["source"] for row in proposed}
    for source in old_sources - new_sources:
        (tree / source).unlink()
    component["files"] = proposed
    component["version"] = artifact["version"]
    manifest["runtime"] = sorted(other_runtime + [
        dict(source=row["source"], destination=row["path"], sha256=row["sha256"]) for row in proposed
    ], key=lambda r: r["destination"])


def validate_cpu_report(report, revision, evidence_dir, *, expected_source_digest, workflow=None):
    workflow = Path(workflow or ROOT / ".github/workflows/birim-testleri.yml")
    raw = workflow.read_bytes()
    expected = [s for s in yaml.safe_load(raw)["jobs"]["test"]["steps"] if "run" in s]
    require(report.get("passed") is True and report.get("source_commit") == revision
            and report.get("source_unchanged") is True and report.get("fixture") is not True
            and report.get("workflow_sha256") == common.sha_bytes(raw), "CPU source/workflow evidence differs")
    require(re.fullmatch("[0-9a-f]{64}", expected_source_digest) is not None and
            report.get("source_manifest_sha256") == report.get("source_manifest_sha256_after") == expected_source_digest,
            "CPU tested bytes differ from the final build source snapshot")
    actual = report.get("steps", [])
    require(expected and len(actual) == len(expected), "CPU workflow steps missing")
    for step, wanted in zip(actual, expected):
        require(step.get("name") == wanted.get("name") and type(step.get("exit")) is int and step["exit"] == 0,
                "CPU workflow step failed or reordered")
        for field in ("script", "log"):
            name = step.get(field, "")
            require(isinstance(name, str) and Path(name).name == name and name not in ("", ".", ".."),
                    "Unsafe CPU evidence route")
            path = Path(evidence_dir) / name
            require(path.is_file() and not path.is_symlink() and sha(path) == step.get(field + "_sha256"),
                    "CPU evidence file changed: " + name)
        require((Path(evidence_dir) / step["script"]).read_text() == wanted["run"],
                "Executed CPU script differs from workflow")


def apply_verified_dependency_metadata(tree, catalog, lock):
    require(lock.get("schema") == 1 and lock.get("components"), "Upstream identity lock missing")
    for item in lock["components"]:
        matches = [c for c in catalog["components"] if c["id"] == item["id"]]
        require(len(matches) == 1, "Upstream component missing")
        component = matches[0]
        for asset in item.get("package_files", []):
            path = tree / common.safe_relative(asset["path"])
            require(path.is_file() and not path.is_symlink() and path.stat().st_size == asset["bytes"]
                    and sha(path) == asset["sha256"], "Upstream verified bytes differ: " + asset["path"])
        component["version"] = item["version"]
        component["upstream_verification"] = copy.deepcopy(item)
    return lock


def patch_installer_user_files(tree):
    """Add two narrow hunks to the exact shipped transaction engine."""
    path = tree / "installer/h024/transaction.ps1"
    require(path.is_file() and not path.is_symlink() and sha(path) == BASE_TRANSACTION_SHA256,
            "Installer transaction source is not the pinned delivered engine")
    data = path.read_bytes()
    function_anchor = b"function Invoke-H024 {"
    stage_anchor = (b"    $source=H024-Path $History ($state.generation+'/'+$(if($Action -eq 'undo'){'before'}else{'original'}));H024-CopyRoots $source $stage $roots")
    require(data.count(function_anchor) == data.count(stage_anchor) == 1,
            "Installer preservation anchors differ")
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    helper = (HERE / "installer-user-files.ps1").read_bytes().replace(b"\r\n", b"\n").replace(b"\n", newline)
    require(helper.count(b"function H200-PreserveUserFiles(") == 1, "Installer preservation helper missing")
    data = data.replace(function_anchor, helper + newline + function_anchor)
    data = data.replace(stage_anchor, stage_anchor + newline + b"    H200-PreserveUserFiles (Join-Path $tmp 'rollback') $stage $layout $Game $map $roots")
    path.write_bytes(data)
    return dict(base_sha256=BASE_TRANSACTION_SHA256, helper_sha256=sha(HERE / "installer-user-files.ps1"),
                pre_version_label_sha256=sha(path), scope="Retain private models and latest user settings on undo/uninstall")


def patch_installer_model_aliases(tree):
    spec_path = HERE / "installer-model-aliases.patch.json"
    spec = read(spec_path)
    require(spec.get("schema") == 1 and spec.get("target") == "installer/h024/assets.ps1"
            and spec.get("base_sha256") == BASE_ASSETS_SHA256 and len(spec.get("hunks", [])) == 3,
            "Model discovery patch contract differs")
    path = tree / spec["target"]
    require(path.is_file() and not path.is_symlink() and sha(path) == BASE_ASSETS_SHA256,
            "Model discovery source is not the pinned delivered engine")
    helper = spec["helper"]
    require(helper["source"] == "packaging/v20/installer-model-aliases.ps1"
            and helper["destination"] == "installer/h024/model-aliases.ps1", "Model helper route differs")
    source = ROOT / helper["source"]
    destination = tree / helper["destination"]
    require(source.is_file() and not source.is_symlink() and sha(source) == helper["sha256"]
            and not destination.exists() and not destination.is_symlink(), "Model helper input differs")
    original = data = path.read_bytes()
    for hunk in spec["hunks"]:
        before, after = hunk["before"].encode(), hunk["after"].encode()
        require(hunk.get("expected_occurrences") == 1 and before != after and data.count(before) == 1,
                "Model discovery patch anchor differs: " + hunk["id"])
        data = data.replace(before, after)
    require(common.sha_bytes(data) == spec["patched_sha256"], "Model discovery patched identity differs")
    historical = tree / "Tarihsel" / BASE_VERSION / spec["target"]
    require(not historical.exists() and not historical.is_symlink(), "Model discovery history already exists")
    historical.parent.mkdir(parents=True, exist_ok=True)
    historical.write_bytes(original)
    path.write_bytes(data)
    shutil.copyfile(source, destination)
    return dict(base_sha256=BASE_ASSETS_SHA256, patched_sha256=sha(path),
                helper_sha256=sha(destination), patch_spec_sha256=sha(spec_path), scope=spec["scope"])


SELECTION_SPEC = HERE / "installer-model-selection.patch.json"
BASE_COMPONENTS_SHA256 = "75f52b01fbf30fec6b5be93531061d66fb7b3a0c3955ffb0fb9280fa1a00da36"


def selection_provenance(spec):
    return dict(patch_spec_sha256=sha(SELECTION_SPEC), helper_sha256=spec["helper"]["sha256"],
                targets={row["path"]: {key: row[key] for key in ("base_sha256", "patched_sha256", "packaged_sha256")}
                         for row in spec["targets"]})


def patch_installer_model_selection(tree):
    spec = read(SELECTION_SPEC)
    helper = spec["helper"]
    require(spec["schema"] == 1 and helper["source"] == "packaging/v20/installer-model-selection.ps1"
            and helper["destination"] == "installer/h024/model-selection.ps1", "Model selection helper route differs")
    source, destination = ROOT / helper["source"], tree / helper["destination"]
    require(source.is_file() and not source.is_symlink() and sha(source) == helper["sha256"]
            and not destination.exists() and not destination.is_symlink(), "Model selection helper identity differs")
    bases = {"installer/h024/assets.ps1": read(HERE / "installer-model-aliases.patch.json")["patched_sha256"],
             "installer/h024/components.ps1": BASE_COMPONENTS_SHA256}
    require(sorted(row["path"] for row in spec["targets"]) == sorted(bases), "Model selection target set differs")
    prepared = {}
    for target in spec["targets"]:
        name = target["path"]
        path = tree / name
        require(path.is_file() and not path.is_symlink() and sha(path) == target["base_sha256"] == bases[name],
                "Model selection source differs: " + name)
        data = path.read_bytes()
        for hunk in target["hunks"]:
            before, after = hunk["before"].encode(), hunk["after"].encode()
            require(hunk["expected_occurrences"] == 1 and before != after and data.count(before) == 1,
                    "Model selection anchor differs: " + hunk["id"])
            data = data.replace(before, after)
        packaged = data.replace(BASE_VERSION.encode(), VERSION.encode()) if name in legacy.LABELS else data
        require(common.sha_bytes(data) == target["patched_sha256"] and
                common.sha_bytes(packaged) == target["packaged_sha256"], "Model selection result differs: " + name)
        prepared[path] = data
    for path, data in prepared.items():
        path.write_bytes(data)
    shutil.copyfile(source, destination)
    return selection_provenance(spec)


def verify_model_selection(tree, record):
    spec = read(SELECTION_SPEC)
    expected = selection_provenance(spec)
    require(record == expected and sha(tree / "evidence/2.0.0" / SELECTION_SPEC.name) == expected["patch_spec_sha256"]
            and sha(tree / spec["helper"]["destination"]) == expected["helper_sha256"],
            "Model selection helper/spec provenance differs")
    for name, target in expected["targets"].items():
        require(sha(tree / name) == target["packaged_sha256"], "Model selection packaged target differs: " + name)


def verify_package(tree, revision, anr_lock):
    manifest = legacy.verify_seal(tree)
    info = read(tree / "BUILD-INFO.json")
    catalog = read(tree / "installer/components.json")
    require(info == read(tree / "installer/h024/payload.json"), "Installer payload provenance differs")
    require(manifest["version"] == info["product_version"] == VERSION
            and manifest["release_build"] == info["release_build"] == RELEASE_BUILD
            and manifest["package_kind"] == "full", "Release version differs")
    require(info.get("runtime_rows") == len(manifest["runtime"]), "Runtime inventory count differs")
    require(manifest.get("base_package_sha256") == manifest.get("base_release_package_sha256")
            == info.get("base_package_sha256") == info.get("installer_base_package_sha256")
            == info.get("base_release_package_sha256") == BASE_PACKAGE_SHA256,
            "Immediate baseline package identities differ")
    require(sha(tree / "Licenses/Mochizuki/LICENSE.txt") == sha(ROOT / "third_party/mochizuki/LICENSE"),
            "Mochizuki source license is absent or differs from binary distribution notice")
    require(manifest["source_revision"] == info["source_revision"] == info["binary_source_revision"]
            == catalog["source_revision"] == revision == (tree / "SOURCE_REVISION.txt").read_text().strip(),
            "Release source identities differ")
    files = {row["path"]: row for row in manifest["files"]}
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
    anr, = [c for c in catalog["components"] if c["id"] == "anr"]
    requested = anr_lock["files"] + notice_rows(anr_lock)
    require(anr["version"] == "V.B20" and len(anr["files"]) == len(requested) == 32,
            "Whole ANR B20 provider set required")
    for row in requested:
        require(files["bundled/" + row["destination"]]["sha256"] == row["sha256"], "ANR file identity differs")
    require(sha(tree / "TEST-SONUCLARI.json") == info["test_report_sha256"], "CPU report identity differs")
    require(sha(tree / "installer/h024/transaction.ps1") == info["installer_user_preservation"]["packaged_sha256"],
            "Installer preservation provenance differs")
    aliases = info["installer_model_aliases"]
    selection = info["installer_model_selection"]
    verify_model_selection(tree, selection)
    require(selection["targets"]["installer/h024/assets.ps1"]["base_sha256"] == aliases["patched_sha256"]
            and sha(tree / "installer/h024/model-aliases.ps1") == aliases["helper_sha256"]
            and sha(tree / "evidence/2.0.0/installer-model-aliases.patch.json") == aliases["patch_spec_sha256"],
            "Model discovery provenance differs")
    snapshot = read(tree / "evidence/2.0.0/source-manifest.json")
    identity = load("release20_cpu_snapshot_verify", ROOT / "packaging/h025/rebuild/source_identity.py")
    require(snapshot.get("revision") == revision, "CPU source snapshot revision differs")
    validate_cpu_report(read(tree / "TEST-SONUCLARI.json"), revision,
                        tree / info["regression_evidence_directory"],
                        expected_source_digest=identity.snapshot_digest(snapshot))
    for name in ("BUILD-INFO.json", "installer/h024/payload.json", "installer/components.json"):
        require((tree / name).stat().st_size <= 4194304, "Installer metadata exceeds supported size")
    require(info["windows_gpu_verified"] is False and info["stable_release_accepted"] is False,
            "Candidate cannot claim unexecuted GPU acceptance")
    return manifest


def assemble(args):
    base, output = args.base.resolve(), args.out.resolve()
    common.assert_new_output(output)
    require(not output.is_relative_to(base), "Output must be outside baseline")
    baseline = verify_base(base)
    release_version()
    catalog = read(base / "installer/components.json")
    revision, replacements, snapshot = legacy.collect_builds(args, catalog)
    tests = read(args.tests)
    identity = load("release20_cpu_snapshot", ROOT / "packaging/h025/rebuild/source_identity.py")
    validate_cpu_report(tests, revision, args.tests.parent,
                        expected_source_digest=identity.snapshot_digest(snapshot))
    anr_lock = read(HERE / "anr-b20.json")
    require(anr_lock["artifact"]["version"] == "V.B20" and len(anr_lock["files"]) == 30
            and len(notice_rows(anr_lock)) == 2, "Committed complete ANR B20 lock required")
    assets = read_provider_archive(args.addon, anr_lock)
    dependencies = read(HERE / "upstream-lock.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="release20-", dir=output.parent) as temporary:
        tree = Path(temporary) / "release"
        shutil.copytree(base, tree)
        verify_base(tree)
        legacy.preserve_history(tree)
        info = read(tree / "BUILD-INFO.json")
        base_info = copy.deepcopy(info)
        manifest = copy.deepcopy(baseline)
        legacy.replace_binaries(tree, catalog, info, replacements, revision)
        stage_provider(tree, catalog, manifest, anr_lock, assets)
        legacy.update_vendor_metadata(info, manifest, dict(anr_lock, licenses=notice_rows(anr_lock)))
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
        (tree / "SOURCE_REVISION.txt").write_text(revision + "\n", encoding="ascii")
        shutil.copyfile(args.tests, tree / "TEST-SONUCLARI.json")
        evidence = tree / "evidence/2.0.0"
        evidence.mkdir(parents=True, exist_ok=False)
        for role, (_, report, _) in replacements.items():
            write(evidence / (role + "-build.json"), report)
        write(evidence / "source-manifest.json", snapshot)
        write(evidence / "anr-b20-lock.json", anr_lock)
        write(evidence / "upstream-lock.json", dependencies)
        shutil.copyfile(HERE / "installer-model-aliases.patch.json", evidence / "installer-model-aliases.patch.json")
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
            regression_evidence_directory="evidence/2.0.0/cpu", installer_validation="packaging/v20/test_install.py",
            installer_user_preservation=installer_user_preservation,
            installer_model_aliases=installer_model_aliases, installer_model_selection=installer_model_selection,
            release_validation=dict(passed=True, scope="same-source CPU workflow and sealed package identity",
                                    cpu_steps=len(tests["steps"]), installer_tested=False,
                                    installer_evidence="Separate final-package PowerShell matrix required",
                                    game_tested=False, physical_gpu_tested=False),
            windows_gpu_verified=False, fps_gain_verified=False, ghosting_elimination_verified=False,
            release_channel="candidate", stable_release_accepted=False,
            source_lineage="Recovered D6 + S1-S11, S12 fixes and compatible official 2.0 updates; not original1.6.5",
            upstream=dependencies,
        )
        info.pop("baseline_restoration", None)
        info.pop("inherited_binary_base_revision", None)
        info["nr_replay_build"].update(inherited_from_package_sha256=BASE_PACKAGE_SHA256,
                                      rebuilt_for_20=False)
        info["daniel_integration"].update(
            runtime_version="v0.10.0-pre.1", runtime_bundled=False,
            runtime_sha256="2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89",
            runtime_bytes=15724544, host_abi=1, previous_runtime_supported="v0.9.0-pre3",
            user_runtime_updated=False, game_verified=False, first_present_queue_association_verified=False)
        for name in ("BUILD-INFO.json", "installer/h024/payload.json"):
            write(tree / name, info)
        manifest.update(version=VERSION, release_build=RELEASE_BUILD, source_revision=revision,
                        package_kind="full", base_release_manifest_sha256=BASE_MANIFEST_SHA256,
                        base_release_package_sha256=BASE_PACKAGE_SHA256, base_package_sha256=BASE_PACKAGE_SHA256)
        legacy.seal(tree, manifest)
        verify_package(tree, revision, anr_lock)
        legacy.support.require_source(revision)
        identity = load("release20_source_final", ROOT / "packaging/h025/rebuild/source_identity.py")
        require(identity.source_snapshot(ROOT) == snapshot, "Source changed during assembly")
        common.assert_new_output(output)
        tree.rename(output)
    print(json.dumps(dict(package=str(output), version=VERSION, source_revision=revision, passed=True)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "core", "host-build", "dxgi-proxy-build", "d3d9-proxy-build",
                 "opengl32-proxy-build", "nr-runtime-build", "addon", "tests", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    assemble(parser.parse_args())


if __name__ == "__main__":
    main()
