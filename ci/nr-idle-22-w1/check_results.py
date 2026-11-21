"""Independently verify the six W1 observations and their Windows build evidence."""
import argparse
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import struct
import sys

ROOT = Path(__file__).resolve().parent
SOURCE = "6746634143d6690866a6d5a352a854d1686fe65a"
TREE = "11318b38a2c140f19cbde7fa7dc3504decd0be07"
BACKEND = "OptiScaler/dlssnr/backend/"
HOST = BACKEND + "LmxxfBackend.cpp"
RUNTIME = BACKEND + "mochizuki_runtime/MochizukiNrRuntime.cpp"
HEADERS = (
    BACKEND + "MochizukiIdle.h",
    BACKEND + "lmxxf_runtime/LmxxfNrApi.h",
    BACKEND + "mochizuki_runtime/MochizukiNrControls.h",
)
SOURCE_PATHS = (HOST, BACKEND + "LmxxfBackend.h", RUNTIME, *HEADERS)
RANGES = {
    "Report": (HOST, 11672, 11998),
    "Read": (HOST, 12233, 12471),
    "TrackIdleQueue": (HOST, 14288, 14603),
    "ClearRuntimeStatus": (HOST, 21085, 21539),
    "SetStatus": (HOST, 19272, 19993),
    "RetainIdle": (HOST, 15691, 16317),
    "IdleTick": (HOST, 16318, 19010),
    "SubmitOwnLists": (HOST, 44172, 47985),
    "ReleaseIdle": (RUNTIME, 281032, 284662),
    "DrainWait": (RUNTIME, 85163, 85203),
}
MUTANTS = {
    "omit-host-queue": (
        "SubmitOwnLists", b"if (pendingJobInfo.job) TrackIdleQueue(q);", b"/* host queue registration omitted */"
    ),
    "skip-secondary-proof": (
        "ReleaseIdle", b"if (!q) return false;", b"if (!q) return false; if (q != s->queue) return true;"
    ),
}
LIMIT = 45000
MAX_FILE = 4 * 1024 * 1024
NATIVE_KIND = "windows-native"
SCOPE = dict(windowsNative=True, warp=True, physicalGpu=False, actualGame=False,
             privateHost=False, realVulkan=False, neuralInference=False)
VALID_CASES = (
    ("good", "blocked_host_queue"),
    ("good", "completed_host_queue"),
    ("good", "producer_escape_throw"),
    ("good", "builder_busy_retry"),
    ("omit-host-queue", "blocked_host_queue"),
    ("skip-secondary-proof", "blocked_host_queue"),
)
SNAPSHOT_FIELDS = (
    "state", "reason", "hostQueues", "retainedQueues", "liveSession", "retainedSession",
    "retainedModule", "quarantined", "cacheCleared", "releases", "deletes", "exports",
)
BLOCKED = (6, 3, 0, 2, False, True, True, True, True, 0, 0, 1)
RELEASED = (4, 0, 0, 0, False, False, False, False, True, 1, 1, 1)
THROWING = (6, 6, 0, 2, False, True, True, True, True, 0, 0, 0)
BUSY = (3, 2, 2, 0, True, False, False, False, False, 0, 0, 1)
RETRIED = (4, 0, 0, 0, False, False, False, False, True, 1, 1, 2)
LOCAL_INPUTS = (
    "native.cpp.in", "fixture_cleanup.h", "test_fixture_cleanup.cpp",
    "export_boundary.h", "test_export_boundary.cpp", "compose.py", "source-manifest.json",
    "check_results.py", "test_oracle.py", "evidence.py", "run-ci.ps1",
    *(f"source/{name}" for name in SOURCE_PATHS),
)
WORKFLOW = ".github/workflows/lemmylevni-22-native-idle-w1.yml"
COMPILER_FLAGS = ("/nologo", "/Bv", "/std:c++20", "/EHsc", "/MT", "/utf-8", "/W4", "/O2")
LINK_OPTIONS = ("d3d12.lib", "dxgi.lib", "dxguid.lib", "user32.lib", "kernel32.lib")
VERDICT = "Native W1 verified: 4 positive cases; 2 specific negatives."


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact(actual, expected, label):
    require(type(actual) is type(expected), f"{label}: unexpected type")
    if isinstance(expected, dict):
        require(actual.keys() == expected.keys(), f"{label}: unexpected or missing fields")
        for key, value in expected.items():
            exact(actual[key], value, f"{label}.{key}")
    else:
        require(actual == expected, f"{label}: expected {expected!r}, got {actual!r}")


