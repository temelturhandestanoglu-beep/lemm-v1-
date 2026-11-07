#!/usr/bin/env python3
"""Snapshot and verify one clean H024 Release|x64 build; never execute the DLL.

Before building:
  python verify-h024-build.py --snapshot-only --repo REPO --build-script BUILD_PY --output SNAPSHOT
After building:
  python verify-h024-build.py --repo REPO --build BUILD --baseline-dll H023_DLL \
    --llvm-root WINDOWS_CROSS --snapshot SNAPSHOT --execution-record EXECUTION_JSON --output REPORT

Execution JSON must record the actual argv, cwd, returncode, started_utc and
finished_utc of the build process. --build-log optionally checks its full stdout.
Only the new commands.json is used; historical incremental journals are irrelevant.
"""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import shlex
import stat
import subprocess
import sys
import xml.etree.ElementTree as ET

H023_SHA256 = "c97885d5178114a1e9afc1437e64dbf1ae70c4f3092480e02630f2bac137398a"
IGNORED_DIRS = {".git", ".superpowers", "__pycache__", ".pytest_cache"}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n")


def absolute(path, cwd):
    path = Path(path)
    return Path(os.path.abspath(path if path.is_absolute() else Path(cwd) / path))


def condition_enabled(condition):
    if not condition:
        return True
    value = condition.replace("$(Configuration)", "Release").replace("$(Platform)", "x64")
    match = re.fullmatch(r"\s*'([^']*)'\s*(==|!=)\s*'([^']*)'\s*", value)
    require(match is not None, "Unsupported project condition: " + condition)
    equal = match[1].casefold() == match[3].casefold()
    return equal if match[2] == "==" else not equal


def project_units(repo):
    project = repo / "OptiScaler"
    units = []
    root = ET.parse(project / "OptiScaler.vcxproj").getroot()
    for group in root.findall("{*}ItemGroup"):
        if not condition_enabled(group.attrib.get("Condition", "")):
            continue
        for element in group.findall("{*}ClCompile"):
            if "Include" not in element.attrib or not condition_enabled(element.attrib.get("Condition", "")):
                continue
            excluded = False
            for child in element.findall("{*}ExcludedFromBuild"):
                if condition_enabled(child.attrib.get("Condition", "")):
                    excluded = (child.text or "").strip().lower() == "true"
            if excluded:
                continue
            for raw in element.attrib["Include"].split(";"):
                if not raw or "%(" in raw:
                    continue
                raw = raw.replace("$(ProjectDir)", str(project) + "/").replace("$(SolutionDir)", str(repo) + "/").replace("\\", "/")
                require("$(" not in raw, "Unresolved project source path: " + raw)
                path = absolute(raw, project)
                require(path.is_file(), "Project source missing: " + str(path))
                if path.name != "pch.cpp":
                    units.append(path.relative_to(repo).as_posix())
    require(len(units) == len(set(units)), "Duplicate project compilation inventory")
    return sorted(units)


def require_plain_source_path(path):
    info = path.lstat()
    require(not stat.S_ISLNK(info.st_mode) and
            not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            "Source link/reparse point is not supported: " + str(path))


def source_files(repo):
    result = {}
    # Bind all vendored inputs, including runtime data, before and after the
    # build. source_identity() selects the host-source subset from this snapshot.
    for name in ("OptiScaler", "external", "tools", "third_party"):
        root = repo / name
        if not root.exists() and not root.is_symlink():
            continue
        require_plain_source_path(root)
        require(root.is_dir(), "Source root is not a directory: " + str(root))
        for directory, dirs, files in os.walk(root, followlinks=False):
            dirs[:] = sorted(d for d in dirs if d.casefold() not in IGNORED_DIRS)
            for dirname in dirs:
                require_plain_source_path(Path(directory) / dirname)
            for filename in sorted(files):
                path = Path(directory) / filename
                if filename.casefold() == ".git":
                    continue
                require_plain_source_path(path)
                if path.is_file():
                    result[path.relative_to(repo).as_posix()] = sha(path)
    for name in ("OptiScaler.ini", "OptiScaler.sln", ".gitmodules", "Directory.Build.props", "Directory.Build.targets"):
        path = repo / name
        if path.is_file():
            result[name] = sha(path)
    return dict(sorted(result.items()))


