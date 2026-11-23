#!/usr/bin/env python3
"""Snapshot exact production allocation blocks, proxy hooks and GPU submission code.

The generated test executes real Windows D3D12/WARP and Detours. Only the vendor
readiness query is controlled. Source bodies are never rewritten. The allocation
blocks omit unrelated shaders/model setup; their byte ranges are in the manifest.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    repo, out = a.repo.resolve(), a.out.resolve()
    fixture = Path(__file__).resolve().parent
    spec = importlib.util.spec_from_file_location("native_extract", fixture.parent / "depth_submission25/prepare_native_hooks.py")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    present_path = Path("OptiScaler/dlssnr/amd/PresentExperimental.h")
    present = (repo / present_path).read_bytes()
    ctor_start, ctor_end = helper.braced(present, b"    Context(ID3D12Device* d, ID3D12CommandQueue* q)")
    ranges = {
        "ALLOCATE_CMD": (present.index(b"{", ctor_start)+1, present.index(b"        Check(d->CreateFence(", ctor_start, ctor_end)),
        "ALLOCATE_POST": helper.braced(present, b"        if(!postFence){"),
        "ALLOCATE_SECOND": helper.braced(present, b"                if (!cmd2)\n"),
    }
    generated = (fixture / "owned_submit.cpp.in").read_bytes()
    extracts = []
    for label, (start, end) in ranges.items():
        body = present[start:end]
        token = ("@"+label+"@").encode()
        if generated.count(token) != 1:
            raise ValueError(f"Template marker count: {label}")
        generated = generated.replace(token, body)
        extracts.append(dict(label=label, source=str(present_path), byte_start=start, byte_end=end,
                             first_line=present[:start].count(b"\n")+1, last_line=present[:end].count(b"\n")+1,
                             bytes=len(body), sha256=hashlib.sha256(body).hexdigest()))
    pending = [repo / p for p in [
        "OptiScaler/dlssnr/submission/SubmissionHooks.h",
        "OptiScaler/framegen/nvngx/DanielRuntimeGpu.cpp",
        "OptiScaler/library/detours/detours.lib",
    ]]
    files = {}
    while pending:
        path = pending.pop().resolve()
        if path in files:
            continue
        data = path.read_bytes()
        files[path] = data
        if path.suffix not in (".cpp", ".h", ".hpp", ".inl"):
            continue
        for name in re.findall(rb'^\s*#\s*include\s*[<"]([^>"\r\n]+)[>"]', data, re.M):
            value = name.decode()
            if value == "pch.h":
                continue
            for candidate in (path.parent / value, repo / "OptiScaler" / value, repo / "OptiScaler/include" / value):
                if candidate.is_file() and candidate.resolve().is_relative_to(repo):
                    pending.append(candidate)
                    break
    out.mkdir(parents=True, exist_ok=True)
    inputs = []
    for path, data in sorted(files.items()):
        rel = path.relative_to(repo)
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        inputs.append(dict(path=rel.as_posix(), bytes=len(data), sha256=hashlib.sha256(data).hexdigest()))
    inputs.append(dict(path=present_path.as_posix(), bytes=len(present), sha256=hashlib.sha256(present).hexdigest()))
    (out / "owned_submit.cpp").write_bytes(generated)
    (out / "pch.h").write_text("#pragma once\n#define WIN32_LEAN_AND_MEAN\n#define NOMINMAX\n#include <windows.h>\n")
    revision = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True, capture_output=True)
    manifest = dict(schema="nr-owned-submit-native-1", revision=revision.stdout.strip() if not revision.returncode else None,
                    proof_scope="Exact production allocation blocks, whole CommandListProxy/SubmissionHooks and whole DanielRuntimeGpu.cpp on native WARP/Detours",
                    controlled_dependencies=[
                        "Daniel NrReady/FgReady both true; no vendor host/model loaded",
                        "EnsureSubmissionHook binds the real native queue implementation to a counted forwarding wrapper",
                        "Negative raw/virtual queue spies refuse an entire unsafe batch before any native driver call",
                        "An injected Check exception tests allocation-scope unwinding after native CreateCommandList succeeds",
                        "Context allocation fragments omit unrelated image shaders, model setup and full game Present",
                    ],
                    not_covered=["Vendor inference", "AMD hardware driver", "Full game/runtime startup", "F5 optical-flow implementation"],
                    inputs=inputs, extractions=extracts,
                    generated=dict(path="owned_submit.cpp", sha256=hashlib.sha256(generated).hexdigest(), bytes=len(generated)))
    (out / "input-manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
    dependency_paths = sorted({row["path"] for row in inputs} | {
        "tests/depth_submission25/prepare_native_hooks.py", "tests/nr_owned_submit236/prepare.py",
        "tests/nr_owned_submit236/owned_submit.cpp.in", "tests/nr_owned_submit236/run.ps1"})
    (out / "source-dependency-paths.json").write_text(json.dumps(dependency_paths, indent=2)+"\n")
    print(json.dumps(dict(output=str(out), production_files=len(inputs), generated_sha256=manifest["generated"]["sha256"])))


if __name__ == "__main__":
    main()
