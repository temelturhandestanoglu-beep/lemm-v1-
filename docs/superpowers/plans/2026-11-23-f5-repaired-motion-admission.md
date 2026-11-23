# F5 Repaired Motion Admission Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Allow complete validated target-only repair to reach existing F5 quality and recovery checks without erasing the original defect evidence.

**Architecture:** Keep the existing producer and statistics ABI. Change only the invalid-motion early rejection in `Gate::Classify`; a wholly repaired target-only sample proceeds to the unchanged unreliable/rejected quality thresholds. Existing publication and evaluation own all source, completion and recovery guards.

**Tech Stack:** C++20, portable real-header fixture, Python runner, GCC/UBSan. No Windows shader or SDK changes.

**Spec:** `docs/superpowers/specs/2026-11-23-f5-repaired-motion-admission-design.md`

## Global Constraints

- Preserve original counters and the 40-byte statistics ABI.
- Accept no partial repair, failed sanitation, raw/confidence/mask defect, or unproven completion.
- Preserve 15% unreliable / 98% rejected thresholds and two clean samples.
- Preserve source/generation/epoch/dimensions, same-fence, serial, age, cut and current-flow guards.
- Explicitly supersede the R4 no-promotion policy only for complete validated target-only reconstruction.
- Leave general low-confidence reset behavior and other agents' product files untouched.
- Use the assigned work branch; no commit by this agent.

## Review Focus

The quality counters still apply to repaired pixels. A completely repaired but
98%-rejected frame must remain ineligible. Original invalid counts must remain
visible even if the final verdict becomes `Ready`. Zero output after a failed
repair is never equivalent to a validated reconstructed output. Duplicates or a
foreign/new epoch must not advance recovery.

### Task 1: Prove the narrow admission defect

**Files:**

- Create: `tests/test_f5_repaired_admission.py`
- Create: the new spec and this plan

- [x] Write a fixture that includes the real `LegacyGuideSafety.h`; do not copy or model its classification code.
- [x] Run RED on the unchanged product and preserve source SHA, compile output and per-case results under `v236-work/fg-investigation/f5-repaired-admission-red`.
- [x] Send design, RED failures, passing controls and limits to the parent before any product edit.

### Task 2: Apply the parent-reviewed predicate and prove the guards

**Files:**

- Modify after review: `OptiScaler/dlssnr/amd/LegacyGuideSafety.h`
- Modify after review: `tests/legacy_guide_safety.cpp` for superseded expected reasons/admission
- Modify only if the changed admission exposes a directly affected assertion: existing readback/report fixtures

- [x] Confirm parent design review, then require exact complete repair before bypassing the invalid-motion early return.
- [x] Retain normal quality classification and the existing clean-sample / continuity machinery; remove only a recovery branch made redundant by the new classification.
- [x] Run the new regression GREEN.
- [x] Run the affected existing policy/readback and diagnostic-report suites; update superseded policy expectations with their original negative controls intact.
- [ ] Run `git diff --check`, review the narrow diff, and provide evidence and exact coverage limits to the parent. Do not commit.

## RED evidence

The fixture compiled with GCC/UBSan and strict warnings, exit 0. Nine of 22
scenarios fail behaviorally on the unchanged header: persistent repair, both
clean/repaired transitions, already-ready history, below-threshold quality,
normal quality reasons at both rejection limits, weak-but-trusted repaired
content, and post-cut recovery. Thirteen controls pass for original diagnostics,
partial/failed repair, other invalid evidence, invalid statistics, scene cut,
current-flow failure, source identity, gap/fence change, completion, duplicate/old
samples, stale/future samples and reset. Two quality-limit REDs concern the
classification reason; both old and proposed policies remain ineligible there.

An initial fixture-only misleading-indentation compile error was corrected
before this behavioral RED and retained separately as
`f5-repaired-admission-fixture-compile-error`. No product header was changed.
The real test passes producer statistics to the actual header; it does not run
the export shader or a Windows/FG runtime.

## GREEN evidence and review status

The parent approved the predicate and removal of the now-redundant continuity
repair branch after reviewing the spec and RED. The product edit changes only
`LegacyGuideSafety.h`. Original counters and producer shaders are unchanged.

- Direct-header repaired-admission regression: **22/22**, UBSan.
- Existing F5 safety: **17 shader-body, 26 policy, 14 readback cases**, all pass.
- Existing Present guide-safety: **28/28**, real Context bodies with modeled D3D12 boundaries.
- Existing F5 continuity: **152 assertions over 144 scenarios**, all pass.
- Existing NR motion validity: **16/16**, all pass.
- Recovery diagnostic report: **27 assertions with UBSan and 27 with Ofast**, all pass.

Only superseded policy assertions changed: a completely repaired sample may
become Ready after normal recovery; repaired all-rejected remains ineligible
with its normal LowConfidence reason. The periodic complete-repair continuity
scenario no longer requests resets or recovery, while partial repair, all-
rejected repair, and every general soft-confidence expectation stay intact.
`test_f5_repaired_admission` was added to the existing F5 CI loop with no other
workflow registration change. `git diff --check` passes.

Evidence is under `v236-work/fg-investigation/*admission-green`. The recovery
report result is `f5-report-admission-green`. Independent read-only review was
requested from the delivery agent; parent integration and commit remain pending.
These are portable CPU checks, not Windows/D3D12 or game execution.
