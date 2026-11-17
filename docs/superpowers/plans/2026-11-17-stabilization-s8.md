# S8 — XeFG disable acknowledgement versus complete SDK teardown

Approved sequence continuation. BASE S7 `4cfe9682a963f0463f88223f2f6e3064defa4093`, tree `6f58004c753352be6e5ac6dff3dd684b1b3c446e`. Work is isolated in `stabilization/s8`; no shared remote or installed game changes.

## Evidence and contract
The production Deactivate return is void, while DestroyFGContext releases aliases/resources even if SetEnabled(false) failed. Shutdown releases local resources before SDK destruction, and returns true if process shutdown skips destruction while retaining the context. ReleaseSwapchain can acknowledge another thread's label 1 without doing the release. These are testable source-level defects, not proof of the user's particular GPU crash cause.

Intel XeSS-FG developer guide 1.3 distinguishes pause from context destruction: the proxy survives SetEnabled(false); transitions to another generator require full teardown. Destroy requires no concurrent users, released proxy references and a live XeLL context. No new hardware, vendor or multiplier restrictions will be introduced. Pinned dependency headers remain unchanged.

## Scope and rulings
- Use a small result-bearing disable helper for cleanup decisions, not a replacement rendering architecture and not a new global FSM.
- Preserve the public void Deactivate API and inactive hot-path behavior. Explicit teardown must request SDK Off even when the local active flag is false; local false is not an acknowledgement.
- A failed or unavailable disable must retain the FG alias and cleanup resources. A failed/skipped Destroy must report failure, retain the SDK/XeLL ownership and avoid final local cleanup. Success Off is never success full teardown.
- Full teardown releases local objects only after the SDK destruction succeeds. Existing caller-side GPU quiescence and proxy reference release remain prerequisites. Deferred resource retirement is not a new hardware drain guarantee.
- ReleaseSwapchain must not report success solely because an operation label is already owned. A synchronous reentrant release cannot acknowledge full completion. Keep acquired ownership local and balanced.
- Guard synchronous Shutdown reentry; do not pretend to solve all cross-thread provider lifetime/ABA or callers that ignore failure and unconditionally destroy the C++ object.
- Do not reinterpret SDK warning policy globally, alter models/SDKs/defaults, or remove AMD Unlocker/Streamline/NR/ANR paths.
- Partial boot context cleanup remains possible without asking an uninitialized proxy to disable.

## Execution / acceptance
1. Restore exact S7; full existing local workflow baseline (35 groups) must pass.
2. Compile complete production Deactivate/DestroyFGContext/DestroySwapchainContext/Shutdown/ReleaseSwapchain bodies with real vendored XeFG result definitions and OwnedMutex. SDK/Windows/resource release boundaries are controlled doubles. Observe fail-on-old source before production edits.
3. Implement only the above contract, and extend existing fixture declarations without changing their expectations. Protect disabled EvaluateState cleanup from an unacknowledged off.
4. Test failure/retry, off versus teardown, UI submission refusal, SDK function absence, process-exit skip, same/other-thread release ownership, synchronous reentry and success cleanup ordering. Run existing full workflow and relevant lifecycle/host/NR groups; record every failed or superseded run.
5. Self-review diff and negatively mutate safety guards in separate copies. No independent reviewer tool is available; label self-review accurately.
6. Commit, build cumulative D6 source delta/bundle (no fonts), save Library and round-trip restore from D1/D6 in an empty repo; test the restored final source. Update Notion guide/log with exact next point.

## Pre-flight interfaces
- Existing lifecycle/recovery fixtures compile production Shutdown/Destroy but stub DestroyFGContext. Expand actual helper/fields as needed, retaining their assertions.
- Host/provider transition already uses bool Shutdown/ReleaseSwapchain as retirement gate; make that gate honest, do not rewrite its rollback machinery.
- Pausing FG and destroying the SDK proxy are distinct operations. Rendering in disabled mode/ForceXeLL is not newly prohibited.
