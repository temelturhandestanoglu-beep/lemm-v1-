# XeFG Host Rollback Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Preserve an operational XeFG provider after a rejected host switch, including subsequent source admission and resize.

**Architecture:** Retain or transactionally restore the exact prior queue ownership at the host teardown boundary. Separate invalidation of in-flight observations from retirement of the still-live XeFG context. Preserve successful teardown and terminal fallback semantics.

**Tech Stack:** C++20, D3D12/DXGI/XeFG boundaries, Python CPU fixture exporters, ASan/UBSan, Windows PE cross compiler.

**Spec:** `docs/superpowers/specs/2026-11-21-fg-rollback-design.md`

## Global Constraints

- Base commit is `6746634143d6690866a6d5a352a854d1686fe65a`; work only on the isolated `stabilization/22-fg-rollback` branch.
- No release/package/version/default-setting/private-model changes. Preserve the previous candidate files.
- `Kept` requires refusal before an actual SDK Destroy call, the original live SDK context, matching swapchain identity, restored hooks and exact previous owned queue set. An actual negative/uncertain Destroy result uses existing native fallback, even if the getter returns the old pointer.
- Do not retain a new swapchain COM reference across SDK Destroy. Queue references may remain owned until the outcome is resolved.
- Delayed old-frame tickets must not certify a new frame after any retirement attempt.
- Keep CPU/controlled-SDK, PE-build and actual Windows/GPU/game evidence distinct.

## Review Focus

- Detach rejection: no ownership loss or false retirement; add failure test.
- Getter missing/null/failure or foreign swapchain identity: no false Kept; add fallback tests.
- Previous ResizeBuffers1 multi-queue set: all queue waits and references survive failure; exercise real QueueIdleSet/registration and resize entry.
- Pre-call refusal versus actual failed Destroy versus successful retirement: preserve still-live immutable metadata only for resumable pre-call refusal; quarantine actual SDK error, invalidate old tickets, clear old context only on successful retirement; exercise production methods and positive warning success.
- Reattach failure and later successful switch: no stale hooks/queue ownership, double release or repeated unsolicited transition; add boundary tests.

### Task 1: Transactional rollback and regression coverage

**Files:**
- Modify: `OptiScaler/hooks/FG_Hooks.cpp`, `OptiScaler/hooks/FG_Hooks.h`
- Modify: `OptiScaler/with_dx12/dx11_with_dx12_sc.cpp`
- Modify: `OptiScaler/framegen/xefg/XeFG_Dx12.cpp`, header only if required
- Extend existing tests: `tests/test_host_fg_switch.py`, `tests/host_fg_switch_boundary.cpp.in`, `tests/test_xefg_shutdown_s8.py`, existing queue/admission fixtures as needed
- Add a focused production-bound regression test only if existing fixture composition cannot observe actual queue/metadata loss
- Modify `.github/workflows/birim-testleri.yml` only if a new standalone test requires inclusion

**Interfaces:**
- Consumes the existing `ResetHostFGHooks`, `SetFGSwapchain`, `WaitForFGOwner`, `HostPresentBoundary`, `DestroySwapchainContext`, `ResetPublishedState` and source-admission methods.
- Produces a recoverable same-provider rollback without changing public SDK ABI; any small internal ownership helper must be tested through its production consumers.

- [ ] Write failing regressions: successful original-chain reacquisition after pre-call retirement refusal must retain all owned queues and permit subsequent native resize; live owner/capacity remains usable; old tickets rejected. An actual SDK Destroy error plus successful same-pointer getter must still use native fallback; a positive SDK warning follows the documented non-error success contract.
- [ ] Run them on unchanged production source and retain failure logs with source identity. Expected: semantic assertion failures for missing queues and lost owner/capacity, not compile/fixture errors.
- [ ] Implement the smallest transaction-safe correction satisfying the spec. Record implementation choices and failure behavior in the ledger.
- [ ] Run changed regressions plus host switch, XeFG shutdown, admission/telemetry and swapchain queue tests. Expected: all cases pass, original failures now green, native HRESULT/ref-count assertions preserved.
- [ ] Commit source and tests; request independent review of the full task range.

### Final verification and checkpoint

- Run `python3 packaging/v22/run_cpu.py --repo <repo> --out <fresh-evidence-directory>` on a clean frozen commit with existing sanitizer/environment constraints recorded. Expected: all workflow steps exit 0 and source identity unchanged. This rerun is warranted by changed production/test inputs.
- Rebuild the affected OptiScaler x64 DLL from the same frozen source using the existing cross-build recipe and toolchain. Expected: compiler/linker exit 0; record output SHA and warn that this is not runtime GPU acceptance.
- Preserve source changes/history and raw test/build evidence with an exact replay description; update the private project record. No new product ZIP or stable/final claim.
