# HF6 F5 Preparation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Keep presentation responsive during first F5 initialization while preserving actual-provider and GPU ownership proofs.

**Architecture:** A bounded owned worker prepares a private F5 object and publishes it once. Context adopts the complete object on its existing safe owner path and uses already-ready FFX, or invalid guides, while preparation is pending.

**Tech Stack:** C++20, Win32 threads/module references, D3D12, existing CPU source-extraction fixtures and cross toolchain.

**Spec:** `docs/superpowers/specs/2026-11-29-hf6-f5-preparation.md`

## Global Constraints

- Keep host deadlines, transport behavior, public DLL exports, 320-byte version-1 progress journal and all existing diagnostic values unchanged.
- Preserve HF5 bounded snapshot completion and its independent main/post retirement proofs.
- Preserve profiles, model selection, image quality, Frame Reuse controls, F5 safety gates and submission/fence ownership. Do not write settings as a fallback.
- Keep `MochizukiNrRuntime.dll` unchanged at SHA256 `2126769905d75623e48ff7f77bae0f5c59c64743bd4aec021486855fe6e88154`.
- Render and context destruction must never join a preparation thread or wait for its result. Workers must never publish into the single-render-owner HostProgress journal.
- One F5 initialization job may run process-wide; cancelled jobs retain this permit until their actual completion. No queued job collection, per-frame thread creation or unbounded retry loop.
- No incomplete, wrong-device or invalidated candidate may reach Record, safety/debug views, status claiming F5 ready, or Submitted.
- All GPU recording, adoption and active-object retirement remain under existing Context owner/fence rules.

## Review Focus

- FFX is cold when F5 is selected: the fallback must not start another synchronous cold provider.
- Same-source temporal gaps repeat while the worker is blocked: preparation must survive without starving or bypassing safety.
- Source/device or engine changes during preparation: stale results must never activate under the new request.
- Context destruction or thread/module startup failure: no wait, leak of worker permit, lost DLL lifetime or use-after-free.
- Failed/unsubmitted history and no Frame Reuse profile: normal safety/reset/control behavior remains unchanged.

---

### Task 1: Prepare F5 off the render path and adopt safely

**Files:**
- Modify: `OptiScaler/dlssnr/amd/F5LegacyFlow.h`, `F5LegacyFlow.cpp`, `PresentExperimental.h`
- Create: `tests/test_f5_preparation_hf6.py`, `tests/f5_preparation_hf6_fixture.cpp.in`
- Modify where extraction contracts change: `tests/host_progress_win_boundary/prepare.cpp.in`, `tests/present_guide_safety_fixture.cpp.in`, `tests/f5_history_reuse_s9_fixture.cpp.in`, `tests/test_ffx_guide_gap.py` and their existing extraction runners.
- Modify: `.github/workflows/birim-testleri.yml` to run the new focused test in the existing guide test group.

**Interfaces:**
- Consumes: existing `F5LegacyFlow::Init`, `Context::ResetGuideHistory(bool)`, `PrepareGuides`, `FlowContinuity` and guide ownership/fence rules.
- Produces: `F5Preparation` with the exact public interface in the spec; `Context` owns one instance plus its existing active `unique_ptr<F5LegacyFlow>`.
- Other HF6 work may later edit `PresentExperimental.h::UpdateNr`; it must not rewrite this task's guide preparation.

- [ ] **Step 1: Add a failing behavioral boundary test.** `blocked_init_keeps_warm_ffx_presenting` blocks the production Init boundary and requires two PrepareGuides returns, one worker job, warm FFX effective provider and no partial F5 reads before release. `blocked_init_with_cold_ffx_returns_invalid_guides` requires zero FlowReady calls and invalid motion. The baseline HF5 must fail because Init remains on the owner; external timeout and cleanup must not hang the test runner.
- [ ] **Step 2: Run RED against HF5 and retain its command, expected failures and control passes** under `/workspace/library-files/lemmylevni-r5-hf6-20261129/validation/f5/red`.
- [ ] **Step 3: Implement `F5Preparation` in the two existing F5 files.** Use the ticket/module/permit ownership from the spec, real release/acquire publication and balanced startup/exception exit paths; no worker-owned references into Context.
- [ ] **Step 4: Integrate effective-provider selection and invalidation in Context.** Resolve readiness before signature/stamp/logging; preserve healthy ready FFX or return no guide; hard reset cancels, same-source soft reset preserves, actual adoption advances the provider boundary once. Status reports preparation/failure separately from F5 warmup/ready. Preserve existing LastError conventions.
- [ ] **Step 5: Complete the focused cases.** Tests assert one-time adoption, FFX/native cancellation, source/device replacement, two-context permit behavior, soft reset survival, hard reset invalidation, module/thread/init failure and exception, destruction while blocked, no stale adoption, balanced references, no worker journal writes, unsent recording rejection and unchanged Frame Reuse setting. Exercise production ownership and render code rather than a duplicate state machine.
- [ ] **Step 6: Run GREEN** with `python3 -B tests/test_f5_preparation_hf6.py --out /workspace/library-files/lemmylevni-r5-hf6-20261129/validation/f5/green` and affected existing guide/history/host-progress tests. Preserve all 27 HF5 completion cases and existing source/submission controls. Keep the full workflow/build for controller's final combined source gate.
- [ ] **Step 7: Self-review and commit** the focused implementation, tests and workflow wiring. Report actual commands/results, RED and GREEN evidence, files and physical-GPU limitations in the task report; no other release metadata changes in this task.
