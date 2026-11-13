#!/usr/bin/env python3
"""Assemble the verified 1.4.1 patch release; never build binaries or modify source."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
BASE_REVISION = "715a1d4b574fa1b2feb14a74dda4a3bddb13c8bd"
BINARY_REVISION = "230b194c57d6ea694f5a308abf800e0c461c040c"
BASE_ZIP_SHA256 = "f4d7a2c4659bdafa533a8444133f5280977ba56241aa159d88c6ecba04d3de7a"
BUILD_INPUTS = ["OptiScaler", "external", "third_party", "exports", "tools/dx9-x86",
                "tools/write-amd-graphics-source-id.ps1", "tools/gen_ffx_opticalflow.ps1",
                "packaging/h025/rebuild/build-optiscaler-cross.py",
                "packaging/h025/rebuild/source_identity.py"]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def record(path):
    return {"bytes": path.stat().st_size, "sha256": sha(path)}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def copy(source, destination):
    require(source.is_file() and not source.is_symlink(), f"Missing/linked input: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def git(source, *arguments):
    return subprocess.check_output(["git", "-C", str(source), *arguments], text=True).strip()


def pe(path):
    """Read architecture and the installer's names/ordinals export fingerprint."""
    data = path.read_bytes()
    require(data[:2] == b"MZ", f"Not PE: {path}")
    offset = struct.unpack_from("<I", data, 60)[0]
    require(data[offset:offset + 4] == b"PE\0\0", f"Invalid PE: {path}")
    machine, count = struct.unpack_from("<HH", data, offset + 4)
    optional_size, characteristics = struct.unpack_from("<HH", data, offset + 20)
    optional = offset + 24
    magic = struct.unpack_from("<H", data, optional)[0]
    require(magic in (0x10b, 0x20b), f"Invalid PE optional header: {path}")
    directory = 96 if magic == 0x10b else 112
    header_bytes = struct.unpack_from("<I", data, optional + 60)[0]
    sections = []
    for index in range(count):
        section = optional + optional_size + 40 * index
        virtual_size, virtual, raw_size, raw = struct.unpack_from("<4I", data, section + 8)
        sections.append((virtual, max(virtual_size, raw_size), raw, raw_size))

    def at(rva, length):
        if rva < header_bytes and rva + length <= min(header_bytes, len(data)):
            return rva
        for virtual, span, raw, size in sections:
            if virtual <= rva < virtual + span and rva - virtual + length <= size and raw + rva - virtual + length <= len(data):
                return raw + rva - virtual
        raise RuntimeError(f"Export RVA outside PE: {path}")

    def string(rva):
        result = bytearray()
        for index in range(4096):
            byte = data[at(rva + index, 1)]
            if not byte:
                return result.decode("ascii")
            require(32 <= byte < 127, f"Invalid export name: {path}")
            result.append(byte)
        raise RuntimeError(f"Unterminated export name: {path}")

    rva, _ = struct.unpack_from("<II", data, optional + directory)
    exports = []
    if rva:
        values = struct.unpack_from("<IIHH7I", data, at(rva, 40))
        ordinal_base, functions, names, function_rva, name_rva, ordinal_rva = values[5:]
        require(functions <= 65536 and names <= functions, f"Invalid exports: {path}")
        by_ordinal = {}
        for index in range(names):
            name = string(struct.unpack_from("<I", data, at(name_rva + index * 4, 4))[0])
            ordinal = struct.unpack_from("<H", data, at(ordinal_rva + index * 2, 2))[0]
            require(ordinal < functions, f"Invalid export ordinal: {path}")
            by_ordinal.setdefault(ordinal, []).append(name)
        for index in range(functions):
            if struct.unpack_from("<I", data, at(function_rva + index * 4, 4))[0]:
                for name in sorted(by_ordinal.get(index, [""])):
                    exports.append(f"{ordinal_base + index}\t{name}\n")
    return {"machine": machine, "architecture": {0x14c: "x86", 0x8664: "x64"}.get(machine, "unknown"),
            "is_dll": bool(characteristics & 0x2000), "exports": len(exports),
            "exports_sha256": hashlib.sha256("".join(exports).encode()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=HERE / "source")
    parser.add_argument("--stage", type=Path, default=Path("/dev/shm/lemmylevni141/package"))
    parser.add_argument("--build", type=Path, default=Path("/dev/shm/lemmylevni141/build"))
    parser.add_argument("--x86-build", type=Path, default=Path("/dev/shm/lemmylevni141/build-x86"))
    parser.add_argument("--helper-build", type=Path, default=Path("/dev/shm/lemmylevni141/host-build"))
    parser.add_argument("--base-zip", type=Path, default=Path("/workspace/scratch/65873b36bd31/deliverables/Lemmylevni-1.4.0-Tam-Paket.zip"))
    parser.add_argument("--readme", type=Path, default=HERE / "release/1.4.1-OKU.md")
    parser.add_argument("--validation", type=Path, help="Attach actual JSON results without upgrading their status")
    parser.add_argument("--receipt", type=Path, default=HERE / "assembly-receipt.json")
    parser.add_argument("--zip", type=Path, help="Optionally write full installation ZIP after assembly")
    args = parser.parse_args()
    source, stage = args.source.resolve(), args.stage.resolve()
    require(stage.is_dir(), "Verified base package must already be extracted")
    require(args.readme.is_file(), "Write the exact 1.4.1 readme before assembly")
    require(sha(args.base_zip) == BASE_ZIP_SHA256, "Base ZIP identity differs")
    with zipfile.ZipFile(args.base_zip) as archive:
        names = [name for name in archive.namelist() if name.endswith("/BUILD-INFO.json")]
        require(len(names) == 1, "Ambiguous base package root")
        prefix = names[0][:-len("BUILD-INFO.json")]
        base_info = json.loads(archive.read(prefix + "BUILD-INFO.json"))
        base_catalog = json.loads(archive.read(prefix + "installer/components.json"))
        base_runtime = archive.read(prefix + "installer/runtime-files.txt").decode("utf-8")
        base_critical = archive.read(prefix + "installer/critical-files.txt").decode("utf-8")
    require(base_info["source_revision"] == BASE_REVISION, "Unexpected inherited source revision")
    revision = git(source, "rev-parse", "HEAD")
    changed = git(source, "diff", "--name-only", BINARY_REVISION, revision, "--", *BUILD_INPUTS)
    require(not changed, "Binary inputs changed after build freeze:\n" + changed)
    dirty = [name for name in git(source, "diff", "--name-only", "HEAD").splitlines()
             if not name.endswith(".pyc") and "/__pycache__/" not in name]
    require(not dirty, "Uncommitted tracked source changes: " + repr(dirty))
    differences = git(source, "diff", "--name-only", BINARY_REVISION, revision).splitlines()
    allowed = ("packaging/h024/overlay/installer/", "packaging/v11/tests/", "tests/", "docs/", ".superpowers/")
    require(all(name.startswith(allowed) for name in differences),
            "Changes outside reviewed installer/tests/docs after binary build: " + repr(differences))
    identity = {"delivery_source_revision": revision, "binary_source_revision": BINARY_REVISION,
                "production_inputs_unchanged": True, "checked_paths": BUILD_INPUTS,
                "changed_paths_since_binary_build": differences, "comparison": "git diff binary_revision delivery_revision -- build_inputs"}
    core_receipt = json.loads((args.build / "build-result.json").read_text())
    require(core_receipt["source_revision"] == BINARY_REVISION, "Core build revision differs")
    require(core_receipt["compiled_translation_units"] == 266, "Incomplete core build receipt")
    core = args.build / "OptiScaler.dll"
    require(record(core) == {key: core_receipt[key] for key in ("bytes", "sha256")}, "Core build receipt mismatch")
    helper_receipt = json.loads((args.helper_build / "build-result.json").read_text())
    helper_revision = helper_receipt["source_revision"]
    helper_inputs = ["tools/dx9-x86/host.cpp", "tools/dx9-x86/dx9_wire.h", "tools/build-dx9-host-cross.py"]
    require(not git(source, "diff", "--name-only", helper_revision, revision, "--", *helper_inputs),
            "Helper build inputs changed after its recorded revision")
    require(helper_receipt.get("passed") is True and helper_receipt.get("cross_compiled") is True,
            "Helper build did not complete successfully")
    for filename, digest in helper_receipt["source_sha256"].items():
        require(sha(source / filename) == digest, "Helper source receipt mismatch: " + filename)
    helper_binary = args.helper_build / "OptiScalerDx9Host.exe"
    require(record(helper_binary) == {key: helper_receipt[key] for key in ("bytes", "sha256")},
            "Helper build receipt mismatch")
    helper_identity = {"source_revision": helper_revision, "delivery_source_revision": revision,
                       "checked_paths": helper_inputs, "production_inputs_unchanged": True,
                       "source_hashes_verified": helper_receipt["source_sha256"]}
    replacements = {"opennr/OptiScaler.dll": core}
    replacements.update({f"opennr/x86/{name}.dll": args.x86_build / f"{name}.dll"
                         for name in ("dxgi", "d3d9", "opengl32")})
    replacements["opennr/x86/OptiScalerDx9Host.exe"] = helper_binary
    baseline_files = {item["source"]: item for component in base_catalog["components"] for item in component["files"]}
    binaries = {}
    for target, path in replacements.items():
        info = pe(path)
        expected = "x86" if "/x86/" in target and target.endswith(".dll") else "x64"
        require(info["architecture"] == expected and info["is_dll"] == target.endswith(".dll"), f"Unexpected binary role: {target}")
        require(info["exports_sha256"] == baseline_files[target]["exports_sha256"], f"Changed export ABI: {target}")
        binaries[target] = {**record(path), **info,
                            "source_revision": helper_revision if target.endswith("OptiScalerDx9Host.exe") else BINARY_REVISION,
                            "rebuilt": True, "inherited_pinned_binary": False}
    inherited = {"opennr/MochizukiNrRuntime.dll": base_info["mochi_build"],
                 "Teshis/NR-Tekrar/NR-TEKRAR.exe": base_info["nr_replay_build"]}
    for target, original in inherited.items():
        require(record(stage / target) == {key: original[key] for key in ("bytes", "sha256")}, f"Inherited binary differs: {target}")
        binaries[target] = {**record(stage / target), **pe(stage / target), "source_revision": BASE_REVISION,
                            "rebuilt": False, "inherited_pinned_binary": True, "inherited_from_release": "1.4.0"}
    vendor_pins = {}
    for component in base_catalog["components"]:
        if component["id"] in ("mfg", "xefg", "xell"):
            for item in component["files"]:
                target = item["source"]
                require(record(stage / target) == {key: item[key] for key in ("bytes", "sha256")}, f"Vendor pin differs: {target}")
                vendor_pins[target] = record(stage / target)
    x86_receipt = {"source_revision": BINARY_REVISION, "delivery_source_revision": revision,
                   "cross_compiled": True, "windows_executed": False, "gpu_executed": False,
                   "receipt_scope": "Actual PE bytes, export ABI and build logs; build was executed separately by the controller",
                   "build_script_sha256": sha(args.x86_build / "build.sh"), "binaries": []}
    for name in ("dxgi", "d3d9", "opengl32"):
        logs = {kind: record(args.x86_build / f"{name}-{kind}.log") for kind in ("compile", "link")}
        x86_receipt["binaries"].append({"name": name + ".dll", **binaries[f"opennr/x86/{name}.dll"], "logs": logs})
    validation = None
    if args.validation:
        validation = {"file": args.validation.name, **record(args.validation), "reported_result": json.loads(args.validation.read_text())}

    # All required inputs are validated above before the first package write.
    for target, path in replacements.items():
        copy(path, stage / target)
    overlay = source / "packaging/h024/overlay"
    for path in (overlay / "installer").rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts and not path.name.endswith(".pyc"):
            copy(path, stage / "installer" / path.relative_to(overlay / "installer"))
    for name in ("TANI.bat", "KUR.bat", "GERI-AL.bat", "KALDIR.bat"):
        copy(overlay / name, stage / name)
    for path in (source / "tools/nr-replay").iterdir():
        if path.is_file() and path.name != "NR-TEKRAR.exe":
            copy(path, stage / "Teshis/NR-Tekrar" / path.name)
    copy(source / "tools/nr-compare-136.py", stage / "Teshis/NR-Tekrar/nr-compare-136.py")
    copy(args.readme, stage / "1.4.1-OKU.md")
    copy(args.readme, stage / "OKU-BENI.md")
    (stage / "1.4.0-OKU.md").unlink(missing_ok=True)
    guide = stage / "KULLANIM.md"
    guide.write_text(guide.read_text().replace("1.4.0", "1.4.1"), encoding="utf-8")
    runtime_rows = []
    for line in base_runtime.splitlines():
        if line and not line.startswith("#"):
            destination, _, origin = line.split("\t")
            runtime_rows.append(f"{destination}\t{sha(stage / origin)}\t{origin}")
    require(len(runtime_rows) == 1132, "Expected exactly 1132 preserved runtime mappings")
    runtime = stage / "installer/runtime-files.txt"
    runtime.write_text("# Lemmylevni 1.4.1 çalışma zamanı: hedef / SHA-256 / kaynak\n" + "\n".join(runtime_rows) + "\n", encoding="utf-8")

    helper = deepcopy(base_info["helper_host"])
    helper.update(**record(helper_binary), source_revision=helper_revision,
                  inherited_pinned_binary=False, rebuilt=True,
                  effective_source_identity=helper_identity,
                  build={**helper_receipt, "inherited_pinned_binary": False, "rebuilt": True})
    helper.pop("inherited_from_release", None)
    mochi = deepcopy(base_info["mochi_build"])
    mochi.update(source_revision=BASE_REVISION, source_commit=BASE_REVISION, inherited_pinned_binary=True,
                 rebuilt=False, inherited_from_release="1.4.0", runtime_tested=False)
    replay = deepcopy(base_info["nr_replay_build"])
    replay.update(source_revision=BASE_REVISION, inherited_pinned_binary=True, rebuilt=False,
                  inherited_from_release="1.4.0", runtime_tested=False)
    release_validation = {"version": "1.4.1", "windows_executed": False, "gpu_executed": False,
                          "status": "actual_result_attached" if validation else "not_attached",
                          "evidence": validation,
                          "details": "1.4.1-OKU.md; attached results retain their actual pass/skip/failure status"}
    metadata = deepcopy(base_info)
    metadata.update(product="Lemmylevni 1.4.1", product_version="1.4.1", delivery_type="development",
                    source_revision=revision, binary_source_revision=BINARY_REVISION,
                    base_source_revision=BASE_REVISION, base_package_sha256=BASE_ZIP_SHA256,
                    host_sha256=binaries["opennr/OptiScaler.dll"]["sha256"],
                    mochi_runtime_sha256=binaries["opennr/MochizukiNrRuntime.dll"]["sha256"],
                    mochi_runtime_source_revision=BASE_REVISION, windows_gpu_verified=False,
                    fps_gain_verified=False, model_weights_included=False, runtime_rows=len(runtime_rows),
                    test_stage="Yürütülen kontrollerin sonuçları release_validation içinde; fiziksel Windows/GPU/oyun/TV testi yapılmadı",
                    optiscaler_build={**core_receipt, "file": "opennr/OptiScaler.dll", "rebuilt": True,
                                      "inherited_pinned_binary": False, "runtime_tested": False},
                    mochi_build=mochi, nr_replay_build=replay, helper_host=helper,
                    release_validation=release_validation, effective_source_identity=identity,
                    verification_revisions={"binary_build": BINARY_REVISION, "assembled_source": revision,
                                            "inherited_binaries": BASE_REVISION})
    metadata["x86_transport"] = [dict(path=path, bytes=item["bytes"], sha256=item["sha256"],
        machine="AMD64" if path.endswith(".exe") else "I386",
        role="helper-process" if path.endswith(".exe") else "game-proxy",
        inherited_pinned_binary=item["inherited_pinned_binary"], rebuilt=item["rebuilt"],
        source_revision=item["source_revision"]) for path, item in binaries.items() if path.startswith("opennr/x86/")]
    metadata["x86_build"] = x86_receipt
    metadata["scene_depth_bridge"].update(toolchain="Clang 20.1.2 / LLD: x86 proxies and x64 helper host rebuilt",
                                           windows_gpu_verified=False, source_revision=BINARY_REVISION,
                                           helper_source_revision=helper_revision)
    metadata["d3d9_readback"].update(source_revision=BINARY_REVISION, sha256=binaries["opennr/x86/d3d9.dll"]["sha256"])
    metadata["nr_continuity"].update(source_revision=BINARY_REVISION)
    metadata["nr_transient_guard"].update(source_revision=BINARY_REVISION)
    metadata["release_140"]["inherited_feature_baseline"] = True
    metadata["release_141"] = {"source_reconstructed_from_verified_140": True,
        "lost_earlier_141_revision_recovered": False,
        "rebuilt_artifacts": list(replacements), "inherited_artifacts": list(inherited),
        "vendor_bytes_preserved": vendor_pins, "windows_gpu_game_tested": False}
    catalog = deepcopy(base_catalog)
    catalog["source_revision"] = revision
    for component in catalog["components"]:
        if component["id"] in ("core", "bridges"):
            component["version"] = "1.4.1"
        if component["id"] == "bridges":
            component["helper_host"] = deepcopy(helper)
        for item in component["files"]:
            item.update(record(stage / item["source"]))
    for filename in ("BUILD-INFO.json", "installer/h024/payload.json"):
        write_json(stage / filename, metadata)
    write_json(stage / "installer/components.json", catalog)
    write_json(args.x86_build / "build-result.json", x86_receipt)

    manifest = stage / "installer/critical-files.txt"
    critical = {line.split("\t")[1] for line in base_critical.splitlines() if line and not line.startswith("#")}
    critical.discard("1.4.0-OKU.md")
    critical.update(("1.4.1-OKU.md", "OKU-BENI.md", "KULLANIM.md", "BUILD-INFO.json",
                     "KUR.bat", "TANI.bat", "GERI-AL.bat", "KALDIR.bat"))
    critical.update(replacements)
    for folder in ("installer", "Teshis/NR-Tekrar"):
        critical.update(path.relative_to(stage).as_posix() for path in (stage / folder).rglob("*")
                        if path.is_file() and path != manifest and "__pycache__" not in path.parts and not path.name.endswith(".pyc"))
    manifest.write_text("".join(f"{sha(stage / name)}\t{name}\n" for name in sorted(critical)), encoding="utf-8")
    require(json.loads((stage / "BUILD-INFO.json").read_text())["helper_host"] ==
            json.loads((stage / "installer/h024/payload.json").read_text())["helper_host"] ==
            next(c for c in catalog["components"] if c["id"] == "bridges")["helper_host"], "Helper metadata equality failed")
    for target, expected in vendor_pins.items():
        require(record(stage / target) == expected, f"Vendor bytes changed during assembly: {target}")
    for target, item in binaries.items():
        require(record(stage / target) == {key: item[key] for key in ("bytes", "sha256")}, f"Final binary mismatch: {target}")
    require(git(source, "rev-parse", "HEAD") == revision, "Source HEAD changed during assembly")
    receipt = {"version": "1.4.1", "assembled_utc": datetime.now(timezone.utc).isoformat(),
               "source_revision": revision, "binary_source_revision": BINARY_REVISION,
               "inherited_source_revision": BASE_REVISION, "base_package_sha256": BASE_ZIP_SHA256,
               "effective_source_identity": identity, "stage": str(stage), "binaries": binaries,
               "helper_source_identity": helper_identity,
               "vendor_pins": vendor_pins, "runtime_rows": len(runtime_rows), "critical_files": len(critical),
               "critical_manifest": record(manifest), "runtime_manifest": record(runtime),
               "components": record(stage / "installer/components.json"),
               "payload": record(stage / "installer/h024/payload.json"), "build_info": record(stage / "BUILD-INFO.json"),
               "helper_metadata_equal": True, "validation_evidence": validation,
               "windows_gpu_executed": False, "assembly_byte_checks_passed": True}
    if args.zip:
        destination = args.zip.resolve()
        require(not destination.is_relative_to(stage), "ZIP output cannot be inside package stage")
        require(not destination.exists(), "ZIP already exists; choose a fresh output path")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1, allowZip64=True) as archive:
            for path in sorted(stage.rglob("*")):
                if path.is_file():
                    require(not path.is_symlink(), f"Linked package member: {path}")
                    archive.write(path, "Lemmylevni-1.4.1/" + path.relative_to(stage).as_posix())
        with zipfile.ZipFile(destination) as archive:
            require(archive.testzip() is None, "Final ZIP CRC failure")
            receipt["archive"] = {"file": str(destination), "members": len(archive.infolist()), **record(destination), "crc_verified": True}
    write_json(args.receipt, receipt)
    print(json.dumps({"assembly_receipt": str(args.receipt), "source_revision": revision,
                      "runtime_rows": len(runtime_rows), "critical_files": len(critical),
                      "archive": receipt.get("archive")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
