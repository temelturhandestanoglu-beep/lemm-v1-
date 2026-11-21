#!/usr/bin/env python3
"""Run the exact exported 2.1 cases on Windows; retain per-process receipts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def execute(command, directory, name, seconds):
    started = time.monotonic()
    timed_out = False
    try:
        process = subprocess.run(list(map(str, command)), capture_output=True, timeout=seconds)
        code, stdout, stderr = process.returncode, process.stdout, process.stderr
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr = 124, error.stdout or b"", error.stderr or b""
        timed_out = True
    (directory / (name + ".stdout.log")).write_bytes(stdout)
    (directory / (name + ".stderr.log")).write_bytes(stderr)
    return dict(command=list(map(str, command)), exit=code, timeout=timed_out,
                elapsedMs=round((time.monotonic() - started) * 1000), limitMs=seconds * 1000,
                stdoutSha256=hashlib.sha256(stdout).hexdigest(), stderrSha256=hashlib.sha256(stderr).hexdigest(),
                realWindows=True, warp=True, privateHost=False, actualGame=False, physicalGpu=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if os.name != "nt":
        raise RuntimeError("Native Windows is required")
    repo, out = args.repo.resolve(), args.out.resolve()
    tests = repo / "ci/native21"
    build = out / "build"
    target = out / "probes"
    target.mkdir(exist_ok=False)
    manifest = json.loads((tests / "nonblocking/manifest.json").read_bytes())
    if len(manifest["cases"]) != 86 or sha(tests / "nonblocking/nonblocking_present21.cpp") != manifest["generated_source_sha256"]:
        raise RuntimeError("Nonblocking source/case identity differs")
    results = []
    for index, case in enumerate(manifest["cases"]):
        name = f"nonblocking-{index:02d}"
        receipt = execute([build / "nonblocking.exe", *case], target, name, 15)
        receipt["warp"] = False  # This probe exercises native C++ synchronization, not a GPU.
        receipt["case"] = case
        results.append(receipt)
        write(target / "nonblocking-results.json", dict(cases=results, expected=86,
              passed=len(results) == 86 and all(r["exit"] == 0 and not r["timeout"] for r in results),
              generatedSourceSha256=manifest["generated_source_sha256"],
              executableSha256=sha(build / "nonblocking.exe"), sourceManifestSha256=sha(tests / "nonblocking/manifest.json")))
    if any(r["exit"] != 0 or r["timeout"] for r in results):
        raise RuntimeError("Native nonblocking regression failed")
    pending = target / "pending-gpu"
    pending.mkdir()
    source = tests / "pending-gpu/source-manifest.json"
    receipt = execute([build / "pending-gpu.exe", "--events", pending / "events.jsonl",
                       "--manifest-sha", sha(source)], pending, "native", 60)
    receipt.update(executableSha256=sha(build / "pending-gpu.exe"), sourceManifestSha256=sha(source))
    write(pending / "process.json", receipt)
    if receipt["exit"] != 0 or receipt["timeout"]:
        raise RuntimeError("Native pending-GPU process failed")
    command = [sys.executable, "-B", str(tests / "pending-gpu/verify.py"), "--events", str(pending / "events.jsonl"),
               "--receipt", str(pending / "process.json"), "--manifest", str(source),
               "--record", str(pending / "verification.json")]
    subprocess.run(command, check=True)
    print("Native 2.1: all 86 nonblocking cases and pending-GPU oracle passed")


if __name__ == "__main__":
    main()