def git_head(repo):
    run = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True)
    return run.stdout.strip() if run.returncode == 0 else None


def snapshot(args):
    repo = args.repo.resolve()
    units = project_units(repo)
    require(len(units) == args.expected_units, "Unexpected project translation-unit count")
    builder = args.build_script.resolve()
    require(builder.is_file(), "Build script missing")
    result = {"schema": "h024-clean-build-source-v1", "created_at": datetime.now(timezone.utc).isoformat(),
              "repo": str(repo), "configuration": "Release|x64", "git_head": git_head(repo),
              "translation_units": units, "files": source_files(repo),
              "build_script": {"path": str(builder), "sha256": sha(builder)}}
    write_json(args.output, result)
    return {"snapshot": str(args.output), "translation_units": len(units), "files": len(result["files"])}


def compare_inventory(expected, actual):
    require(Counter(expected) == Counter(actual) and len(actual) == len(set(actual)),
            "Project/build compilation inventory differs: missing=" + repr(sorted(set(expected) - set(actual))) +
            ", unexpected=" + repr(sorted(set(actual) - set(expected))) +
            ", duplicates=" + repr(sorted(x for x, n in Counter(actual).items() if n > 1)))


def parse_exports(text):
    exports = []
    for body in re.findall(r"(?m)^Export \{\s*\n(.*?)^\}", text, re.S):
        ordinal = re.search(r"(?m)^\s*Ordinal:\s*(\d+)\s*$", body)
        name = re.search(r"(?m)^\s*Name:[ \t]*([^\r\n]*)", body)
        require(ordinal is not None and name is not None, "Malformed PE export")
        exports.append((int(ordinal[1]), name[1].strip()))
    require(exports and len(exports) == len(set(exports)), "Empty or duplicate PE exports")
    return sorted(exports)


def compare_exports(old, new):
    require(old == new, "Public H023 export names/ordinals changed")


def parse_imports(text):
    result = []
    for kind, body in re.findall(r"(?m)^(Import|DelayImport) \{\s*\n(.*?)^\}", text, re.S):
        name = re.search(r"(?m)^\s*Name:[ \t]*([^\r\n]+)", body)
        require(name is not None, "Malformed PE import")
        symbols = [line.strip() for line in re.findall(r"(?m)^\s*Symbol:[ \t]*([^\r\n]*)", body)]
        result.append({"kind": kind, "name": name[1].strip(), "symbols_with_hints_or_ordinals": symbols})
    return result


def present_addresses(text):
    entrypoints = {}
    for method in ("Present", "Present1"):
        for cls in ("WrappedIDXGISwapChain4", "NeuralHubXeFGInternalSwapChain"):
            prefix = "?" + method + "@" + cls + "@@"
            matches = set()
            for line in text.splitlines():
                columns = line.split()
                for i, token in enumerate(columns[:-1]):
                    if token.startswith(prefix):
                        address = columns[i + 1]
                        require(re.fullmatch(r"(?:0x)?[0-9a-fA-F]+", address), "Malformed map address")
                        matches.add(int(address, 16))
            require(len(matches) == 1, "Missing/ambiguous linked method: " + cls + "::" + method)
            entrypoints[cls + "::" + method] = next(iter(matches))
        require(entrypoints["WrappedIDXGISwapChain4::" + method] != entrypoints["NeuralHubXeFGInternalSwapChain::" + method],
                "Linker folded source and internal Present entrypoints: " + method)
    return {key: f"0x{value:016x}" for key, value in entrypoints.items()}


def option(argv, name):
    for i, arg in enumerate(argv):
        if arg == name:
            require(i + 1 < len(argv), "Option has no value: " + name)
            return argv[i + 1]
        if arg.startswith(name + "="):
            return arg.split("=", 1)[1]
    return None