def integer(value, minimum, maximum, label):
    require(type(value) is int and minimum <= value <= maximum, f"{label}: expected integer in [{minimum}, {maximum}]")


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, f"duplicate JSON key: {key}")
        obj[key] = value
    return obj


def invalid_constant(token):
    raise ValueError(f"invalid JSON constant: {token}")


def json_object(raw, label):
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=invalid_constant)
    except ValueError as exc:
        raise ValueError(f"{label}: {exc}") from exc
    require(type(obj) is dict, f"{label}: expected an object")
    return obj


def data(path):
    require(path.is_file() and not path.is_symlink(), f"missing or invalid evidence file: {path}")
    with path.open("rb") as stream:
        content = stream.read(MAX_FILE + 1)
    require(len(content) <= MAX_FILE, f"evidence file too large: {path}")
    return content


def read_json(path):
    return json_object(data(path), str(path))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def windows_path(value, label):
    require(type(value) is str and value.isascii() and "/" not in value, f"{label}: invalid Windows path")
    path = PureWindowsPath(value)
    require(path.is_absolute() and re.fullmatch(r"[A-Za-z]:", path.drive)
            and ".." not in path.parts and str(path) == value, f"{label}: expected canonical absolute drive path")
    return path


def verify_receipt(receipt, expected, label):
    elapsed = receipt.get("elapsedMs")
    integer(elapsed, 0, LIMIT, f"{label}.elapsedMs")
    exact(receipt, dict(expected, elapsedMs=elapsed, timedOut=False, limitMs=LIMIT), label)
    return elapsed


def verify_case(stdout, stderr, receipt, *, case, variant, kind, ci_head, origin, binary_hash, unit_hash):
    require((variant, case) in VALID_CASES, "unknown case or variant")
    failed = variant != "good"
    elapsed = verify_receipt(receipt, dict(
        kind=kind, ciHead=ci_head, source=SOURCE, variant=variant, case=case,
        command=[str(origin / "native.exe"), "--case", case], cwd=str(origin), exitCode=17 if failed else 0,
        binarySha256=binary_hash, nativeSha256=unit_hash, scope=SCOPE,
    ), "native receipt")
    require(stderr == b"", "native stderr contains diagnostics")
    require(stdout.endswith(b"\n"), "native stdout missing final newline")
    rows = stdout.splitlines()
    require(len(rows) == 2, "expected exactly two JSON Lines rows")
    observation = json_object(rows[0], "case")
    summary = json_object(rows[1], "summary")

    blocked = case == "blocked_host_queue"
    completed = case == "completed_host_queue"
    throwing = case == "producer_escape_throw"
    omitted = variant == "omit-host-queue"
    failure = "pending_q2_deleted" if failed else ""
    identity = dict(case=case, variant=variant, source=SOURCE, failure=failure)
    exact(summary, dict(identity, type="summary", passed=not failed, afterCleanup=True,
                        seriousStored=0, discarded=0, callbackSerious=0, deviceRemovedReason=0), "summary")
    if blocked and not failed:
        first, final = BLOCKED, BLOCKED
    elif throwing:
        first, final = THROWING, THROWING
    elif case == "builder_busy_retry":
        first, final = BUSY, RETRIED
    else:
        first, final = RELEASED, RELEASED
    for key in ("adapterVendor", "adapterDevice"):
        integer(observation.get(key), 0, 2**32 - 1, key)
    for key in ("q1", "q2"):
        integer(observation.get(key), 1, 2**64 - 1, key)
    require(observation["q1"] != observation["q2"], "q2 must differ from q1")
    time = observation.get("elapsedMs")
    integer(time, 2000 if blocked and not failed else 0, elapsed, "case.elapsedMs")
    exact(observation, dict(
        identity, type="case", warp=True, debugLayer=True, unfilteredCallback=True,
        adapterVendor=observation["adapterVendor"], adapterDevice=observation["adapterDevice"],
        q1=observation["q1"], q2=observation["q2"], runtimeKnownQueues=1,
        trackedQueues=1 if omitted else 2, trackedQ2=not omitted, gateInitial=0, completionInitial=0,
        gateDecision=1 if completed else 0, completionBefore=2 if completed else 0,
        completionDecision=2 if completed else 0, gateFinal=1, completionFinal=2,
        producerExecuted=True, consumerExecuted=not throwing, enqueueAccepted=False,
        enqueueCalls=1, retireCalls=1, consumerThrew=throwing, idleUntracked=throwing,
        mutexAccessibleAtExportBoundary=blocked, elapsedMs=time, earlyDelete=failed,
        readbackHex="11223344a5a5a5a5" if throwing else "1122334455667788",
        first=dict(zip(SNAPSHOT_FIELDS, first)), final=dict(zip(SNAPSHOT_FIELDS, final)),
        cleanupScope="fixture_guard_after_native_completion",
    ), "case")


