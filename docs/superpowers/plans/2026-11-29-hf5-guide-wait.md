# HF5 Guide Completion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restore completion-aware admission of independent guide snapshots within the existing frame budget and expose the remaining PrepareGuides stall accurately.

**Architecture:** Keep HF4's independent snapshot and actual producer signal. Add bounded observation of that signal under the existing deadline, retaining one identity-bound final proof. Extend the existing detail word for the remaining preparation boundaries; retain all NR ownership and bridge behavior.

**Tech Stack:** C++20, D3D12, Windows synchronization, Python CPU fixture runners, Linux Windows cross toolchain.

**Spec:** `docs/superpowers/specs/2026-11-29-hf5-guide-wait.md`

## Global Constraints

- Base source: `06222f809475575e7edabd990bdbf56f089eaabc` (HF4).
- Existing total guide deadline remains default/cap 16 ms; no renewed full allowance and no host deadline changes.
- A real, matching producer fence observation is mandatory for snapshot export; main/post fences still own reuse and retirement.
- Journal remains 320 bytes, version 1; all existing detail values and runtime ABI remain unchanged.
- Only core release identity becomes `base-r5-hf5`; HF4 runtime source edition and delivered binary remain unchanged.
- File version 10.0.0.1 and product version 1.1.0.5 remain unchanged.
- No physical GPU/game acceptance is claimed; no speculative F5 initialization redesign or profile/quality change.

## Review Focus

- Snapshot completes during the allowed wait while consumer remains pending: export succeeds without retiring consumer resources.
- Event setup uses the last portion of the grant: wait does not restart a 16 ms allowance.
- Event failure, stale wake, failed signal and UINT64_MAX: no unsafe export and no null-handle blocking.
- Current scene cut or F5 rejection arrives with completion: the same final proof controls both safety and export.
- Resize/SDK lease or post/native layouts remain live: no event/resource retirement by guide completion alone.

---

### Task 1: Bounded producer completion, precise diagnostics and core identity

**Files:**
- Modify: `OptiScaler/dlssnr/amd/PresentExperimental.h`
- Modify: `OptiScaler/diagnostics/CoreGuideDetails.h`
- Modify: `tests/test_present_guide_safety.py`
- Modify: `tests/present_guide_safety_fixture.cpp.in`
- Create: `tests/test_guide_completion_hf5.py` (production extraction/fixture boundary tests; auxiliary `.cpp.in` under tests permitted if needed)
- Modify: `tests/test_host_progress_hf4.py` and `tests/host_progress_win_boundary/` only for necessary real PrepareGuides detail fixtures
- Modify: `.github/workflows/birim-testleri.yml` to run the new behavior tests in the existing guide/host group
- Modify: `OptiScaler/resource.h` and `packaging/v110/test_historical_contracts.py` for the exact current core HF5 identity only
- Modify: `provenance/mochi110-upstream.json` to add the HF5 scope without changing historical provenance
- Fixture compatibility edits are allowed only when actual production extraction requires them; keep existing behavioral assertions.

**Interfaces:**
- Consumes: `MotionEvidence::Completion`, `MotionEvidence::RemainingMs`, `Context::RemainingGuideBudget`, actual snapshot/main/post fence and ownership state, `GuideProgress::Call` and `Scope`.
- Produces: a Context-owned bounded snapshot completion observation and stable detailed journal markers, used by the unchanged proof gates. Preserve public APIs and `FinishExport` identity validation.

- [ ] **Step 1: Write the failing runtime-boundary regressions.** Name the production break each assertion catches. In `test_guide_completion_hf5.py`, exercise the real extracted Context path with a producer initially one value behind, completion during a 3 ms remaining grant, and a still-pending consumer. Assert matching snapshot export, no main retirement and no renewed budget. Add ready, budget-expired, failed-signal, removed-device, event-failure and delayed scene-cut/F5 cases with literal expected outcomes.
- [ ] **Step 2: Run against HF4 and retain RED evidence.** Expected failure is rejected normally completing snapshot, not missing symbols or fixture compilation failure. Reuse the existing real Context extraction and substitute only platform boundaries.
- [ ] **Step 3: Add the minimal Context-owned snapshot wait.** Preserve lifetime and identity proof; read before waiting, recalculate the remaining grant after event setup, wait only on a nonnull event for the real snapshot signal, then read once for authoritative safety/export. Update timing observation to truthfully indicate that a snapshot wait was attempted without claiming a full NR wait.
- [ ] **Step 4: Add fine PrepareGuides details with behavioral RED/GREEN evidence.** Keep IDs through `0x47000044` unchanged; allocate subsequent values with descriptive names. Cover the spec's unlabelled boundaries, plus a provider-change record before first F5 initialization. Test the real shared journal from an independent reader during a blocked callback and verify unchanged results, call sequence, parent age and LastError.
- [ ] **Step 5: Run focused GREEN checks.** Run new guide-completion tests, `test_present_guide_safety.py`, `test_guide_export_diagnostics.py`, `test_host_progress_hf4.py`, `test_present_submission_lifetime.py`, native/post guide tests and `packaging/v110/test_historical_contracts.py`, writing outputs under `/workspace/library-files/lemmylevni-r5-hf5-20261129/build/focused/`. Include event and resize/reuse cases from Review Focus. Do not alter current HF4 runtime behavior or edition.
- [ ] **Step 6: Self-review, commit and report.** Update only the current core identity to HF5, document the diagnostic limit, and commit the scoped implementation/tests. Controller then runs the full committed workflow and clean core build once after independent review; do not launch a duplicate broad workflow or binary build in the implementer.

## Controller verification and delivery

Review Task 1 against this spec, fix identified defects through the same implementer, then obtain whole-branch review. Freeze the final source/tree, run the committed full CPU workflow and clean core build. Verify exports/imports and unchanged runtime SHA against HF4, create the one-DLL ZIP, preserve a private source checkpoint and project memory, and deliver only the necessary patch with brief test limits.
