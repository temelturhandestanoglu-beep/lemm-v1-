# Rendered churn R7 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Execute the previously separate production rendering and native lifecycle boundaries together and retain replayable Windows evidence.

**Architecture:** An isolated driver includes the immutable R4 fixture and uses its actual provider/interoperability bodies. A separate Python oracle validates exact event order, lifecycle, frames, pixels and diagnostics. A new private CI branch runs Windows smoke and 300-second soak.

**Tech Stack:** C++20/MSVC, D3D12 WARP/DXGI, Python 3 standard library, PowerShell 7, GitHub Actions Windows 2025.

**Spec:** `docs/superpowers/specs/2026-11-21-rendered-churn-r7-design.md`

## Global Constraints

Production `0682aaf702b94386e37fbe94720b37cd69c7f7ad` and previous CI files remain unchanged. CI parent `1d3ea49c8588c1997c3ec8bcc8fd843b7113b748`. No private host/model or product release. Smoke child <=180 seconds with a five-minute outer step; soak >=300 seconds between completed cycles AND >=300 seconds verified group work after the first cycle; soak child <=420 seconds, workflow <=20 minutes. Reused COM addresses are valid across closed instances.

## Review Focus

Epoch and address reuse; destructor before survivor progress; mandatory/lossless diagnostics; rehashed stale identities/pixels; fake elapsed-time claims. Each is covered by Task 1 negative controls and Task 2 native evidence.

### Task 1: Semantic trace oracle

Files: new `ci/rendered-churn/verify.py`, `test_oracle.py`, `synthetic_fixture.py`.
Consumes: exact trace contract in the spec and immutable R4 group oracle.
Produces: `verify_trace(path, directory, mode)` and CLI described by the spec.

- [x] Write independent smoke and adverse-event unit tests; first demonstrate failure with no R7 oracle.
- [x] Implement minimal semantic validation, full captured pixels, diagnostics and elapsed-work checks.
- [x] Verify negative controls reject dropped/reordered destruction, wrong epochs/frames, stale packets, lost debug records, corrupt captures and false soak claims.
- [x] Run original 13-test R4 oracle suite and R6's 14 semantic controls as regressions.

### Task 2: Native combined rendering/lifecycle driver and CI

Files: new `ci/rendered-churn/churn.cpp`, `run-ci.ps1`, `emit_evidence.py`, `restore_evidence.py`, `build_report.py`, `test_evidence.py`, `source-pin.json`, `README.md`; new `.github/workflows/lemmylevni-rendered-churn-r7.yml`.
Consumes: unchanged R4 source manifest and Task 1 event contract/oracle.
Produces: actual Windows smoke/soak traces, ten full captures and hashes, isolated source commit, source/test checkpoint.

- [x] Use native behavior assertions as the C++ test first; keep product bodies unchanged.
- [x] Implement deterministic cycle schedule and release A's entire object before survivor B advances.
- [x] Fail closed on unavailable diagnostics and inspect external DXGI observer after Device destruction.
- [x] Review full change independently before running the isolated Windows job.
- [ ] Run smoke first, then 300-second soak only after smoke succeeds; preserve failure logs.
- [ ] Restore exact native records locally, rerun semantic oracle, and record source/evidence identities.
- [ ] Persist source/evidence in the existing private repository; update Notion and existing task checkpoint without changing the product gate.
