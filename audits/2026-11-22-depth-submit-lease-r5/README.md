# R5: recording lease + last actual submit fence (test-only)

## Source and relationship

- Isolated audit branch: audit/lemmylevni22-depth-submit-lease-r5-20261122
- Parent test source: R4 native D3D12 WARP audit HEAD 5cb7f0dd0932ef9bab06b6583747b2b06f620524.
- Candidate.4 product source ed158614d479f67b24c8f9bcde73ad9cef3f46fd is **not modified**.
- R4 demonstrated: signaling a retirement fence on queue A does not cover command lists submitted later on A.
- R3 proposed patch Dx12SceneDepth.patch is **not merged**: its old-queue fence must not be accepted as a universal last-use certificate.

## New bounded hypothesis tested by R5

A resource's recorded command list may be submitted *after* retirement is requested. A recording lease acquired before retirement must retain the old resource. Acquire is rejected after retirement, but an already valid recording lease may still submit via a single synchronized gateway. The gateway orders ExecuteCommandLists and a distinct last-use Signal atomically with respect to its own acquisition and retirement checks. TryRelease is denied while recording leases remain, the last-use fence is incomplete, the device is removed, or signal failure has quarantined the owner.

The native fixture uses two actual D3D12 DIRECT queues on a WARP adapter, a deliberately blocked queue A, a later real copy on A, and an independent queue B. It checks a 256-byte GPU UPLOAD -> DEFAULT -> READBACK copy after the last-use fence, then relinquishes the gate's resource reference. The former retirement fence is demonstrated to complete *before* the late work. The negative control rejects wrong-queue and duplicate submission attempts. It never intentionally frees a live resource.

The fixture **assumes that every use of this specific resource is acquired and submitted through the gateway**. It cannot detect an uninstrumented command list submitted directly by game code or a different proxy. The actual OptiScaler resource pathways have not been instrumented here; the protocol is not a production fix. Real Windows 11 / RX 9070 XT, NeuralHub, ANR, XeMFG, real games, visual intermediate frames, FPS and image quality remain untested.

## Evidence and verification

- C++: native-depth-lease-warp.cpp (Windows SDK D3D12/DXGI only, no vendor payload).
- Strict receipt oracle: verify-r5.py, including 34 deliberate invalid receipt mutations.
- Workflow: .github/workflows/audit-c4-native-lease-warp-r5.yml.
- CI gates: MSVC /W4 /WX, native process exit 0, exact JSON receipt, native readback, CPU device reason, source/oracle/EXE/receipt SHA-256 in raw logs.
- Time budget: Windows job at most 10 minutes; no soak/repeated success padding.
- This README is a design claim until a specific completed Windows job proves the native fixture ran. Any failed run must be retained; do not claim success because local oracle self-test passes.

## Required production follow-up

Before replacing candidate.4 retirement code, inventory **every** native scene-depth consumer/recording/submit/reuse path, including external game command lists. If an external use can occur without an enforceable lease or a verified last-use fence, fail closed: retain/quarantine the object and disable affected guides; do not release it on the strength of an unrelated queue or an old fence. Address A-B-A, device removal, resize, late submission, queue ownership and process shutdown. Only then run patched Windows native and physical GPU/game acceptance. Never present this witness as a final product acceptance.
