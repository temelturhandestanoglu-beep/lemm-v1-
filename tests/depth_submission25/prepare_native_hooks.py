#!/usr/bin/env python3
"""Generate a native WARP/Detours callback fixture from exact production bytes.

This is a callback/bounded-wiring test, not a build of the product DLL. The
manifest enumerates extracted ranges, whole input hashes, and controlled external
dependencies. Production files are read only. No text in a selected body is
rewritten before insertion into the translation unit.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def braced(data: bytes, marker: bytes) -> tuple[int, int]:
    if data.count(marker) != 1:
        raise ValueError(f"Expected one source marker: {marker!r}")
    start = data.index(marker)
    opening = data.index(b"{", start)
    depth, at, state = 0, opening, "code"
    while at < len(data):
        byte = data[at:at + 1]
        nxt = data[at:at + 2]
        if state == "line":
            if byte == b"\n": state = "code"
        elif state == "comment":
            if nxt == b"*/": state = "code"; at += 1
        elif state in ("string", "character"):
            if byte == b"\\": at += 1
            elif byte == (b'"' if state == "string" else b"'"): state = "code"
        elif nxt == b"//": state = "line"; at += 1
        elif nxt == b"/*": state = "comment"; at += 1
        elif byte == b'"': state = "string"
        elif byte == b"'": state = "character"
        elif byte == b"{": depth += 1
        elif byte == b"}":
            depth -= 1
            if not depth: return start, at + 1
        at += 1
    raise ValueError(f"Unterminated source body: {marker!r}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    repo, out = a.repo.resolve(), a.out.resolve()
    hooks = "OptiScaler/hooks/D3D12_Hooks.cpp"
    bridge = "OptiScaler/dlssnr/amd/AmdBridge.cpp"
    template = "tests/depth_submission25/native_hooks.cpp.in"
    names = [hooks, bridge, template,
             "tests/depth_submission25/prepare_native_hooks.py",
             *[f"OptiScaler/dlssnr/amd/{n}.h" for n in
               ("DepthSubmission", "DepthGuideLease", "DepthProvenance", "Dx12SceneDepth")],
             "OptiScaler/dlssnr/submission/SubmissionTls.h",
             "OptiScaler/include/detours/detours.h",
             "OptiScaler/library/detours/detours.lib"]
    data = {name: (repo / name).read_bytes() for name in names}
    extracted = []

    def take(path: str, label: str, span: tuple[int, int]) -> bytes:
        start, end = span
        body = data[path][start:end]
        extracted.append(dict(name=label, source=path, byte_start=start, byte_end=end,
                              first_line=data[path][:start].count(b"\n") + 1,
                              last_line=data[path][:end].count(b"\n") + 1,
                              bytes=len(body), sha256=digest(body)))
        return body

    def body(path: str, label: str, marker: str) -> bytes:
        return take(path, label, braced(data[path], marker.encode()))

    callbacks = [
        ("AmdListId", "static inline uint64_t AmdListId("),
        ("AmdGfxTrackerOn", "static inline bool AmdGfxTrackerOn()"),
        ("hkReset", "static HRESULT hkReset("),
        ("hkSetPredication", "static void WINAPI hkSetPredication("),
        ("hkCreateCommandList", "static HRESULT WINAPI hkCreateCommandList("),
        ("hkCreateCommandList1", "static HRESULT WINAPI hkCreateCommandList1("),
        ("hkBeginRenderPass", "static void WINAPI hkBeginRenderPass("),
        ("hkEndRenderPass", "static void WINAPI hkEndRenderPass("),
        ("hkDrawInstanced", "static void WINAPI hkDrawInstanced("),
        ("hkDrawIndexedInstanced", "static void WINAPI hkDrawIndexedInstanced("),
        ("hkResourceBarrier", "static void STDMETHODCALLTYPE hkResourceBarrier("),
        ("AttachIf", "template <typename T, typename D> static LONG AttachIf("),
    ]
    callback_bytes = b"\n\n".join(body(hooks, name, marker) for name, marker in callbacks)

    def lines(label: str, first: str, last: str | None = None) -> bytes:
        src = data[hooks]
        one = first.encode()
        if src.count(one) != 1: raise ValueError(f"Ambiguous attachment start: {first}")
        start = src.index(one)
        if last is None:
            end = src.index(b"\n", start)
        else:
            tail = last.encode()
            if src.count(tail) != 1: raise ValueError(f"Ambiguous attachment end: {last}")
            end = src.index(b"\n", src.index(tail, start))
        return take(hooks, label, (start, end))

    attachment = b"\n".join([
        lines("native-draw-attachment-result", "        LONG nativeDrawAttach = ERROR_INVALID_FUNCTION;"),
        lines("native-list-targets", "        static Dx12SceneDepth::NativeListTargets depthTargets;",
              "        const auto depthThread=DetourUpdateThread(GetCurrentThread());"),
        lines("scene-depth-option", "        const bool sceneDepth = Config::Instance()->SceneDepth.value_or_default();"),
        lines("reset-attachment", "        const auto depthReset=AttachIf(c.restoreCompute"),
        lines("predicate-pass-attachments", "        const auto depthPredicate=AttachIf(tracker || sceneDepth",
              "        const auto depthPassEnd=AttachIf((tracker || sceneDepth)"),
        lines("draw-attachment-results", "        LONG sceneDepthAttach = ERROR_INVALID_FUNCTION, depthBarrier=ERROR_INVALID_FUNCTION, depthIndexed=ERROR_INVALID_FUNCTION;"),
        body(hooks, "scene-depth-draw-barrier-attachments", "        if (sceneDepth)\n        {\n            if (!tracker)"),
    ])
    publish = lines("native-list-target-publication", "            if(sceneDepth && depthBegin==NO_ERROR",
                    "                Dx12SceneDepth::listTargets.store(&depthTargets,std::memory_order_release);")
    create_guard = body(hooks, "create-attachment-guard",
                        "        if (!DlssNr::Backend::SubmissionHooksWanted() && (Config::Instance()->AmdGraphicsWait.value_or_default() || Config::Instance()->SceneDepth.value_or_default()))")
    queue = b"\n\n".join([
        body(bridge, "AmdBridge::Execute", "void STDMETHODCALLTYPE Execute("),
        body(bridge, "AmdBridge::InstallSubmissionHook", "bool InstallSubmissionHook("),
    ])
    generated = data[template]
    for marker, replacement in {
        b"@CALLBACKS@": callback_bytes, b"@ATTACHMENTS@": attachment,
        b"@PUBLISH_TARGETS@": publish, b"@CREATE_GUARD@": create_guard,
        b"@QUEUE_CALLBACKS@": queue,
    }.items():
        if generated.count(marker) != 1: raise ValueError(f"Template marker count: {marker!r}")
        generated = generated.replace(marker, replacement)
    for row in extracted:
        exact = data[row["source"]][row["byte_start"]:row["byte_end"]]
        if generated.count(exact) != 1: raise ValueError(f"Extraction altered/duplicated: {row['name']}")
    try:
        revision = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        revision = None
    inputs = []
    for name, value in data.items():
        blob, matches = None, False
        if revision:
            named = f"{revision}:{name}"
            committed = subprocess.run(["git", "-C", str(repo), "show", named], capture_output=True)
            if committed.returncode == 0:
                matches = committed.stdout == value
                blob = subprocess.check_output(["git", "-C", str(repo), "rev-parse", named], text=True).strip()
        inputs.append(dict(path=name, bytes=len(value), sha256=digest(value), git_blob=blob,
                           matches_revision=matches))
    manifest = dict(
        schema="depth-native-hooks-extraction-1", revision=revision,
        source_matches_revision=bool(revision) and all(r["matches_revision"] for r in inputs),
        proof_scope="Exact extracted production callbacks plus bounded attachment fragments on native WARP/Detours; not the product DLL",
        controlled_dependencies=[
            "Config: SceneDepth=true, DlssNrEnabled=false, AmdGraphicsWait=false; root restoration disabled",
            "Graphics tracker, RecordReset and LUT callbacks are observation-only no-op dependencies; actual scene-depth tracker is included unchanged",
            "Unused ExecuteIndirect and CreateCommandSignature targets are null and never exercised",
            "Native original-call wrappers count and forward identical calls to Detours trampolines",
            "Raw-once counts are per requested COM object; nested debug-runtime forwarding remains logged with request ID/depth and duplicate-object checks",
            "Barrier identity observer queries canonical IUnknown and NativeRecord::Get without changing metadata epochs; shared-cookie duplicate-capture behavior remains observable",
            "One optional reset HRESULT fault refuses the original Reset; explicitly marked as simulated",
            "Only the suspended-gap negative barrier is observed without recording illegal GPU work; all legal barriers reach native WARP",
            "InstallSubmissionHook's unrelated RtlExitUserProcess lookup returns null; native queue probe and Detours are real",
            "AMD model backend is absent and expansion disabled; entering ExecuteBatch is a fixture failure",
        ],
        not_covered=["Full product DLL initialization", "Actual NR model execution", "Standalone logical split producer/continuation", "Forwarding-wrapper physical leaves", "Release hook and deterministic recycled COM address", "Non-WARP GPU/driver behavior"],
        inputs=inputs, extractions=extracted,
        generated=dict(path="native_hooks.cpp", bytes=len(generated), sha256=digest(generated)))
    out.mkdir(parents=True, exist_ok=True)
    (out / "native_hooks.cpp").write_bytes(generated)
    (out / "native-hooks-input-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(dict(generated=str(out / "native_hooks.cpp"), extractions=len(extracted),
                         sha256=digest(generated), source_matches_revision=manifest["source_matches_revision"])))


if __name__ == "__main__":
    main()
