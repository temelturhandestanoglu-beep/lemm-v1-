#!/usr/bin/env python3
"""R6 static, fail-closed coverage witness. NOT a GPU test or a production patch.

Use candidate.4 change patch and the exact matching base source. This reconstructs
one candidate.4 header, NOT the full candidate.4 product tree.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATCH = ROOT / "checkpoints/2026-11-22-fg-candidate4/source-changes.patch"
HEADER = ROOT / "OptiScaler/dlssnr/amd/Dx12SceneDepth.h"
HOOKS = ROOT / "OptiScaler/hooks/D3D12_Hooks.cpp"
SUBMIT = ROOT / "OptiScaler/dlssnr/submission/SubmissionHooks.h"
EXPECTED_BASE_BLOB = "765e2f2fb8b34edbcf23acbfb123d87ff5b231ff"
EXPECTED_FINAL_BLOB_PREFIX = "0d31df5"
EXPECTED_FINAL_SHA256 = "85b174e26dda6530c8ead6a7dfa8c31c0c7bd257ea2a3993352aa884c684de2d"
EXPECTED_HOOKS_BLOB = "440123119611971fbd4d0f2c1995386e3bc3272a"
EXPECTED_SUBMIT_BLOB = "e4caa0a4001b19521b273e87492962f5e257e9d9"
PATCH_FILE = "OptiScaler/dlssnr/amd/Dx12SceneDepth.h"

def sha256(b):
    return hashlib.sha256(b).hexdigest()

def blob(b):
    return hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()

def require(condition, message):
    if not condition:
        raise ValueError(message)

def reconstruct(base_text, patch_text):
    tag = "diff --git a/" + PATCH_FILE + " b/" + PATCH_FILE
    require(patch_text.count(tag) == 1, "candidate4 header diff not unique")
    section = patch_text.split(tag, 1)[1].split("\ndiff --git ", 1)[0]
    pattern = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@[^\n]*$", re.M)
    hunks = list(pattern.finditer(section))
    require(len(hunks) == 23, "candidate4 header hunk count changed")
    old = base_text.splitlines()
    result = []
    pos = 0
    for i, match in enumerate(hunks):
        to = int(match.group(1)) - 1
        old_total = int(match.group(2) or 1)
        new_total = int(match.group(4) or 1)
        require(to >= pos, "overlapping hunks")
        result.extend(old[pos:to])
        pos = to
        old_seen = new_seen = 0
        chunk = section[match.end():(hunks[i+1].start() if i+1 < len(hunks) else len(section))]
        for line in chunk.splitlines():
            if not line or line.startswith("\\ No newline at end of file"):
                continue
            kind, value = line[0], line[1:]
            require(kind in " +-", "invalid diff line: " + line[:50])
            if kind in " -":
                require(pos < len(old) and old[pos] == value,
                        "source/diff context mismatch hunk=" + str(i+1) + " old-line=" + str(pos+1))
                pos += 1
                old_seen += 1
            if kind in " +":
                result.append(value)
                new_seen += 1
        require(old_seen == old_total and new_seen == new_total,
                "bad hunk line totals at hunk " + str(i+1))
    result.extend(old[pos:])
    reconstructed = "\n".join(result) + ("\n" if base_text.endswith("\n") else "")
    return reconstructed, len(hunks)

def evidence(header, hooks, submit):
    retire = header.split("void Retire(ID3D12CommandQueue* q, std::vector<IUnknown*>& objects)", 1)
    require(len(retire) == 2, "missing specific Tracker retirement function")
    retire = retire[1].split("void Setup(", 1)[0]
    # Observed old retirement ordering, not evidence of resource lifetime safety.
    require("graveyard.emplace_back(frames, o)" in retire, "retirement objects no longer age-tagged")
    require("it->first + 3 <= frames" in retire, "three-frame retirement threshold changed")
    require("q->Signal(fence.Get(), ++fenceValue)" in retire, "retirement signal changed")
    require("batch->Schedule();" in retire, "retirement batch scheduling changed")
    require("void OnBarrier(" in header and "Append(l, pending[k].resource" in header,
            "injected game command-list path changed")
    require("q->ExecuteCommandLists(1, lists)" in header,
            "internal conversion execute path changed")
    require("void OnExecute(" not in header and "void OnSubmit(" not in header,
            "Tracker now has a new explicit submit callback: manual re-audit needed")
    require("Dx12SceneDepth::Tracker::Instance().OnBarrier" in hooks,
            "game barrier interception not found")
    require("Dx12SceneDepth::Tracker::Instance().OnRelease" in hooks,
            "game list release callback changed")
    require("ExecuteCommandLists" not in hooks,
            "game D3D12 hooks now contain ExecuteCommandLists: manual re-audit")
    require("Dx12SceneDepth::" not in submit,
            "submission hook now directly references scene depth: manual re-audit")
    require("inline void WINAPI hkExecuteCommandLists(" in submit,
            "submission hook entry changed")
    require("if (!IsArmed())" in submit and "ExecuteExpanded(queue, num, lists," in submit,
            "passive versus armed submission paths changed")
    require("observer->before(queue, num, lists)" in submit and
            "observer->after(queue, ticket)" in submit,
            "passive observer contract changed")
    return {
        "status": "BLOCKED_PRODUCTION_COVERAGE_UNVERIFIED",
        "source_scope": "candidate4 header reconstructed from old source + candidate4 delta; two unchanged hook headers",
        "confirmed": [
            "Tracker injects depth copy into game-owned command list through ResourceBarrier",
            "Tracker's three-CPU-frame graveyard is drained using a Signal on the Present queue",
            "Tracker has no explicit submission observation API in this reviewed header",
            "D3D12_Hooks.cpp has barrier/reset/draw/release callbacks but no ExecuteCommandLists callback",
            "SubmissionHooks.h has an ExecuteCommandLists detour with observer only in passive path; the armed proxy path is distinct",
            "There is a separate internal depth conversion ExecuteCommandLists path"
        ],
        "not_proven": [
            "Every game-owned or proxy command list using the depth buffer has a lease",
            "The Present queue is the same physical queue as the last use of the retired resource",
            "A retirement Signal is later than all direct/indirect or delayed game submits",
            "A different observer handles all armed proxy routes",
            "Actual candidate4 Windows native behavior, RX 9070 XT or NeuralHub intermediate frame display"
        ],
        "decision": "Do not merge R3 patch or release on R5 lease fixture alone. Require a same-source callsite inventory and an enforced last-submit attribution or fail-closed quarantine."
    }

def main():
    base_b = HEADER.read_bytes()
    hooks_b = HOOKS.read_bytes()
    submit_b = SUBMIT.read_bytes()
    patch_t = PATCH.read_text(encoding="utf-8")
    require(blob(base_b) == EXPECTED_BASE_BLOB, "base header blob mismatch")
    require(blob(hooks_b) == EXPECTED_HOOKS_BLOB, "hook blob mismatch")
    require(blob(submit_b) == EXPECTED_SUBMIT_BLOB, "submission hook blob mismatch")
    header, hunks = reconstruct(base_b.decode(), patch_t)
    patched_b = header.encode()
    require(blob(patched_b).startswith(EXPECTED_FINAL_BLOB_PREFIX),
            "candidate4 reconstructed Git blob prefix mismatch")
    require(sha256(patched_b) == EXPECTED_FINAL_SHA256,
            "candidate4 reconstructed header SHA256 mismatch")
    result = evidence(header, hooks_b.decode(), submit_b.decode())
    # Mutate semantically relevant statements; checker must refuse a stale conclusion.
    trials = [
        (header.replace("it->first + 3 <= frames", "it->first + 4 <= frames"), hooks_b.decode(), submit_b.decode()),
        (header.replace("q->Signal(fence.Get(), ++fenceValue)", "q->Signal(fence.Get(), fenceValue)"), hooks_b.decode(), submit_b.decode()),
        (header, hooks_b.decode().replace("Dx12SceneDepth::Tracker::Instance().OnBarrier",
                                          "Other::Tracker::Instance().OnBarrier"), submit_b.decode()),
        (header, hooks_b.decode(), submit_b.decode().replace("if (!IsArmed())", "if (IsArmed())")),
        (header.replace("void OnBarrier(", "void OnExecute();\n    void OnBarrier("), hooks_b.decode(), submit_b.decode())
    ]
    rejected = 0
    for mutated in trials:
        try:
            evidence(*mutated)
        except ValueError:
            rejected += 1
    require(rejected == len(trials), "mutation controls not rejected")
    result.update({
        "source_git_blob": blob(base_b),
        "candidate4_header_git_blob": blob(patched_b),
        "candidate4_header_sha256": sha256(patched_b),
        "hooks_git_blob": blob(hooks_b),
        "submission_hooks_git_blob": blob(submit_b),
        "patch_git_blob": blob(PATCH.read_bytes()),
        "applied_header_hunks": hunks,
        "mutation_rejections": f"{rejected}/{len(trials)}",
        "operational_scope": "read-only static audit; no native Windows/WARP execution; no product or model change"
    })
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(json.dumps({"status":"INCONCLUSIVE_FAIL_CLOSED","error":str(exc)},ensure_ascii=False),file=sys.stderr)
        sys.exit(2)
