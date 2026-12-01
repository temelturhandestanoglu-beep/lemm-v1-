#!/usr/bin/env python3
"""CPU exercise of the actual Streamline tag inventory capture and logging bodies."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PINNED_115 = "b885f390ef6a8266ad364555c2e809855eb46ef7"
CPP = "OptiScaler/hooks/Streamline_Hooks.cpp"
HEADER = "OptiScaler/hooks/Streamline_Hooks.h"
FIXTURE = "tests/sl_tag_inventory116.cpp.in"


def block(source, signature):
    start = source.index(signature)
    end = source.index("{", start) + 1
    depth = 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


def run_inventory(*, baseline=False, out=None):
    if out is None:
        with tempfile.TemporaryDirectory() as temp:
            return run_inventory(baseline=baseline, out=Path(temp) / "inventory")

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)

    def read(path):
        return git("show", f"{PINNED_115}:{path}") if baseline else (ROOT / path).read_bytes()

    raw_cpp, raw_header = read(CPP), read(HEADER)
    cpp, header = raw_cpp.decode(), raw_header.decode()
    types = "\n".join(
        block(header, signature) + ";"
        for signature in (
            "enum class RRTagSource :",
            "struct RRTaggedResourceDiagnostic\n",
            "struct SLTaggedResourceInventoryEntry\n",
            "struct SLTagInventoryDiagnostics\n",
            "enum class RRNGXPointerKind :",
            "struct RRNGXPointerDiagnostic\n",
            "struct RRNGXPointerDiagnostics\n",
        )
    )
    capture = block(cpp, "static RRTaggedResourceDiagnostic CaptureSLResourceTag(")
    inventory = cpp[cpp.index(capture) + len(capture):cpp.index("static const char* GetNGXPointerKindName(")]
    bodies = "\n".join(
        cpp[cpp.index(prefix):cpp.index(";", cpp.index(prefix)) + 1]
        for prefix in (
            "std::mutex StreamlineHooks::rrSignalTagMutex",
            "SLTagInventoryDiagnostics StreamlineHooks::slTagInventoryDiagnostics",
            "RRNGXPointerDiagnostics StreamlineHooks::rrNGXPointerDiagnostics",
        )
    )
    bodies += "\n" + "\n".join(
        block(cpp, signature)
        for signature in (
            "static const char* GetRRTagSourceName(",
            "const char* StreamlineHooks::getSLBufferTypeName(",
            "static bool HasResourceMetadataChanged(",
            "static std::string GetD3D12DebugObjectName(",
        )
    )
    bodies += "\n" + capture + inventory + block(cpp, "void StreamlineHooks::resetRRInputInventoryDiagnostics(")

    fixture = (ROOT / FIXTURE).read_bytes()
    unit = fixture.decode().replace("// PRODUCTION_TYPES", types).replace("// PRODUCTION_BODIES", bodies)
    out.mkdir(parents=True, exist_ok=False)
    source = out / "inventory.cpp"
    source.write_text(unit)
    executable = out / "inventory"
    compile_command = [
        "g++", "-std=c++20", "-O1", "-Wall", "-Wextra", "-Werror",
        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-pthread",
        "-I", str(ROOT / "external/streamline"),
        "-I", str(ROOT / "external/magic_enum/include"),
        "-I", str(ROOT / "external/spdlog/include"),
        str(source), "-o", str(executable),
    ]
    revision = PINNED_115 if baseline else git("rev-parse", "HEAD").decode().strip()
    result = {
        "source_ref": revision,
        "source_tree": git("rev-parse", f"{revision}^{{tree}}").decode().strip(),
        "source_input": "git objects" if baseline else "worktree",
        "production_sha256": {
            path: hashlib.sha256(data).hexdigest()
            for path, data in ((CPP, raw_cpp), (HEADER, raw_header))
        },
        "fixture_sha256": hashlib.sha256(fixture).hexdigest(),
        "translation_unit_sha256": hashlib.sha256(unit.encode()).hexdigest(),
        "compile_command": compile_command,
        "run_command": [str(executable)],
    }
    try:
        compile_result = subprocess.run(compile_command, cwd=ROOT, capture_output=True)
        (out / "compile.stdout.log").write_bytes(compile_result.stdout)
        (out / "compile.stderr.log").write_bytes(compile_result.stderr)
        result["compile_exit"] = compile_result.returncode
        if compile_result.returncode:
            print(compile_result.stderr.decode(), end="")
            return compile_result.returncode
        try:
            run_result = subprocess.run([str(executable)], cwd=ROOT, capture_output=True, timeout=25)
            stdout, stderr, status = run_result.stdout, run_result.stderr, run_result.returncode
        except subprocess.TimeoutExpired as error:
            stdout, stderr, status = error.stdout or b"", error.stderr or b"", 124
        (out / "runtime.stdout.log").write_bytes(stdout)
        (out / "runtime.stderr.log").write_bytes(stderr)
        checks = [line for line in stdout.decode().splitlines() if line.startswith(("PASS ", "FAIL "))]
        result.update(run_exit=status, pass_count=sum(line.startswith("PASS ") for line in checks),
                      fail_count=sum(line.startswith("FAIL ") for line in checks), checks=checks)
        for line in checks:
            print(line)
        print(f"SL tag inventory: {result['pass_count']} passed, {result['fail_count']} failed, exit {status}")
        if stderr:
            print(stderr.decode(), end="")
        return status
    finally:
        executable.unlink(missing_ok=True)
        (out / "results.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(run_inventory(baseline=args.baseline, out=args.out.resolve()))
