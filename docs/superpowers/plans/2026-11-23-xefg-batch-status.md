# XeFG batch status implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans or superpowers:subagent-driven-development; preserve behavioral RED before product edits.

**Goal:** Apply actual queried XeFG output counts to the correct batch so a short reset group cannot leave the ledger at its requested size.

**Architecture:** An epoch-bound SDK batch ticket crosses the existing Present/query boundary. The existing bounded queue is updated by exact ID; provider receipt and overlap checks remain authoritative.

**Tech Stack:** C++20, existing mutex/deque, Python production-fragment regression runners, GCC/UBSan.

**Spec:** `docs/superpowers/specs/2026-11-23-xefg-batch-status-design.md`

## Global constraints

- Baseline release source `53b9e562554b82da8e551e7a71b0ae05b99b976a`; separate NR motion fix may precede this task.
- Preserve NR/FG image data, quality gates, reset rules, selected multiplier, latency enable state and version label.
- No FPS improvement claim or package based on CPU tests.
- No global latest-marker or requested-count substitute for exact completed batch identity.

## Review focus

- Normal marker arriving inside Present, and marker arriving before ticket capture.
- Short/empty groups including successful queries with generation warnings.
- SDK frame-ID reuse after owner/context reset and out-of-order older results.
- Failed, foreign or overlapping Present/query receipts.
- Status arriving while several later groups are already marked or while the active group has begun output.

## Task 1: Exact batch-count publication

**Files**

- Modify `OptiScaler/low_latency/input/input_common.h` for the ticket/API.
- Modify `OptiScaler/low_latency/input/input_common.cpp` for epoch capture, exact update and empty-group handling.
- Modify `OptiScaler/hooks/FG_Hooks.cpp` only at capture and status-publication seams.
- Create `tests/test_xefg_batch_status.py` and its fixture if needed.
- Update the existing extracted-hook fixture in `tests/test_mochi_presented_telemetry.py` only for the genuine API/capture changes; retain its original behavioral expectations.

**Interfaces**

`InputCommon::XeFGBatchStatusTicket { uint64_t epoch; uint32_t sdkId; }`.
`capture_xefg_batch_status(uint32_t sdkId)` returns that ticket.
`bool xefg_present_status(XeFGBatchStatusTicket ticket, uint32_t framesPresented)` returns whether the matching live batch was updated.

- [x] Write regression runner extracting the actual batch functions, AntiLag2 marker consumer and count-publication seam; run against current production to preserve behavioral RED for short groups.
- [x] Add ticket capture/reset epoch and exact-ID mutation. Guard invalid epoch, stale ticket and missing batch; skip confirmed empty batches before selecting an output owner.
- [x] Capture the token next to `CapturePresentTicket`; apply after the existing query only when exact receipt, attribution, outer result and count range are valid. Do not require generation-success telemetry to accept warning counts.
- [x] Run the new regression suite GREEN, including malformed/stale/cross-owner and overlap negatives. Use actual production predicates, not a rewritten test-only decision.
- [x] Run the existing hook telemetry regression and relevant frame-history/admission regressions. Inspect all failures before completion.
- [x] Review the diff, record limits and exact source/test hashes, and commit the bounded fix. The full FPS incident remains open.

Evidence: `diagnostics/xefg-batch/red` compiled with 12 behavioral failures among
25 scenarios; `diagnostics/xefg-batch/green` passed all 25. The existing telemetry
suite passed 93 cases, admission 75, and history hook 46 checks. An independent
review reran seven selected scenarios successfully. Hashes and exact commands
are retained with each result. No native Windows/GPU result is implied.