def verify_inputs(inputs):
    trusted = {name: ROOT / name for name in LOCAL_INPUTS}
    trusted["workflow.yml"] = ROOT.parents[1] / WORKFLOW
    expected_inventory = set(trusted)
    found = {path.relative_to(inputs).as_posix() for path in inputs.rglob("*") if path.is_file()}
    require(found == expected_inventory, "W1 input inventory differs from the checked test inputs")
    input_hashes = {}
    for name, path in trusted.items():
        expected = data(path)
        require(data(inputs / name) == expected, f"copied input bytes differ: {name}")
        input_hashes[name] = digest(expected)
    return input_hashes


def verify_provenance(inputs, build, variant):
    snapshots = {name: data(inputs / "source" / name) for name in SOURCE_PATHS}
    expected_files = {}
    for name, raw in snapshots.items():
        blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        expected_files[name] = dict(bytes=len(raw), sha256=digest(raw), blob=blob)
    pinned = dict(commit=SOURCE, tree=TREE, files=expected_files)
    exact(read_json(inputs / "source-manifest.json"), pinned, "source-manifest")
    unit = data(inputs / "native.cpp.in")
    for name, marker in (("fixture_cleanup.h", b"// @@FixtureCleanup@@"),
                         ("export_boundary.h", b"// @@ExportBoundary@@")):
        require(unit.count(marker) == 1, f"{name}: fixture marker is missing or duplicated")
        unit = unit.replace(marker, data(inputs / name))
    exported_ranges = {}
    for tag, (path, start, end) in RANGES.items():
        original = snapshots[path][start:end]
        emitted = original
        if variant in MUTANTS:
            target, old, new = MUTANTS[variant]
            if tag == target:
                require(original.count(old) == 1, f"invalid mutant anchor: {tag}")
                emitted = original.replace(old, new)
        exported_ranges[tag] = dict(path=path, start=start, end=end, sha256=digest(original),
                                    emitted_sha256=digest(emitted))
        marker = f"// @@{tag}@@".encode()
        require(unit.count(marker) == 1, f"invalid template marker: {tag}")
        unit = unit.replace(marker, emitted)
    unit = unit.replace(b"@VARIANT@", variant.encode()).replace(b"@REV@", SOURCE.encode())
    actual = data(build / "native.cpp")
    require(actual == unit, f"{variant}: generated translation unit bytes differ")
    exact(read_json(build / "provenance.json"),
          dict(pinned, variant=variant, extracted=exported_ranges, native_sha256=digest(unit)), "provenance")
    for header in HEADERS:
        require(data(build / header) == snapshots[header], f"{variant}: copied include bytes differ: {header}")
    return digest(unit)


def x64_binary_hash(raw):
    require(len(raw) >= 64 and raw[:2] == b"MZ", "native.exe: missing DOS header")
    offset = struct.unpack_from("<I", raw, 60)[0]
    require(64 <= offset <= len(raw) - 26 and raw[offset:offset + 6] == b"PE\0\0\x64\x86"
            and raw[offset + 24:offset + 26] == b"\x0b\x02", "native.exe: missing x64 PE32+ header")
    return digest(raw)


