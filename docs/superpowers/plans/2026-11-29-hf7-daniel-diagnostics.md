# HF7 Daniel and Diagnostics Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Isolate Daniel mutable files per host, expose preparation failures, fix unsafe Present lock reentry, and keep real faults visible after asynchronous startup probes.

**Architecture:** Reuse public HostArgs path separation and the existing recorder's fixed wire format. Add narrowly typed evidence at existing boundaries, a same-thread admission guard, and strict diagnostic classification without changing model or scheduling policy.

**Tech Stack:** C++20 / Win32 / DXGI / D3D12, existing ASan/UBSan CPU fixtures, Python decoder, clang-cl cross build.

**Spec:** docs/superpowers/specs/2026-11-29-hf7-daniel-diagnostics.md

## Global Constraints

- Preserve selected model, quality, resolution, passes, Fast settings, FG providers, and the 200 ms bridge hard budget.
- Preserve existing LMVD v1 layout (152080 bytes), site IDs 1–107, immutable first retained error per exact known key, loss counters, and conservative bridge authentication. Append site IDs only and resynchronize the dictionary.
- Do not alter old capture bytes, reinterpret old Failed records as Deferred, claim physical GPU/game execution from CPU doubles, or claim the HF6 Present1 root cause is proven.
- No vendor binary patch, extra model copy, broad mutex removal, or unconditional UNAVAILABLE suppression.
- Preserve canonical verified host/runtime/model/carrier paths. Mutable configuration must be private to one host process lifetime.
- New tests execute production functions or extracted production boundaries; use doubles only for unavailable Windows/GPU/vendor boundaries.
- Main product and user-facing diagnostic prose remain Turkish.

## Review Focus

- PID reuse, two simultaneous hosts and nested reparse ancestors must not share or redirect mutable configuration (Task 1).
- A second optional workspace failure must preserve the usable first workspace and expose the failed stage without claiming the whole preparation failed (Task 2).
- Present called on a thread already holding a different FG mutex label must return before state/latency mutation; ordinary same-thread nested and worker output presentations must still complete with the mutex enabled (Task 3).
- Unknown, truncated, unavailable or thread-mismatched runtime error information must never turn an actual UNAVAILABLE fault into Deferred (Task 4).
- Historical captures with first-error saturation and copied-scope history faults must keep original outcome/identity and show additional faults exactly once (Task 4).

---

### Task 1: Daniel mutable-file ownership and exact target evidence

**Files:**
- Modify: OptiScaler/framegen/nvngx/DanielRuntime.cpp
- Modify: OptiScaler/framegen/nvngx/DanielRuntimePaths.h
- Modify as needed: OptiScaler/diagnostics/FaultEvidenceOperations.h
- Append: OptiScaler/diagnostics/FaultEvidenceSites.def (reserve ID 108 for DanielSessionBinding)
- Regenerate: tools/fault-evidence-schema-v1.json
- Create: tests/test_daniel_session_hf7.py and focused fixture(s)
- Adapt affected existing Daniel bootstrap/runtime/file fixtures only where interfaces change.

**Interfaces:**
- Consumes: existing SharedBinding and HostArgs; GetCurrentProcessId and GetProcessTimes.
- Produces: `Paths::ForProcessSession(const SharedBinding&, uint32_t pid, uint64_t birth) -> std::optional<SharedBinding>` or an equivalently named documented pure helper. It changes only storeDirectory/gameIni/logPath to `DanielMFG/sessions/<pid>-<birth>/...` and rejects zero identity.
- File detail contract: `role=1` global settings, `role=2` game INI, `object` stable path fingerprint. Propagate these through create/write/flush/replace/readback evidence without replacing raw Win32 codes. New helper/header details must be recorded in report for Task 4.

