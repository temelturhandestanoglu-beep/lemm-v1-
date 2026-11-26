"""Run unchanged native-depth decision bodies against controlled metadata failures.

This is a portable CPU regression, not a native D3D12/GPU acceptance test. The
fixture supplies D3D private-data responses, failed score lookup, immediately
completed snapshot work, and a raw-submission recorder. Journal, freshness,
submission admission, and capture decisions come from the production sources.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys


CASES = (
    "lookup_miss",
    "known_low_score_preserves",
    "absent_cookie_attach_failure",
    "unknown_without_tags",
    "failed_read_without_tags",
    "reset_read_fault",
    "delayed_reset_fault",
    "delayed_record_fault",
    "opaque_cookie_without_tags",
    "known_empty_preserves",
    "unknown_before_writer",
    "unknown_after_writer",
    "disabled_idle",
    "snapshot_suffix_forward",
    "nested_unknown_invalidates",
    "nested_writer_overlap",
    "temporal_helpers_preserve_depth",
    "temporal_suffix_forward",
    "temporal_unproven",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cxx", default="g++")
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    if out.exists() and any(out.iterdir()):
        parser.error("--out must be absent or empty")
    out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(repo / "tests/native_pending_gpu21"))
    from prepare import extract

    submission_path = "OptiScaler/dlssnr/amd/DepthSubmission.h"
    tracker_path = "OptiScaler/dlssnr/amd/Dx12SceneDepth.h"
    provenance_path = "OptiScaler/dlssnr/amd/DepthProvenance.h"
    identity_path = "OptiScaler/dlssnr/submission/SubmissionTls.h"
    sources = {path: (repo / path).read_bytes()
               for path in (submission_path, tracker_path, provenance_path, identity_path)}
    ranges = []

    def body(path, marker, semicolon=False):
        raw = sources[path]
        start, end = extract(raw, marker)
        selected = raw[start:end]
        ranges.append({"source": path, "marker": marker.decode(), "start": start,
                       "end_exclusive": end, "sha256": hashlib.sha256(selected).hexdigest()})
        return selected.decode() + (";" if semicolon else "")

    replacements = {
        "@SUBMISSION_IDENTITY@": "namespace DlssNr::Submission {\n" + next(line for line in sources[identity_path].decode().splitlines() if line.startswith('inline ') and 'g_submissionMutex104;' in line) + "\n" + body(identity_path,
            b"class PhysicalSubmissionScope104", True) + "\n}",
        "@NATIVE_RECORD@": body(submission_path,
            b'struct __declspec(uuid("140b80b8-f103-4f4b-b1a1-90771366bef0")) NativeRecord', True),
        "@SELECTION@": body(submission_path, b"struct Selection\n", True),
        "@SUBMISSION_BOOK@": body(submission_path, b"class SubmissionBook\n", True),
        "@TEMPORAL_PHYSICAL_SCOPE@": body(submission_path, b"class TemporalPhysicalScope104", True),
        "@PHYSICAL_EXECUTE@": body(submission_path, b"inline void PhysicalExecute("),
        "@LIST_STATE@": body(tracker_path, b"struct ListState\n", True),
        "@ON_BARRIER@": body(tracker_path, b"void OnBarrier("),
    }
    fixture_path = repo / "tests/depth_submission25/missing_metadata.cpp.in"
    fixture = fixture_path.read_text()
    for marker, replacement in replacements.items():
        if fixture.count(marker) != 1:
            raise ValueError(f"missing or ambiguous fixture marker {marker}")
        fixture = fixture.replace(marker, replacement)
    (out / "missing_metadata.cpp").write_text(fixture)
    (out / "DepthProvenance.h").write_bytes(sources[provenance_path])
    production = out / "production"
    production.mkdir()
    for path, raw in sources.items():
        (production / Path(path).name).write_bytes(raw)
    revision = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    head_sources = {path: subprocess.check_output(
        ["git", "-C", str(repo), "show", f"{revision}:{path}"])
        for path in sources}
    manifest = {
        "head_revision": revision,
        "working_sources_match_head": all(raw == head_sources[path] for path, raw in sources.items()),
        "sources": {path: {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
                           "matches_head": raw == head_sources[path]}
                    for path, raw in sources.items()},
        "ranges": ranges,
        "fixture_sha256": hashlib.sha256(fixture_path.read_bytes()).hexdigest(),
        "generated_sha256": hashlib.sha256(fixture.encode()).hexdigest(),
        "native_gpu_execution": False,
        "real": ["NativeRecord", "SubmissionBook", "PhysicalExecute", "PhysicalSubmissionScope104", "TemporalPhysicalScope104", "Tracker::ListState",
                 "Tracker::OnBarrier", "RecordingStamp", "Freshness"],
        "controlled": ["D3D private-data attachment/read responses", "Tracker::Lookup refusal",
                       "snapshot GPU recording/proof completion", "raw submission callback", "optional temporal helper expansion/proof result",
                       "shared use-book entry/return observer and queue signal call marker"],
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    build_command = [args.cxx, "-std=c++20", "-O1", "-Wall", "-Wextra", "-Werror",
                     "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie", "-pthread",
                     str(out / "missing_metadata.cpp"), "-o", str(out / "missing_metadata")]
    built = subprocess.run(build_command, capture_output=True, text=True)
    (out / "build.log").write_text(built.stdout + built.stderr)
    if built.returncode:
        print(built.stdout + built.stderr, end="")
        return 2
    results = []
    for case in CASES:
        run = subprocess.run([str(out / "missing_metadata"), case],
                             capture_output=True, text=True, timeout=15)
        (out / f"{case}.out").write_text(run.stdout)
        (out / f"{case}.err").write_text(run.stderr)
        print(run.stdout, end="")
        print(run.stderr, end="", file=sys.stderr)
        results.append({"case": case, "exit": run.returncode,
                        "passed": run.returncode == 0 and f"PASS {case}\n" in run.stdout,
                        "stdout": run.stdout, "stderr": run.stderr})
    (out / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    passed = sum(result["passed"] for result in results)
    summary = f"metadata decisions: {passed}/{len(results)} cases passed; native_gpu_execution=false\n"
    print(summary, end="")
    (out / "run.log").write_text("".join(r["stdout"] + r["stderr"] for r in results) + summary)
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
