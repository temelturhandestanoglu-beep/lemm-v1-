#!/usr/bin/env python3
"""Compile the embedded D3D12 scene-depth compute shader with the supplied SM5 compiler."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from test_depth_perf24 import DEPTH, exact_shader


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--runner", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    header = args.repo / DEPTH
    source = args.out / "scene-depth.hlsl"
    binary = args.out / "scene-depth.cso"
    if binary.exists():
        parser.error("Choose a fresh output directory")
    source.write_bytes(exact_shader(header.read_text()).encode("ascii"))
    compiler = args.compiler.resolve(strict=True)
    runner = args.runner.resolve(strict=True)
    command = [str(runner), str(compiler), source.name, binary.name, "main", "Lemmylevni scene depth"]
    result = subprocess.run(command, cwd=args.out, text=True, capture_output=True)
    data = binary.read_bytes() if binary.exists() else b""
    success = result.returncode == 0 and data.startswith(b"DXBC")
    record = {"passed": success, "header": DEPTH, "header_sha256": sha256(header), "source_sha256": sha256(source),
              "compiler_sha256": sha256(compiler), "d3dcompiler_47_sha256": sha256(compiler.with_name("d3dcompiler_47.dll")),
              "runner_sha256": sha256(runner), "command": command, "cwd": str(args.out.resolve()), "exit": result.returncode,
              "stdout": result.stdout, "stderr": result.stderr, "dxbc_bytes": len(data),
              "dxbc_sha256": hashlib.sha256(data).hexdigest() if data else None}
    (args.out / "results.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record, indent=2))
    return int(not success)


if __name__ == "__main__":
    raise SystemExit(main())
