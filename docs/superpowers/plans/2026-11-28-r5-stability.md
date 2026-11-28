# R5 Stability Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Correct reproduced XeFG frame identity and API-result handling defects and deliver a verified 1.1 Base R5 package.

**Architecture:** Keep the current provider callbacks and GPU ownership model. Extend source reservations to optional resources, replace the modulo reset flags with bounded full-ID records, and correct nonnegative SDK result handling only at admission boundaries.

**Tech Stack:** C++20, Python CPU fixtures, Windows cross-toolchain, PowerShell transactional installer.

**Spec:** `docs/superpowers/specs/2026-11-28-r5-stability-design.md`

## Global Constraints

- Preserve model selection, quality, resolution, passes, Fast settings, zero Warmup, F5, default-disabled FrameReuse and all existing providers/bridges.
- No additional global GPU waits or elapsed-time resource release.
- Reset bookkeeping is bounded at 256 IDs.
- Do not claim physical Windows/GPU/game execution from CPU fixtures or cross-builds.

## Review Focus

- SDK failure/reentrancy must not erase an unconsumed or newly produced reset.
- Full 32-bit ID wrap and different contexts must remain independent.
- Optional source overwrite and lag change must keep all four inputs coherent.
- Warning results retain accepted resources; actual errors still poison/reject.
- Bounded overflow and cancellation must not leak state or claim GPU completion.

### Task 1: Native input bookkeeping

**Files:**
- Modify: `third_party/mochizuki/windows/src/pe/nr_asi_hudcap.cpp`
- Test: `tests/test_mochi110_xefg_optional_frames.py`
- Test: `tests/test_mochi110_xefg_status.py`
- Existing regression: `tests/test_mochi110_xefg_reset_order.py`

**Interfaces:** Preserve `xd::tag`, `xefg_constants`, `xefg_tag` and lifecycle entry points. Reset record versions identify an exact fallback occurrence across an unlocked SDK callback.

- [ ] Add/run real-code regressions: 100/104 reset collision; optional source overwrite; lag transition; failed constants retry; callback reentrancy; cancellation; ID wrap; overflow; positive warnings.
- [ ] Preserve all four source types in `slot` and use promised lag for all types in `tag`.
- [ ] Replace four reset flags with bounded full-ID/version records; consume only the matching record after nonnegative SDK completion; clear on explicit cancellation/retirement.
- [ ] Change the two native UI/HUD-less result admission checks to reject only negative results.
- [ ] Run the new regressions and all 56 existing native cases; commit the corrected behavior and tests.

### Task 2: Main provider API result admission

**Files:**
- Inspect/modify only reproduced admission branches: `OptiScaler/framegen/xefg/XeFG_Dx12.cpp`
- Test: `tests/test_mochi110_xefg_admission_status.py`

**Interfaces:** Existing `SetResource`/`TagStoredResource` and frame-preparation return/state behavior; no provider API or display telemetry changes.

- [ ] Reproduce nonnegative-warning rejection/poisoning with real production function fixtures.
- [ ] Correct only the proven admission comparisons and verify zero/positive/negative results and retry/cleanup behavior.
- [ ] Run adjacent frame-admission regressions; commit changes and test evidence.

### Task 3: Review, release identity and package

**Files:** `OptiScaler/resource.h`, `packaging/v110/`, `.github/workflows/birim-testleri.yml`, `docs/releases/1.1/` and exact plan/spec entries in `packaging/v110/contracts.py`.

**Interfaces:** Existing release recipe, frozen source identity, clean build receipts, installer/lifecycle receipts.

- [ ] Register new regressions, update product/build identity to `base-r5` / `1, 1, 0, 5`, and document remaining limitations.
- [ ] Obtain independent whole-diff review; resolve material findings with failing/passing regressions.
- [ ] Commit/freeze exact source; execute complete CPU workflow, all three clean DLL builds and required supplements.
- [ ] Assemble protected baseline package; execute existing installer and active-model lifecycle gates; finalize only after genuine passing receipts.
- [ ] Publish exact source recovery checkpoint and verified package artifacts; update project handoff with measured results and limits.