def verify_prelude(root, ci_head, origin, compiler, python):
    discovery = read_json(root / "vswhere.json")
    command = discovery.get("command")
    require(type(command) is list and command, "vswhere receipt: missing command")
    vswhere = windows_path(command[0], "vswhere executable")
    require(vswhere.parts[-3:] == ("Microsoft Visual Studio", "Installer", "vswhere.exe"),
            "vswhere receipt: unexpected executable")
    verify_receipt(discovery, dict(
        kind="vswhere", ciHead=ci_head, source=SOURCE, cwd=str(origin), exitCode=0,
        command=[str(vswhere), "-latest", "-products", "*", "-requires",
                 "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath", "-utf8"],
    ), "vswhere receipt")
    require(data(root / "vswhere.stderr") == b"", "vswhere produced diagnostics")
    installation = windows_path(data(root / "vswhere.stdout").decode("utf-8-sig").strip(), "MSVC installation")
    require(installation in compiler.parents, "cl.exe is outside the discovered Visual Studio installation")

    verify_receipt(read_json(root / "selftest.json"), dict(
        kind="oracle-self-test", ciHead=ci_head, source=SOURCE, cwd=str(origin), exitCode=0,
        command=[str(python), "-B", str(origin / "inputs" / "test_oracle.py")],
    ), "oracle self-test receipt")
    require(data(root / "selftest.stderr") == b"", "oracle self-test produced diagnostics")
    stdout = data(root / "selftest.stdout").splitlines()
    require(stdout and stdout[0] == b"Provenance: synthetic-oracle-self-test (no native execution)"
            and stdout[-1] == b"OK", "missing successful oracle self-test output")


def verify_builds(root, ci_head, input_hashes):
    build = read_json(root / "build.json")
    origin = windows_path(build.get("root"), "build.root")
    work = windows_path(build.get("workRoot"), "build.workRoot")
    checkout = windows_path(build.get("checkout"), "build.checkout")
    compiler = windows_path(build.get("compiler"), "build.compiler")
    python = windows_path(build.get("python"), "build.python")
    require(work == origin.with_name(origin.name + "-work"), "build.workRoot must be separate from evidence")
    require(origin != checkout and checkout not in origin.parents and origin not in checkout.parents,
            "build.checkout must be separate from evidence")
    require(compiler.name.lower() == "cl.exe" and compiler.parent.name.lower() == "x64" and
            compiler.parent.parent.name.lower() == "hostx64", "bad compiler identity")
    version = build.get("compilerVersion")
    sdk = build.get("windowsSdkVersion")
    os_version = build.get("osVersion")
    require(type(version) is str and re.match(r"\d+\.\d+", version), "invalid compilerVersion")
    require(type(sdk) is str and re.fullmatch(r"\d+\.\d+\.\d+\.\d+", sdk), "invalid windowsSdkVersion")
    require(type(os_version) is str and os_version.startswith("Microsoft Windows NT "), "invalid osVersion")
    verify_prelude(root, ci_head, origin, compiler, python)
    variant_hashes = {}
    for variant in ("good", *MUTANTS):
        path = root / "build" / variant
        location = origin / "build" / variant
        expected_build = {"native.cpp", "native.exe", "provenance.json", *HEADERS}
        expected_build.update(f"{name}.{suffix}" for name in ("compose", "compile")
                              for suffix in ("json", "stdout", "stderr"))
        found = {file.relative_to(path).as_posix() for file in path.rglob("*") if file.is_file()}
        require(found == expected_build, f"{variant}: missing or unexpected build evidence")
        unit_hash = verify_provenance(root / "inputs", path, variant)
        binary_hash = x64_binary_hash(data(path / "native.exe"))
        variant_hashes[variant] = dict(
            nativeSha256=unit_hash, binarySha256=binary_hash, provenanceSha256=digest(data(path / "provenance.json")),
        )
        compose_command = [
            str(python), "-B", str(origin / "inputs" / "compose.py"),
            "--out", str(location), "--variant", variant,
        ]
        compile_command = [
            str(compiler), *COMPILER_FLAGS, str(location / "native.cpp"), f"/Fo{work / (variant + '.obj')}",
            f"/Fe{location / 'native.exe'}", "/link", f"/IMPLIB:{work / (variant + '.lib')}", *LINK_OPTIONS,
        ]
        for name, command, cwd in (("compose", compose_command, origin), ("compile", compile_command, work)):
            verify_receipt(read_json(path / f"{name}.json"), dict(
                kind=name, ciHead=ci_head, source=SOURCE, variant=variant, command=command, cwd=str(cwd), exitCode=0,
            ), f"{variant}.{name} receipt")
            data(path / f"{name}.stdout")
            data(path / f"{name}.stderr")
        require(data(path / "compile.stdout") or data(path / "compile.stderr"), f"{variant}: missing MSVC diagnostics")
    require(len({value["binarySha256"] for value in variant_hashes.values()}) == 3, "duplicated variant binaries")
    exact(build, dict(
        kind="w1-windows-build", ciHead=ci_head, source=SOURCE, root=str(origin), workRoot=str(work),
        checkout=str(checkout), compiler=str(compiler), python=str(python),
        compilerVersion=version, windowsSdkVersion=sdk,
        osVersion=os_version, architecture="X64", scope=SCOPE, inputs=input_hashes, variants=variant_hashes,
    ), "build")
    return origin, variant_hashes


