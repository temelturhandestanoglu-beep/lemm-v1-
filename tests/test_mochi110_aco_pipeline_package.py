#!/usr/bin/env python3
"""Run the production ACO pipeline path against the actual release package.

The Vulkan driver boundary returns controlled PAL containers. This verifies
carrier selection, original pipeline layout, real accelerated machine-code
preservation, and cold/warm import flow; it does not execute a GPU or Windows.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    assets = args.assets.resolve()
    binary = out / "aco-pipeline-package"
    sources = [
        Path(__file__).resolve(),
        root / "tests/mochi110_aco_pipeline_package.cpp",
        root / "tests/mochizuki_pal20_fixtures.hpp",
        root / "third_party/mochizuki/windows/src/core/nrvk.hpp",
        root / "third_party/mochizuki/windows/src/core/nr_pipeline_binary.hpp",
        root / "third_party/mochizuki/windows/src/core/nr_pal_binary.hpp",
    ]
    inputs = [assets / "aco/shell-aliases.txt"]
    for name in ["temporal_post_fp32h16_grade_accel.spv", "temporal_post_fp32hp_grade_accel.spv"]:
        path = assets / "CC_SILVER_AARDWOLD_OPTIMIZED/shaders/temporal" / name
        inputs.append(path)
        # Match nr::pal::hash's historical offset, which is deliberately not
        # the standard FNV-1a offset used by general-purpose hash utilities.
        value = 1469598103934665603
        for byte in path.read_bytes():
            value = ((value ^ byte) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
        inputs.append(assets / "aco/records" / f"{value:016x}.nrp")
    inputs += [assets / "shaders/temporal" / name for name in
               ["temporal_post_fp32_grade.spv", "temporal_post_fp32_grade_accel.spv"]]
    command = [
        "g++", "-std=c++20", "-O1", "-g", "-Wall", "-Wextra",
        "-Wno-missing-field-initializers", "-Wno-misleading-indentation",
        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-DNR_INT4=1",
        '-DNR_BUILD_STAMP="actual-package-pipeline-contract"',
        f"-I{root}", f"-I{root / 'third_party/mochizuki/windows/src/core'}",
        f"-I{root / 'external/vulkan/include'}", str(sources[1]), "-o", str(binary),
    ]
    result = {
        "scope": __doc__, "sources": {str(p.relative_to(root)): sha256(p) for p in sources},
        "inputs": {str(p.relative_to(assets)): sha256(p) for p in inputs},
        "compile_command": command, "windows_executed": False, "gpu_executed": False,
    }
    compiled = subprocess.run(command, cwd=root, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (out / "compile.log").write_text(compiled.stdout)
    result["compile_exit"] = compiled.returncode
    result["run_exit"] = None
    if compiled.returncode == 0:
        with tempfile.TemporaryDirectory(prefix="cold-cache-", dir=out) as cache:
            executed = subprocess.run([str(binary), str(assets), cache], cwd=root, text=True,
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        (out / "run.log").write_text(executed.stdout)
        result["run_exit"] = executed.returncode
        result["observations"] = [line for line in executed.stdout.splitlines()
                                  if line.startswith(("OBSERVE ", "PASS ", "FAIL ", "RESULT "))]
    result["passed"] = result["compile_exit"] == 0 and result["run_exit"] == 0
    (out / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: result.get(key) for key in
                      ["passed", "compile_exit", "run_exit", "observations"]}, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