- [ ] **Step 1: Write failing behavior tests.** Assert different PID or birth produce disjoint mutable paths, same lifetime retries retain paths, and immutable asset roots are identical. Exercise two actual child processes via the real bootstrap/write logic with distinct selections and verify each effective HostArgs config/readback remains its own. Inject replace denial separately for both target roles; expect exact Win32 5 and distinct target metadata. Reject sessions-root/child links and zero birth without touching external paths.
- [ ] **Step 2: Run RED.** `python3 -B tests/test_daniel_session_hf7.py --out <evidence>/task1-red`; preserve expected failing assertions.
- [ ] **Step 3: Implement binding projection before state publication.** Fetch birth once; use the same private binding for bootstrap and live changes. Validate all introduced ancestors and keep writes short/nonblocking per existing scheduling. Log effective private targets. Do not copy assets, clear sibling directories or silently fall back to shared config.
- [ ] **Step 4: Run GREEN and affected regression suites.** New suite plus test_daniel_runtime.py, test_daniel_bootstrap.py and existing file-boundary integration cases denied/collision; preserve exact commands/results. Update brittle fixtures only to consume production HostArgs, not to bypass checks.
- [ ] **Step 5: Commit and report.** Report public helper, role/fingerprint schema, test evidence and OS-boundary limitations; no broad dependency edits.

### Task 2: Daniel preparation stages and readiness evidence

**Files:**
- Modify: OptiScaler/dlssnr/backend/DanielNrBackend.cpp
- Create if useful: OptiScaler/dlssnr/backend/DanielPreparationEvidence.h
- Append: OptiScaler/diagnostics/FaultEvidenceSites.def (reserve 109 DanielPrepareStage, 110 DanielPrepareException)
- Regenerate: tools/fault-evidence-schema-v1.json
- Create: tests/test_daniel_preparation_hf7.py and focused fixture(s)
- Adapt affected worker/cache/retirement fixtures for the production changes.

**Interfaces:**
- Consumes: existing aggregate DanielWorker scope and exact FFX/HRESULT boundaries, Task 1's binding (no duplicate writing).
- Produces: stage IDs in Details.phase: 1 retirement, 2 carrier, 3 context, 4 output, 5 staging, 6 conversion, 7 Fast resources; slot index in Details.observed when applicable. Exception site records the last entered stage and a non-HRESULT exception category. Keep IDs stable and report decoding contract for Task 4.

- [ ] **Step 1: Write failing behavior tests.** Execute real worker path with carrier unavailable, previous context busy, create/observe FFX failure, output/staging HRESULT failure, conversion/Fast exception, first-slot success/second-slot failure and fully ready capacity. Assert exact stage, original code where available, no false Prepared on failed aggregate, and preserved usable capacity for partial success. Verify settings publication alone does not emit Prepared.
- [ ] **Step 2: Run RED.** `python3 -B tests/test_daniel_preparation_hf7.py --out <evidence>/task2-red`.
- [ ] **Step 3: Add stage scopes and final detail.** Keep ownership/retirement/admission decisions intact; preserve borrowed/retained GPU resources and existing 500 ms scheduling policy. Catch paths retain stage context. Do not add filesystem or blocking work to per-frame preparation admission.
- [ ] **Step 4: Run GREEN and affected worker/cache/retirement suites.** Use production-body fixtures and ASan/UBSan where current harness supports them. No test-only conditional behavior in production.
- [ ] **Step 5: Commit and report.** Include exact stage semantics, what native boundaries remain doubles and report paths.

### Task 3: Present mutex admission and held-owner evidence

**Files:**
- Modify: OptiScaler/hooks/FG_Hooks.cpp
- Create if useful: OptiScaler/diagnostics/PresentMutexEvidence.h
- Modify only if proven necessary: OptiScaler/OwnedMutex.h
- Append: OptiScaler/diagnostics/FaultEvidenceSites.def (reserve 111 FgLockHeld)
- Regenerate: tools/fault-evidence-schema-v1.json
- Create: tests/test_fg_present_lock_hf7.py; reuse actual shared-owner production extraction and real OwnedMutex.
- Adapt affected FG fixture support as needed, preserving existing coverage.

**Interfaces:**
- Consumes: existing owned mutex owner-label/thread inspection, original/nested Present forwarding, lifecycle scope and SDK transaction role.
- Produces: incompatible same-thread admission returns DXGI_ERROR_WAS_STILL_DRAWING before frame/latency mutation and never unlocks a borrowed owner. A FgLockHeld scope exists while FGPresent actually owns its acquired mutex; Details.object is the same mutex pointer as FgLock acquire scopes, Details.role is the operation label. Thread and invocation from recorder provide owner correlation without fabricating host frame on worker output.

