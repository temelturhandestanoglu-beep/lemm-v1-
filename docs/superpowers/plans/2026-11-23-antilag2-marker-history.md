# AntiLag2 Marker History Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove fictitious first-ID repetition and cross-context history from the existing AntiLag2 marker heuristic.

**Architecture:** Keep an optional previous ID in each AntiLag2 instance and guard its read/update/reset with a short mutex scope. Preserve explicit frame types and the existing stalled-marker rule; clear history at the actual context lifecycle boundary.

**Tech Stack:** C++20, Windows/D3D12 and AntiLag2 API boundaries, Python source extraction, GCC/UBSan CPU fixtures.

**Spec:** `docs/superpowers/specs/2026-11-23-antilag2-marker-history-design.md`

## Global Constraints

- An explicit `MarkerParams::interpolated` value remains authoritative.
- Preserve the stalled game-marker fallback and its threshold of 3.
- Release this mutex before any Windows/SDK/driver callback.
- No SDK/model/MFG-quality change, AntiLag2 disable, global real-only fallback, DLSSG modulo replacement, or claimed physical FPS improvement.
- Work in the parent-assigned `work/v236-daniel-nr-fg-20261123` branch. Do not commit; provide the diff and evidence to the parent reviewer.

## Review Focus

- A fresh ID of zero or UINT64_MAX must not be confused with invalid state.
- A second instance with the same ID must not inherit history from the first.
- Reusing one instance after deinit/init or failed init must start with no history.
- Rejecting duplicate init of a live context must preserve that context's history.
- Explicit types and reentrant driver callbacks must not be altered or deadlocked by history synchronization.

---

### Task 1: Own and reset AntiLag2 asynchronous marker history

**Files:**

- Modify: `OptiScaler/low_latency/low_latency_tech/ll_antilag2.h`
- Modify: `OptiScaler/low_latency/low_latency_tech/ll_antilag2.cpp`
- Create: `tests/test_antilag2_marker_history.py`
- Modify: `tests/xefg_batch_status.cpp.in`
- Modify: `tests/dlssg_present_marker_boundary.cpp.in`
- Modify: `tests/upstream_137.py`

**Interfaces:**

- Consumes: `MarkerParams`, `AntiLag2::init`, `deinit`, `set_marker`, `set_async_marker`, and `set_fg_type`; public signatures stay unchanged.
- Produces: instance `std::optional<uint64_t> previous_frame_id` and `std::mutex frame_id_mutex`; extracted-body fixtures supply the same fields.

- [x] **Step 1: Extend the probe into a permanent source-extracted test.**
  Compile the real class and the complete real `.cpp` after replacing includes
  with platform doubles. Add lifecycle tests for deinit/init, failed init and
  duplicate live init. Add same-instance concurrent calls with a constant source
  ID and a reentrant driver-boundary case; keep literal expected classifications.

- [x] **Step 2: Run RED before product changes.**
  Run `python -B tests/test_antilag2_marker_history.py --repo . --out ../v236-work/fg-investigation/antilag-history-lifecycle-red`.
  Expected: compile exit 0; initial/context/lifecycle cases fail behaviorally;
  existing explicit/stall controls pass. Preserve the output directory.

- [x] **Step 3: Implement the approved private history state.**
  Initialize the optional empty. In `set_async_marker`, compare and update it
  under `frame_id_mutex`, then invoke the driver outside the lock. Reset it and
  the last game-present marker counter inside the no-live-context init branch
  and at deinit. Do not reset on rejected duplicate init.

- [x] **Step 4: Adapt affected source-extraction fixtures.**
  Supply the instance optional/mutex declarations to the existing XeFG, DLSSG
  and lifecycle stubs. Preserve all their assertions and simulated boundaries.

- [x] **Step 5: Run GREEN and the affected suites.**
  Run the new test with output `../v236-work/fg-investigation/antilag-history-green`.
  Run `tests/test_xefg_batch_status.py` and `tests/test_dlssg_present_marker_boundary.py`
  into distinct `v236-work/fg-investigation` directories, then
  `python -B tests/upstream_137.py`.
  Expected: every named scenario passes; zero compile or sanitizer errors.
  Use a separate ThreadSanitizer attempt for the concurrent test if the runtime
  supports it; report an infrastructure limitation instead of claiming a pass.

- [x] **Step 6: Review the diff and deliver evidence to the parent.**
  Run `git diff --check`, record exact test counts and limitations, and ask the
  parent for source review. No commit or package acceptance claim in this task.

## Execution evidence

- Final RED: `v236-work/fg-investigation/antilag-history-final-red`; compile 0,
  10 of 15 scenarios fail for the intended defects. The five controls pass.
- GREEN: `v236-work/fg-investigation/antilag-history-green`; 15/15 pass.
- Same-context ThreadSanitizer: `antilag-history-thread-red` reports the old
  static-ID data race; `antilag-history-thread-green` passes with no report.
- Affected XeFG suite: `xefg-batch-green`, 25/25 pass. Affected DLSSG forwarding
  suite: `dlssg-boundary-green`, 38/38 pass.
- `upstream_137.py`: 16/17 pass, including all four AntiLag2 lifecycle cases.
  `LinkIdentity.test_release_stub_identity` cannot run because the required
  `/workspace/scratch/work136/toolchain/windows-cross` directory is absent.
  This environment limitation is reported, not treated as a passing check.
- Parent source review checked empty/zero/max IDs, explicit type precedence,
  history ownership, lifecycle reset, and release of the history lock before
  driver callbacks. The short critical section introduces no SDK call under
  its lock. Existing SDK teardown ownership remains a separate contract.
- The parent registered the permanent test in `birim-testleri.yml` alongside
  the affected FPS regression tests. The worker did not change the shared
  workflow or commit the source.
