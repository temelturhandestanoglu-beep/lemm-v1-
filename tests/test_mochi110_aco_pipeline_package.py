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
    catalog_path = root / "provenance/mochi110-assets.json"
    sources.append(catalog_path)
    catalog = json.loads(catalog_path.read_text())["files"]
    inputs = []
    record_sets = {}
    for base in ("aco", "aco/int4"):
        inputs.append(assets / base / "shell-aliases.txt")
        records = []
        for variant in ("h16", "hp"):
            shader = assets / base / "shaders/temporal" / f"temporal_post_fp32{variant}_grade_accel.spv"
            inputs.append(shader)
            # The production PAL key uses this historical offset rather than
            # the offset of the general-purpose FNV-1a variant.
            value = 1469598103934665603
            for byte in shader.read_bytes():
                value = ((value ^ byte) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
            record = assets / base / "records" / f"{value:016x}.nrp"
            inputs.append(record)
            records.append(str(record.relative_to(assets)))
        record_sets[base] = records
    inputs += [assets / "shaders/temporal" / name for name in
               ("temporal_post_fp32_grade.spv", "temporal_post_fp32_grade_accel.spv")]
    pinned = {}
    for path in inputs:
        name = path.relative_to(assets).as_posix()
        expected = catalog["dlssnr-amd/" + name]
        if path.is_symlink() or path.stat().st_size != expected["bytes"] or sha256(path) != expected["sha256"]:
            raise RuntimeError("Package ACO input differs from its locked identity: " + name)
        pinned[name] = expected["sha256"]
    if len({pinned[record] for records in record_sets.values() for record in records}) != 4:
        raise RuntimeError("Expected four distinct pinned normal and INT4 records")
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
        "inputs": pinned, "record_sets": record_sets,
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
    observations = result.get("observations", [])
    result["case_counts"] = {group: sum(line.startswith("PASS " + group + "_") for line in observations)
                             for group in ("normal", "int4")}
    result["passed"] = (result["compile_exit"] == 0 and result["run_exit"] == 0 and
                        result["case_counts"] == {"normal": 4, "int4": 4} and
                        all(sha256(assets / name) == digest for name, digest in pinned.items()))
    (out / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: result.get(key) for key in
                      ["passed", "compile_exit", "run_exit", "observations"]}, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
