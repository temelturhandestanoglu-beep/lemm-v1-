#!/usr/bin/env python3
"""Run exact Agility decision bodies against real temporary filesystem states.

Catches the regression where absent/non-file/unresolvable D3D12Core.dll still
enables Agility or starts developer-mode detours / SetSDKVersion. Preserves the
explicit preference, existing OS/version gates, SDK version and relative path.
This is host logic acceptance with named Windows API boundaries, not native DLL
loading or validation of the contents of a real D3D12Core.dll.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile


def sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def extract(value: bytes, begin: bytes, end: bytes) -> tuple[bytes, dict]:
    if value.count(begin) != 1 or value.count(end) != 1:
        raise ValueError(f"Ambiguous exact extraction: {begin!r} -> {end!r}")
    start, stop = value.index(begin), value.index(end)
    if stop <= start:
        raise ValueError("Reversed exact extraction")
    result = value[start:stop]
    return result, dict(byte_start=start, byte_end=stop,
                       first_line=value[:start].count(b"\n") + 1,
                       last_line=value[:stop].count(b"\n") + 1,
                       bytes=len(result), sha256=sha(result))


# Expectations are literal outcomes for each branch, not recomputed from source.
# name, filesystem, preference, Windows10, Wine, gameSDK, calls, after, volatile
CASES = [
    ("missing-explicit-true", "missing", "true", 1, 0, 610, 0, True, False),
    ("present-explicit-true", "file", "true", 1, 0, 610, 1, True, False),
    ("present-explicit-true-win11", "file", "true", 0, 0, 610, 1, True, False),
    ("present-explicit-true-wine", "file", "true", 1, 1, 610, 1, True, False),
    ("present-explicit-true-newer-sdk", "file", "true", 1, 0, 616, 1, True, False),
    ("directory-explicit-true", "directory", "true", 1, 0, 610, 0, True, False),
    ("lookup-error-explicit-true", "loop", "true", 1, 0, 610, 0, True, False),
    ("present-explicit-false", "file", "false", 1, 0, 610, 0, False, False),
    ("missing-explicit-false", "missing", "false", 1, 0, 610, 0, False, False),
    ("missing-auto-win10", "missing", "unset", 1, 0, 610, 0, None, False),
    ("present-auto-win10", "file", "unset", 1, 0, 610, 1, True, True),
    ("directory-auto-win10", "directory", "unset", 1, 0, 610, 0, None, False),
    ("lookup-error-auto-win10", "loop", "unset", 1, 0, 610, 0, None, False),
    ("present-auto-win11", "file", "unset", 0, 0, 610, 0, None, False),
    ("missing-auto-win11", "missing", "unset", 0, 0, 610, 0, None, False),
    ("present-auto-wine", "file", "unset", 1, 1, 610, 0, None, False),
    ("present-auto-current-sdk", "file", "unset", 1, 0, 615, 0, None, False),
    ("present-auto-newer-sdk", "file", "unset", 1, 0, 616, 0, None, False),
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    inputs = {
        name: (repo / name).read_bytes() for name in
        ("OptiScaler/dllmain.cpp", "OptiScaler/Config.h",
         "tests/agility_runtime23.cpp.in", "tests/test_agility_runtime23.py")
    }
    blocks = []
    generated = inputs["tests/agility_runtime23.cpp.in"]
    for marker, name, begin, end in [
        (b"@OPTIONAL@", "OptiScaler/Config.h", b"enum HasDefaultValue", b"constexpr inline int UnboundKey"),
        (b"@UPGRADE@", "OptiScaler/dllmain.cpp", b"UINT customD3D12SDKVersion", b"// Remembers the plugin"),
        (b"@AUTOMATIC@", "OptiScaler/dllmain.cpp", b"    auto gameAgilityVersion = CheckAgilitySDK(exeModule);", b"    // SpecialK"),
    ]:
        data, receipt = extract(inputs[name], begin, end)
        receipt.update(source=name, marker=marker.decode())
        blocks.append(receipt)
        if generated.count(marker) != 1:
            raise ValueError(f"Missing/repeated template marker {marker!r}")
        generated = generated.replace(marker, data)
    for block in blocks:
        exact = inputs[block["source"]][block["byte_start"]:block["byte_end"]]
        if generated.count(exact) != 1:
            raise ValueError("Inserted production bytes changed")
    manifest = dict(schema="agility-runtime23-source-1", proof_scope="Exact source decisions and CustomOptional; host filesystem, controlled Windows/Detours/COM boundaries",
                    inputs=[dict(path=name, bytes=len(data), sha256=sha(data)) for name, data in inputs.items()],
                    extractions=blocks, generated_sha256=sha(generated),
                    controlled_dependencies=["GetProcAddress/developer mode, Detours, GetInterface and SetSDKVersion are counting success boundaries",
                                             "State OS flags and game SDK exports are explicit inputs",
                                             "Host std::filesystem is real; only Windows wide relative-path result/separators are adapted",
                                             "Lookup failure uses a real self-referential symlink (ELOOP), not Windows ACL denial"],
                    not_covered=["Native Windows module load", "D3D12Core PE contents and architecture", "Windows ACL semantics", "Filesystem changes between check and SDK load"])
    (out / "input-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    cpp, exe = out / "agility_runtime23.cpp", out / "agility_runtime23"
    cpp.write_bytes(generated)
    command = [os.environ.get("CXX", "g++"), "-std=c++20", "-O1", "-Wall", "-Wextra", "-Werror",
               "-Wno-unused-parameter", "-Wno-unused-function", str(cpp), "-o", str(exe)]
    (out / "compile.json").write_text(json.dumps(command, indent=2) + "\n")
    build = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(build.stdout + build.stderr)
    if build.returncode:
        print(build.stdout + build.stderr)
        return 2
    results = []
    for name, shape, preference, win10, wine, game, calls, after, volatile in CASES:
        with tempfile.TemporaryDirectory(prefix="agility23-") as temporary:
            root = Path(temporary)
            folder = root / "game/mods/OptiScaler/D3D12_OptiScaler"
            folder.mkdir(parents=True)
            core = folder / "D3D12Core.dll"
            if shape == "file": core.write_bytes(b"test presence only; not a Windows DLL")
            elif shape == "directory": core.mkdir()
            elif shape == "loop": core.symlink_to("D3D12Core.dll")
            (root / "unrelated-cwd").mkdir()
            run = subprocess.run([str(exe), name, str(root), preference, str(win10), str(wine), str(game)],
                                 cwd=root / "unrelated-cwd", capture_output=True, text=True, timeout=10)
            errors = []
            try: observed = json.loads(run.stdout)
            except ValueError: observed = {}; errors.append("output is not a single JSON receipt")
            expected = dict(case=name, before={"unset": None, "true": True, "false": False}[preference],
                            after=after, chosen={"unset": None, "true": True, "false": False}[preference],
                            volatile=volatile, volatile_writes=int(volatile), get_proc=calls,
                            detour_begin=calls * 2, detour_attach=calls, detour_detach=calls,
                            detour_commit=calls * 2, get_interface=calls, set_sdk=calls,
                            sdk_version=615 if calls else 0,
                            sdk_path="mods\\OptiScaler\\D3D12_OptiScaler\\" if calls else "", error="")
            if run.returncode: errors.append(f"exit {run.returncode}")
            for key, want in expected.items():
                if key not in observed or observed[key] != want:
                    errors.append(f"{key}: expected {want!r}, got {observed.get(key)!r}")
            results.append(dict(case=name, shape=shape, exit=run.returncode, passed=not errors,
                                observed=observed, expected=expected, errors=errors, stdout=run.stdout, stderr=run.stderr))
            print(("PASS " if not errors else "FAIL ") + name)
            for error in errors: print("  " + error)
    receipt = dict(schema="agility-runtime23-results-1", generated_sha256=sha(generated),
                   executable_sha256=sha(exe.read_bytes()), cases=results,
                   passed=sum(row["passed"] for row in results), total=len(results))
    (out / "results.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"{receipt['passed']}/{receipt['total']} Agility cases passed")
    return 0 if receipt["passed"] == receipt["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
