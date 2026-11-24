#!/usr/bin/env python3
"""Exercise D3D9's production FindAdapter against counted COM enumeration outcomes."""
import argparse
import json
from pathlib import Path
import subprocess
from test_custom_fg_runtime import block


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    source = (args.repo / "OptiScaler/with_dx12/dx9_with_dx12.cpp").read_text()
    unit = out / "find_adapter.cpp"
    body = block(source, "    ComPtr<IDXGIAdapter> FindAdapter(")
    fixture = Path(__file__).with_name("dx9_adapter_237.cpp.in").read_text()
    unit.write_text(fixture.replace("// @FIND_ADAPTER@", body))
    binary = out / "find_adapter"
    subprocess.run(["c++", "-std=c++20", "-fsanitize=undefined", "-fno-sanitize-recover=all",
                    "-O1", str(unit), "-o", str(binary)], check=True)
    results = {}
    for case in ("luid", "monitor", "no-adapters", "adapter-error", "adapter-partial", "adapter-empty-success",
                 "output-error", "output-partial", "output-empty-success", "no-outputs"):
        proc = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=5)
        results[case] = proc.returncode
        print(case, proc.returncode, proc.stderr.strip())
    (out / "results.json").write_text(json.dumps({"exit_codes": results, "gpu_executed": False}, indent=2) + "\n")
    return int(any(results.values()))


if __name__ == "__main__":
    raise SystemExit(main())
