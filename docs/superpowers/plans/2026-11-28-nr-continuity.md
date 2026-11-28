# NR continuity repair implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove proven NR interruption causes while preserving the R2 resource and route safety contracts.

**Architecture:** Keep the existing producer, route coordinator and runtime. Use FFX's existing reset operation for safe same-source gaps, classify only verified live compatibility settings, and expose bounded producer rejection diagnostics. Independent agents investigate SDK and lifecycle boundaries; the root integrates production changes and a fresh reviewer checks the full diff.

**Tech stack:** C++20, D3D12, FidelityFX Optical Flow, Mochi Vulkan runtime, Python CPU regression harnesses, PowerShell installer tests, Windows cross-compilation.

**Spec:** `docs/superpowers/plans/2026-11-28-nr-continuity-spec.md`

## Global constraints

- User authorized implementation and delivery; no repeated plan or worktree approval.
- Version remains 1.1; corrected build is base-r3.
- Preserve frozen R2 source, release archives, user logs and evidence.
- No reduced resolution/model quality, stale-guide admission, larger wait budget, or unrelated feature work.
- Only confirmed completed ownership permits resource reuse; unknown settings remain structural.

## Review focus

- A recorded but unsubmitted FFX dispatch must not leave reusable internal resource-state history.
- A pending fence or failed Signal must not become completion proof.
- Concurrent settings writes and file watching must not reopen an obsolete route epoch.
- Switching model, adapter, layers or native configuration must still drain both owners.
- Fast/Interleaved changes must not leave old settings identity attached to a new frame.

---

### Task 1: Preserve FFX allocations across safe history gaps

**Files:** `OptiScaler/dlssnr/amd/PresentExperimental.h`; new actual-body regression under `tests/`.

**Interfaces:** Existing `ResetGuideHistory(bool)`, `FollowGuideSource(SourceStamp)`, `RecordFlow(bool)`, queue Signal and guide submission result. No external ABI change.

- [x] Run an actual-body regression against R2: same-source bypass followed by completed ownership retains allocations, clears stale identities, and requires six warm-up dispatches. Expect the retained-allocation assertion to fail.
- [x] Track an FFX recording until proven submitted under the covering Signal; use destructive reset for unconfirmed recording/failure and preserve healthy allocations only for safe same-source history resets.
- [x] Run source/generation, failed-dispatch, discarded-list, failed-Signal and warm-up cases; run existing motion/F5/source ownership regressions. Expect all to pass without relaxing export validation.
- [x] Commit the fix and its tests; record commands and results.

### Task 2: Keep verified live compatibility edits on the active session

**Files:** `LemmylevniControls.cpp`, `MochizukiRouteController.cpp`, compatibility settings helper, `MochizukiModelTelemetry.h` and runtime callsite only if required for settings identity; targeted tests.

**Interfaces:** Existing atomic `Transaction` original/committed documents and coordinator invalidation. A shared conservative predicate classifies live-only compatible documents; unclassified changes use the existing invalidation path.

- [x] Reproduce unnecessary route/session retirement on a Fast-only edit, including file timestamp observation; expect R2 to invalidate the route.
- [x] Prove the exact live key set against runtime polling and network-key construction, then implement the conservative classifier and notification/watcher use. Preserve native and structural drains.
- [x] Test model/adapter/unknown/invalid changes, interleaved settings identity, concurrent callback/watcher ordering and first observation. Expect live changes to retain the route and structural changes to close it.
- [x] Run existing settings transaction, config snapshot, model writer, migration and route tests; commit only after green results.

### Task 3: Diagnose remaining guide rejection

**Files:** Existing rate-limited NR guide diagnostic; release metadata and release notes; committed workflow if needed to run new regressions.

**Interfaces:** Existing `FrameLifecycle::Rejection`, producer serial/fence and guide epoch; unchanged admission contract.

- [x] Verify XeFG recovery after long missing-guide intervals using its actual production admission body; change it only if this exposes a concrete defect.
- [x] Add the producer rejection reason and actual fence evidence to the existing bounded diagnostic, retaining all rejection gates.

### Task 4: Expose official controls and compare the working 1.04 baseline

**Files:** `MochizukiOfficialControlsMenu.h`, `MochizukiNativeSettingsMenu.h`, `DlssNr_Menu.cpp`, native window request; actual ImGui regression. No Daniel backend change without a reproduced regression.

- [x] Reproduce missing typed controls with real ImGui item/mouse replay, not a symbol-presence assertion.
- [x] Implement buffered, explicitly applied controls with real official keys and four navigable tabs. Keep adapter election separate from opening the native window; prevent hidden writes while inspecting controls.
- [x] Verify compatibility/blocked route behavior, exact enum values, model/quality preservation, selected-layer/global bindings, Frame Reuse conflicts, layer materialization/copy, failed write and concurrent editor retry.
- [ ] Compare 1.04 Mochi/XeMFG source and packet ownership/continuity changes; preserve Daniel and verify the actual R3 companion payload before delivery.

### Task 5: Review, freeze and deliver

**Files:** Release metadata/notes; committed workflow; external source-bound runners and validation evidence.

**Pre-freeze review:** Independent review closed with no open Critical/Important findings. Its invalid-live-value case is covered by 382 cases in each of UBSan/fast-math; valid wilsjo2 duplicate-auto/empty inheritance is covered by actual upstream parsers and actual menu replay. Current focused menu evidence is 36 scenarios / 346 checks; actual native parser materialization is 5 scenarios. Full frozen-source release gates below remain distinct.

- [ ] Obtain a fresh full-branch review, address material findings with regressions, freeze source, and run the complete committed workflow plus relevant supplemental cases.
- [ ] Build core/native/runtime from the frozen source, assemble and validate the real package/installer, preserve rollback and old configuration, and produce readable test evidence and checksums.
- [ ] Save the package and source checkpoint; report completed behavior and physical GPU verification limits accurately.