def source_identity(files, revision):
    extensions = {".c", ".cc", ".cpp", ".h", ".hpp", ".inl", ".inc", ".hlsl", ".hlsli",
                  ".vcxproj", ".props", ".targets", ".rc", ".def", ".cso", ".spv"}
    excluded = re.compile(r"(^|/)(x64|Win32|obj|Release|Debug|ReleaseDebug|\.vs|\.git|\.superpowers|__pycache__|\.pytest_cache)(/|$)", re.I)
    entries = []
    # Match the real PowerShell generator: a conservative source-input superset,
    # including every vendored header/transitive include, without hashing external
    # SDKs or runtime/model payloads. Fully qualified keys cannot alias across roots.
    for name, digest in files.items():
        if not name.startswith(("OptiScaler/", "third_party/")):
            continue
        path = Path(name)
        if path.suffix.lower() in extensions and not excluded.search(name) and not path.name.lower().startswith("resource_build_"):
            entries.append(name + ":" + digest)
    generator = "tools/write-amd-graphics-source-id.ps1"
    require(generator in files, "Source-identity generator absent from snapshot")
    entries.append(generator + ":" + files[generator])
    entries.sort(key=lambda value: value.encode("utf-16-be", errors="surrogatepass"))
    return revision + "+host-src-" + hashlib.sha256("\n".join(entries).encode("utf-8")).hexdigest()


