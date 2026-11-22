#!/usr/bin/env python3
"""Execute the actual CPU workflow, binding every script/log to one immutable source tree."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import yaml

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from release_identity import RESOURCE, VERSION, require_release_header

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("release231_source_identity", ROOT / "packaging/h025/rebuild/source_identity.py")
identity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(identity)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    before = identity.source_snapshot(repo)
    require_release_header(repo / RESOURCE, before)
    workflow = repo / ".github/workflows/birim-testleri.yml"
    raw = workflow.read_bytes()
    steps = [step for step in yaml.safe_load(raw)["jobs"]["test"]["steps"] if "run" in step]
    out.mkdir(parents=True, exist_ok=False)
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["RUNNER_TEMP"] = str(out / "runner-temp")
    Path(env["RUNNER_TEMP"]).mkdir()
    records = []
    start = time.monotonic()
    for i, step in enumerate(steps, 1):
        script, log = out / f"{i:02d}.sh", out / f"{i:02d}.log"
        script.write_text(step["run"])
        began = time.monotonic()
        with log.open("wb") as stream:
            try:
                result = subprocess.run(["bash", str(script)], cwd=repo, env=env,
                                        stdout=stream, stderr=subprocess.STDOUT, timeout=1800)
                code = result.returncode
            except subprocess.TimeoutExpired:
                stream.write(b"\nCPU workflow step exceeded the 1800-second bound.\n")
                code = 124
        records.append(dict(name=step.get("name"), exit=code, seconds=round(time.monotonic()-began, 3),
                            script=script.name, script_sha256=hashlib.sha256(script.read_bytes()).hexdigest(),
                            log=log.name, log_sha256=hashlib.sha256(log.read_bytes()).hexdigest()))
        print(json.dumps(records[-1], ensure_ascii=False), flush=True)
    after = identity.source_snapshot(repo)
    digest = identity.snapshot_digest(before)
    report = dict(schema=1, version=VERSION, source_commit=before["revision"],
                  source_unchanged=before == after, source_manifest_sha256=digest,
                  source_manifest_sha256_after=identity.snapshot_digest(after),
                  workflow_sha256=hashlib.sha256(raw).hexdigest(), steps=records,
                  sanitizer_environment={k: env.get(k) for k in ("ASAN_OPTIONS", "LSAN_OPTIONS", "UBSAN_OPTIONS")},
                  seconds=round(time.monotonic()-start, 3),
                  passed=bool(records) and before == after and all(s["exit"] == 0 for s in records),
                  fixture=False, windows_executed=False, physical_gpu_executed=False, game_executed=False,
                  scope="Actual CPU workflow commands, controlled SDK boundaries and production source bodies. No GitHub Actions or Windows product/GPU execution.")
    (out / "source-manifest.json").write_text(json.dumps(before, ensure_ascii=False, indent=2) + "\n")
    (out / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(dict(passed=report["passed"], steps=len(records), source_commit=before["revision"])), flush=True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