def verify_all(root, ci_head):
    require(re.fullmatch(r"[0-9a-f]{40}", ci_head) and ci_head != SOURCE,
            "expected CI head must be a distinct 40-digit Git commit")
    require(not (root / "failure.txt").exists(), "runner recorded a failure")
    input_hashes = verify_inputs(root / "inputs")
    origin, variant_hashes = verify_builds(root, ci_head, input_hashes)
    expected_case_files = {
        f"{variant}/{case}.{suffix}"
        for variant, case in VALID_CASES for suffix in ("json", "stdout", "stderr")
    }
    cases = root / "cases"
    found = {path.relative_to(cases).as_posix() for path in cases.rglob("*") if path.is_file()}
    require(found == expected_case_files, "missing, duplicate or unexpected case evidence")
    verified = []
    for variant, case in VALID_CASES:
        stem = cases / variant / case
        hashes = variant_hashes[variant]
        receipt = read_json(stem.with_suffix(".json"))
        verify_case(data(stem.with_suffix(".stdout")), data(stem.with_suffix(".stderr")), receipt,
                    case=case, variant=variant, kind=NATIVE_KIND, ci_head=ci_head, origin=origin / "build" / variant,
                    binary_hash=hashes["binarySha256"], unit_hash=hashes["nativeSha256"])
        verified.append(dict(variant=variant, case=case, exitCode=receipt["exitCode"]))
    return dict(kind="w1-native-oracle", ciHead=ci_head, source=SOURCE, scope=SCOPE, cases=verified)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--ci-head", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--record", action="store_true")
    mode.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    try:
        verdict = verify_all(args.evidence, args.ci_head)
        path = args.evidence / "verification.json"
        if args.record:
            with path.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(verdict, indent=2) + "\n")
        else:
            exact(read_json(path), verdict, "stored oracle verdict")
            require(data(args.evidence / "verification.stdout").splitlines() == [VERDICT.encode()],
                    "missing successful in-run oracle stdout")
            require(data(args.evidence / "verification.stderr") == b"", "in-run oracle produced diagnostics")
            process = read_json(args.evidence / "verification.process.json")
            build = read_json(args.evidence / "build.json")
            origin = PureWindowsPath(build["root"])
            checkout = PureWindowsPath(build["checkout"])
            verify_receipt(process, dict(
                kind="oracle", ciHead=args.ci_head, source=SOURCE, exitCode=0, cwd=str(origin),
                command=[build["python"], "-B", str(checkout / "ci" / "nr-idle-22-w1" / "check_results.py"),
                         str(origin),
                         "--ci-head", args.ci_head, "--record"],
            ), "oracle process")
        print(VERDICT)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"W1 verification failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