def verify(args):
    repo, build = args.repo.resolve(), args.build.resolve()
    evidence = args.output.resolve().parent / (args.output.stem + "-evidence")
    evidence.mkdir(parents=True, exist_ok=True)
    snap = json.loads(args.snapshot.read_text())
    current_files = source_files(repo)
    require(snap["files"] == current_files, "Source/vendor contents differ from pre-build snapshot")
    expected = project_units(repo)
    require(expected == snap["translation_units"] and len(expected) == args.expected_units,
            "Project inventory changed or unexpected translation-unit count")
    execution = json.loads(args.execution_record.read_text())
    require(execution.get("returncode") == 0, "Build execution did not exit successfully")
    argv = execution.get("argv")
    require(isinstance(argv, list) and all(isinstance(x, str) for x in argv), "Build argv provenance missing")
    require("--clean" in argv, "Build invocation was not explicitly clean")
    require(not any(x == bad or x.startswith(bad + "=") for x in argv
                    for bad in ("--only", "--reuse-objects-except", "--skip-generate")),
            "Build invocation requests partial/reused/generated-input-skipping work")
    cwd = execution.get("cwd")
    require(isinstance(cwd, str), "Build cwd provenance missing")
    require(option(argv, "--repo") is not None and absolute(option(argv, "--repo"), cwd) == repo, "Build record repo differs")
    require(option(argv, "--out") is not None and absolute(option(argv, "--out"), cwd) == build, "Build record output differs")
    start = datetime.fromisoformat(execution["started_utc"].replace("Z", "+00:00"))
    end = datetime.fromisoformat(execution["finished_utc"].replace("Z", "+00:00"))
    created = datetime.fromisoformat(snap["created_at"].replace("Z", "+00:00"))
    require(created <= start <= end, "Source snapshot/build chronology is invalid")
    builder = args.build_script.resolve() if args.build_script else Path(snap["build_script"]["path"])
    require(builder.is_file() and sha(builder) == snap["build_script"]["sha256"], "Build driver changed after snapshot")
    require(any(absolute(x, cwd) == builder for x in argv if x.endswith(".py")), "Recorded argv does not run snapshotted build driver")

    result = json.loads((build / "build-result.json").read_text())
    dll = build / "OptiScaler.dll"
    require(dll.is_file() and sha(dll) == result["sha256"] and dll.stat().st_size == result["bytes"], "DLL/build-result hash or size differs")
    require(not result.get("controlled_incremental_rebuild"), "Result describes an incremental build")
    require(result["compiled_translation_units"] == args.expected_units, "Build-result translation-unit count differs")
    revision = result["source_revision"]
    require(re.fullmatch(r"[0-9a-f]{12,40}", revision), "Invalid source revision")
    require(snap.get("git_head") and snap["git_head"].startswith(revision), "Source revision differs from snapshot")
    head = git_head(repo)
    require(head is None or head == snap["git_head"], "Repository HEAD changed since snapshot")

    commands = json.loads((build / "commands.json").read_text())
    require(isinstance(commands, list), "Malformed commands.json")
    names = [entry["name"] for entry in commands]
    required = {"generate-source-identity", "generate-optical-flow", "resource", "link"}
    use_pch = "--no-pch" not in argv
    if use_pch:
        required.add("pch")
    require(required <= set(names) and all(names.count(x) == 1 for x in required), "Missing/duplicate mandatory build stages")
    actual, objects, command_files = [], [], {}
    for entry in commands:
        name, command = entry["name"], entry["command"]
        require(re.fullmatch(r"[A-Za-z0-9_.-]+", name), "Unsafe command-log name")
        require(entry.get("returncode", 0) == 0, "Failed build stage: " + name)
        log = build / (name + ".log")
        require(log.is_file(), "Build stage log missing: " + name)
        command_files[log.name] = sha(log)
        if "/c" not in command:
            continue
        require("--" in command and command.index("--") + 2 == len(command), "Ambiguous compiler source argument")
        source = absolute(command[-1], entry["cwd"])
        relative = source.relative_to(repo).as_posix()
        require("--target=x86_64-pc-windows-msvc" in command and "--driver-mode=cl" in command and
                "/DNDEBUG" in command and "/O2" in command and "/MD" in command, "Compilation is not expected Release|x64 MSVC ABI")
        objarg = [x[3:] for x in command if x.startswith("/Fo")]
        require(len(objarg) == 1, "Missing/ambiguous compile object output")
        obj = absolute(objarg[0], entry["cwd"])
        require(obj.is_relative_to(build / "obj") and obj.is_file(), "Compiled object missing/outside build: " + relative)
        objects.append(str(obj))
        if source.name != "pch.cpp":
            actual.append(relative)
            fingerprint = obj.with_suffix(".fingerprint")
            require(fingerprint.is_file() and re.fullmatch(r"[0-9a-f]{64}", fingerprint.read_text().strip()),
                    "Successful compilation fingerprint missing: " + relative)
    compare_inventory(expected, actual)
    require(len(objects) == args.expected_units + int(use_pch), "Unexpected PCH/object inventory")
    require(len(set(objects)) == len(objects), "Duplicate compile object outputs")

    link_entry = next(entry for entry in commands if entry["name"] == "link")
    response_args = [x[1:] for x in link_entry["command"] if x.startswith("@")]
    require(len(response_args) == 1, "Expected one link response file")
    response = absolute(response_args[0], link_entry["cwd"])
    require(response.is_relative_to(build), "Link response file outside build")
    link_args = shlex.split(response.read_text())
    linked_objects = [str(absolute(x, link_entry["cwd"])) for x in link_args if x.lower().endswith(".obj")]
    require(Counter(linked_objects) == Counter(objects), "Linked object inventory differs from full compilation")
    for flag in ("/DLL", "/MACHINE:X64", "/INCREMENTAL:NO", "/OPT:REF", "/OPT:ICF"):
        require(flag in link_args, "Required Release linker flag missing: " + flag)
    require("/OUT:" + str(dll) in link_args, "Linker DLL output differs")
    require("/MAP:" + str(build / "OptiScaler.map") in link_args, "Linker map output differs")
    require("/DEF:" + str(repo / "OptiScaler/Source.def") in link_args, "Export definition file differs")
    require(str(build / "obj/OptiScaler.res") in link_args, "Generated resource omitted from link")

    identity_header = build / "obj/amd_graphics_source_id.h"
    match = re.search(r'#define AMD_GRAPHICS_SOURCE_ID "([^"]+)"', identity_header.read_text())
    require(match is not None, "Generated source identity missing")
    identity = match[1]
    require(identity == source_identity(current_files, revision), "Generated source identity does not describe snapshotted source")
    data = dll.read_bytes()
    require(identity.encode("ascii") in data, "Generated source identity missing from final DLL")
    require(b"Daniel09 OptiFG" in data, "Native FFX feature marker missing from DLL")
    baseline_sha = sha(args.baseline_dll)
    require(baseline_sha == args.baseline_sha256, "Provided baseline is not the pinned H023 DLL")
    require(sha(dll) != baseline_sha, "Final DLL is byte-identical to H023")
    env = os.environ.copy()
    env["LD_LIBRARY_PATH"] = str(args.llvm_root / "usr/lib/x86_64-linux-gnu") + (":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")
    readobj = args.llvm_root / "usr/lib/llvm-20/bin/llvm-readobj"

    def inspect(path, label):
        text = subprocess.check_output([str(readobj), "--file-headers", "--coff-exports", "--coff-imports", str(path)], env=env, text=True)
        (evidence / (label + "-readobj.txt")).write_text(text)
        require("IMAGE_FILE_MACHINE_AMD64" in text and "IMAGE_FILE_DLL" in text, "Expected AMD64 Windows DLL: " + label)
        return parse_exports(text), parse_imports(text)

    old_exports, old_imports = inspect(args.baseline_dll, "h023")
    new_exports, new_imports = inspect(dll, "h024")
    compare_exports(old_exports, new_exports)
    write_json(evidence / "exports.json", {"h023": old_exports, "h024": new_exports})
    write_json(evidence / "imports.json", {"h023": old_imports, "h024": new_imports})
    entrypoints = present_addresses((build / "OptiScaler.map").read_text())
    if args.build_log:
        log = args.build_log.read_text(errors="replace")
        require("BUILD OK" in log and not re.search(r"(?m)^(FAIL |COMPILE FAILED|CACHED )", log), "Full build stdout records a failure/cache reuse")
        compare_inventory(expected, re.findall(r"(?m)^COMPILED (.+)$", log))
        command_files[str(args.build_log)] = sha(args.build_log)
    generated = {str(p.relative_to(build)): sha(p) for p in sorted((build / "obj").rglob("*"))
                 if p.is_file() and p.suffix.lower() in {".h", ".hpp", ".inc", ".hlsl", ".hlsli"}}
    evidence_hashes = {name: sha(build / name) for name in ("build-result.json", "commands.json", "link.rsp", "OptiScaler.map")}
    output = {"passed": True, "full_clean_compile": True, "configuration": "Release|x64",
              "sha256": sha(dll), "bytes": len(data), "baseline_sha256": baseline_sha,
              "machine": "AMD64", "translation_units": len(actual), "exports": len(new_exports),
              "exports_match_h023": True, "embedded_graphics_source_identity": identity,
              "distinct_source_and_internal_present_entrypoints": entrypoints,
              "imports_report": str(evidence / "imports.json"),
              "import_modules": [{"kind": x["kind"], "name": x["name"]} for x in new_imports],
              "source_files_verified": len(current_files), "snapshot_sha256": sha(args.snapshot),
              "execution_record_sha256": sha(args.execution_record), "build_driver_sha256": sha(builder),
              "build_evidence_sha256": evidence_hashes, "stage_logs_sha256": command_files,
              "generated_inputs_sha256": generated, "enumerated_translation_units": sorted(actual),
              "gpu_game_executed": False, "windows_dll_executed": False}
    write_json(args.output, output)
    return {key: value for key, value in output.items() if key not in
            {"stage_logs_sha256", "enumerated_translation_units", "generated_inputs_sha256", "import_modules"}}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--snapshot-only", action="store_true")
    parser.add_argument("--build", type=Path)
    parser.add_argument("--baseline-dll", type=Path)
    parser.add_argument("--baseline-sha256", default=H023_SHA256)
    parser.add_argument("--llvm-root", type=Path, help="windows-cross directory, containing usr/lib/llvm-20")
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--execution-record", type=Path)
    parser.add_argument("--build-log", type=Path)
    parser.add_argument("--build-script", type=Path)
    parser.add_argument("--expected-units", type=int, default=272)
    args = parser.parse_args()
    required = ("build_script",) if args.snapshot_only else ("build", "baseline_dll", "llvm_root", "snapshot", "execution_record")
    for name in required:
        if getattr(args, name) is None:
            parser.error("--" + name.replace("_", "-") + " is required in this mode")
    try:
        summary = snapshot(args) if args.snapshot_only else verify(args)
        print(json.dumps(summary, indent=2))
        return 0
    except (RuntimeError, ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        write_json(args.output, {"passed": False, "error": str(error), "gpu_game_executed": False})
        print("VERIFICATION FAILED: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
