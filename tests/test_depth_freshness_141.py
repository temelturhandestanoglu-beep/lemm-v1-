#!/usr/bin/env python3
"""Compile real depth Present/Draw/Clear paths against CPU resource-boundary fixtures."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


def method(text, signature):
    start = text.index(signature)
    end = text.index("{", start) + 1
    level = 1
    while level:
        level += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    fixture = Path(__file__).with_name("depth_freshness_fixture.cpp.in").read_text()
    paths = {
        9: ("tools/dx9-x86/d3d9_scene_depth.h", (
            "bool Present(IDirect3DDevice9* d)", "void Draw(IDirect3DDevice9* d)",
            "void Clear(IDirect3DDevice9* d, DWORD flags, float z)", "void Answered(bool taken)",
            "void QuarantineShared(", "void ReleaseQuarantinedShared()", "void ReleaseLocked()")),
        32: ("tools/dx9-x86/proxy_dxgi.cpp", (
            "bool Present(ID3D11DeviceContext* c)", "void Count()",
            "void Cleared(ID3D11DeviceContext* c, ID3D11DepthStencilView* view, float depth)",
            "void Answered(bool taken)", "void QuarantineShared()")),
        64: ("OptiScaler/with_dx12/dx11_scene_depth.h", (
            "Frame Present(ID3D11DeviceContext* c)", "void Count()",
            "void Cleared(ID3D11DeviceContext* c, ID3D11DepthStencilView* view, float depth)")),
    }
    results = []
    for kind, (relative, signatures) in paths.items():
        text = (root / relative).read_text()
        production = "\n".join(method(text, signature) for signature in signatures)
        constants = "\n".join(re.search(pattern, text).group() for pattern in (
            r"static constexpr unsigned Slots = \d+;",
            r"static constexpr UINT MinDraws = \d+;",
            r"static constexpr unsigned OnAfter = \d+, OffAfter = \d+;"))
        unit = out / f"depth-{kind}.cpp"
        unit.write_text(f"#define DEPTH_KIND {kind}\n" + fixture.replace(
            "// @@PRODUCTION_METHODS@@", production).replace("// @@PRODUCTION_CONSTANTS@@", constants))
        binary = out / f"depth-{kind}"
        commands = [("build", ["g++", "-std=c++20", "-O2", "-Wall", "-Wextra", str(unit), "-o", str(binary)]),
                    ("run", [str(binary)])]
        item = {"path": relative, "sha256": hashlib.sha256((root / relative).read_bytes()).hexdigest(), "steps": []}
        for name, command in commands:
            run = subprocess.run(command, capture_output=True, text=True)
            output = run.stdout + run.stderr
            (out / f"depth-{kind}-{name}.log").write_text(output)
            item["steps"].append({"name": name, "exit_code": run.returncode, "command": command})
            if name == "run" or run.returncode:
                print(output, end="")
            if run.returncode and name == "build":
                break
        item["passed"] = len(item["steps"]) == 2 and all(s["exit_code"] == 0 for s in item["steps"])
        results.append(item)
    passed = all(item["passed"] for item in results)
    (out / "results.json").write_text(json.dumps({"passed": passed, "results": results,
        "scope": "CPU execution of production capture decisions; GPU commands and allocation use test doubles",
        "windows_gpu_tested": False}, indent=2) + "\n")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
