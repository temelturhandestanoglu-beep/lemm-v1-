#!/usr/bin/env python3
"""Execute the production carrier against COM tear-offs and a recording command list."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import os

sys.dont_write_bytecode = True
from test_daniel_bootstrap import cpp_block


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--source-snapshot", type=Path,
                        help="Use an older carrier body with the current fixture for a behavioral red check")
    args = parser.parse_args()
    repo = args.repo.resolve()
    out = args.out.resolve()
    if out.is_relative_to(repo):
        parser.error("--out must be outside the source checkout")
    out.mkdir(exist_ok=True, parents=True)
    transport = repo / "OptiScaler/dlssnr/transport"
    source = args.source_snapshot.resolve() if args.source_snapshot else transport / "DanielNrFfxIdentity.cpp"
    dx12 = transport / "sdk/api/include/dx12/ffx_api_dx12.h"
    fixture = repo / "tests/daniel_carrier_resource_identity.cpp.in"
    body = source.read_text()
    for header in ("<windows.h>", "<d3d12.h>", "<wrl/client.h>", "<intrin.h>"):
        body = body.replace("#include " + header, "")
    header = dx12.read_text()
    descriptor = next(line for line in header.splitlines() if line.startswith("#define FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_DX12 "))
    descriptor += "\n" + cpp_block(header, "struct ffxCreateBackendDX12Desc") + ";"
    body = body.replace('#include "sdk/api/include/dx12/ffx_api_dx12.h"', descriptor)
    cpp = out / "carrier.cpp"
    cpp.write_text(fixture.read_text().replace("// @PRODUCTION_CARRIER@", body))
    command = ["c++", "-std=c++20", "-O1", "-g1", "-fsanitize=address,undefined",
               "-fno-sanitize-recover=all", "-fno-pie", "-no-pie", "-I" + str(transport),
               str(cpp), "-o", str(out / "carrier")]
    subprocess.run(command, check=True)
    run = subprocess.run([out / "carrier"], env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"},
                         capture_output=True, text=True)
    print(run.stdout + run.stderr, end="")
    (out / "run.log").write_text(run.stdout + run.stderr)
    files = [source, fixture, dx12, transport / "DanielNrCopyPolicy.h", transport / "DanielNrFfxApi.h",
             transport / "sdk/upscalers/include/ffx_upscale.h", transport / "sdk/api/include/ffx_api.h",
             transport / "sdk/api/include/ffx_api_types.h", Path(__file__)]
    report = {"passed": run.returncode == 0, "run_exit": run.returncode, "command": command,
              "inputs": {str(p.relative_to(repo)) if p.is_relative_to(repo) else str(p):
                         hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
              "source_snapshot": str(source) if args.source_snapshot else None,
              "scope": "Whole production carrier, real FFX structures, counted COM lifetimes and command recording; no GPU execution."}
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    return run.returncode


if __name__ == "__main__":
    raise SystemExit(main())