- [ ] **Step 1: Write failing behavior tests.** With FGUseMutexForSwapchain=true, real OwnedMutex and Dx11wDx12, invoke actual FGPresent while same thread owns label555/1; bound test execution to detect self-wait and assert no state/SDK mutation or stolen unlock. Include ordinary label2/nested Present→Present1, SDK callback waiting on real worker physical output, and foreign thread holding/releasing mutex. Assert one live hold scope spans blocked external Present and closes with actual ownership, including unwind/early return.
- [ ] **Step 2: Run RED.** `python3 -B tests/test_fg_present_lock_hf7.py --out <evidence>/task3-red`; a bounded hang or failing admission assertion is valid reproduction, not unexplained timeout.
- [ ] **Step 3: Implement early incompatible reentry guard and ownership-scoped evidence.** Keep external-call and post-Present completion/fence ordering. Use RAII for newly managed ownership where needed; do not release a mutex acquired by an outer call or infer another thread's rights from label alone. Preserve DO_NOT_WAIT and TEST semantics.
- [ ] **Step 4: Run GREEN and affected lifecycle/shared-owner/nonblocking suites.** Include mutex-enabled shared SDK/native owner and nested combinations. Do not declare the original HF6 stall fixed solely from these CPU cases.
- [ ] **Step 5: Commit and report.** Include lock dependency finding, exact protected lifetime, evidence contract and test coverage.

### Task 4: Pending preparation classification and complete diagnostic summaries

**Files:**
- Modify: OptiScaler/dlssnr/backend/LmxxfBackend.cpp
- Create if useful: OptiScaler/dlssnr/backend/MochiPreparationOutcome.h
- Modify: tools/read-fault-evidence.py
- Modify: OptiScaler/diagnostics/FaultEvidenceReport.h
- Create: tests/test_fault_evidence_hf7.py and focused fixture(s)
- Preserve: OptiScaler/diagnostics/FaultEvidenceState.h retention/wire semantics.

**Interfaces:**
- Consumes: Task 1 target roles and Task 2 stages, Task 3 held-lock object/role.
- Produces: prepareModel diagnostic classifier with unchanged raw result and control flow; only same-call UNAVAILABLE plus immediate successful TLS GetLastError matching a complete known pending message becomes Deferred. Known messages come from pinned runtime source and are exact full-string comparisons. Unknown/truncated/empty/retrieval-failed/non-UNAVAILABLE stays Failed.
- Summary adds raw auxiliary Windows code, known symbol for code5/32, target/stage fields, and deduplicated retained errors beyond first_errors. Domain None remains no SDK result; a closed scope does not assert thread exit.

- [ ] **Step 1: Write failing behavior tests.** More than16 known pending prepareModel probes followed by a real Daniel error must retain the real first error. Include runtime reason from another thread, invalid-format UNAVAILABLE, empty/truncated/unknown reason and throwing retrieval. Assert no change to raw4 or retry/admission result. Decode both supplied HF6 captures: PID4716 text must include auxiliary5 and PID5060 text must include history DanielWorker origin64937 exactly once, without changing old outcomes or verified=false. Test C++ report with equivalent real recorder snapshots.
- [ ] **Step 2: Run RED.** `python3 -B tests/test_fault_evidence_hf7.py --out <evidence>/task4-red`.
- [ ] **Step 3: Implement strict classifier and summaries.** Read runtime TLS error before RefreshRuntimeStatus or another runtime call. Keep first-error identities/pool untouched; display additional retained failures without pretending overwritten history is complete. Formatting happens off render path.
- [ ] **Step 4: Run GREEN plus existing recorder/integration/model-worker suites.** Re-run historical dictionary tests and actual capture decoding. Add the four new test runners to the existing committed CPU workflow once all interfaces are integrated.
- [ ] **Step 5: Commit and report.** State finite retention limits and CPU/native boundaries explicitly.

## Final integration and delivery

- [ ] Run one full committed CPU workflow after all task reviews; fix only demonstrated regressions with evidence.
- [ ] Complete independent whole-branch review, including shared interfaces and resource lifetime; resolve important findings.
- [ ] Set HF7 identity using existing release metadata; cross-build the exact clean source with current verified toolchain.
- [ ] Package the tested core update, readable changes/limitations, source checkpoint and hashes without changing model/runtime payloads.
- [ ] Save deliverables and update the existing Notion project memory. Report actual test/build coverage and any remaining SDK/game uncertainty.
