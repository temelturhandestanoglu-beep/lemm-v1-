# HF6 Fault Evidence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship a reusable, versioned diagnostic recorder with the next repair so later failures preserve the actual unfinished/error boundary and its identity.

**Architecture:** A bounded file-backed recorder separates live operations, recent events and first matching failures. Production wrappers publish memory-only evidence; an offline decoder and the existing report worker produce conservative Turkish findings. Explicit menu asset verification moves to an owned worker.

**Tech Stack:** C++20, Win32 mapped files/SEH, existing GPU/bridge receipts, Python standard library decoder, CPU/native-boundary fixtures and pinned cross build.

**Spec:** `docs/superpowers/specs/2026-11-29-hf6-fault-evidence.md`

## Global Constraints

- Preserve the 320-byte version-1 HostProgress ABI, existing detail IDs, public DLL exports, host deadlines, transport/ACK behavior and real Present call count/arguments/results.
- Keep HF5 snapshot completion, GPU retirement proofs, Frame Reuse settings, profiles, model selection and image quality unchanged except the separately specified F5 preparation and asynchronous local asset check.
- Keep Mochizuki runtime bytes unchanged: SHA256 `2126769905d75623e48ff7f77bae0f5c59c64743bd4aec021486855fe6e88154`.
- Recorder producers do no file I/O, logging/formatting, heap allocation, loader lookup, explicit flush, waiting mutex, thread join, new GPU query or extended timeout. All scans/CAS/read attempts have fixed limits.
- Diagnostic failure must disable or drop observation without changing the original operation. Preserve LastError, return/reference/exception behavior and call each wrapped operation exactly once.
- No network upload, hidden model/quality fallback, broad SEH catch, process suspension, forced hang dump or swallowing of application exceptions.
- Open operations remain separately retained until End; history churn on another thread cannot evict them. Dropped, overwritten, inconsistent, incomplete and unavailable evidence is explicit.
- Every diagnostic conclusion distinguishes direct native error, unfinished call, correlated bridge termination and unknown internal cause. Never equate memory allocation failure, device loss or model failure with a timeout without the corresponding result.
- One final independent whole-branch review, one full workflow and one clean core build follow component task reviews. Implementers run focused tests only.

## Review Focus

- A process dies midway through publication while another long operation remains open: last committed evidence survives without mixed fields.
- Diagnostic storage fails or the view faults: the original API still executes exactly once and keeps its result/LastError.
- Request/model/source changes while a worker or verifier runs: an old result cannot claim the new request or update its ready state.
- A different session/build or benign timeout resembles a terminal error: decoder must refuse an unsupported causal conclusion.
- Native x64 with no bridge, unknown future site and full pools: observation degrades explicitly without disabling the product or changing ABI.

---

### Task 1: Bounded recorder, native persistence and versioned decoder

**Files:**
- Create: `OptiScaler/diagnostics/FaultEvidenceState.h`, `FaultEvidence.h`, `FaultEvidence.cpp`, `FaultEvidenceSites.def`.
- Create: `tools/read-fault-evidence.py`, `tools/fault-evidence-schema-v1.json`, `docs/diagnostics/FAULT-EVIDENCE.md`.
- Modify: `OptiScaler/dllmain.cpp`, `OptiScaler/BuildInfo.h`, `BuildInfo.cpp`, `OptiScaler/OptiScaler.vcxproj`, `OptiScaler.vcxproj.filters` for initialization, source identity and build registration.
- Create: `tests/test_fault_evidence_hf6.py`, `tests/fault_evidence_hf6.cpp`, native-boundary and terminated-child fixtures under `tests/fault_evidence/`.
- Modify: `.github/workflows/birim-testleri.yml` to append the new test to an existing appropriate diagnostics group without moving unrelated exclusive groups.

**Interfaces:**
- Produces: the exact namespace/functions/types in the spec; document concrete named Correlation/Details/Snapshot/Span fields and wire offsets for Task 2 in the report and schema file.
- Produces: no-op before init; native InitializeNative/Stop; nonblocking BindBridge; bounded ReadSnapshot; explicit availability/path accessor for the report worker.
- Produces: `BuildInfo::SourceRevision()` returning actual compiled revision or explicit unknown; no new exported ABI.
- Consumes: existing loader-lock-free getGpuInfo initialization; core module path; existing source build metadata.

- [ ] **Step 1: Write RED tests** `open_span_survives_other_thread_history_wrap`, `terminated_writer_preserves_committed_slot`, `old_token_cannot_end_new_operation`, `first_error_not_relabelled_by_deferred`, `corrupt_or_wrong_session_is_not_diagnosed` using the planned production API and real concurrent/mapped boundaries. Keep initial unavailable behavior as failing evidence; do not duplicate the recorder algorithm in the fixture.
- [ ] **Step 2: Run and retain RED** with `python3 -B tests/test_fault_evidence_hf6.py --out /workspace/library-files/lemmylevni-r5-hf6-20261129/validation/fault-evidence/red`.
- [ ] **Step 3: Implement fixed protocol and facade.** Use version 1, 64/256/16 pools, <=1 MiB mapping, <=3 read attempts, bounded producer operations, explicit loss, full identities and exact result domains. Implement nested scope ownership and balanced End; incomplete/unknown outcomes remain explicit.
- [ ] **Step 4: Implement native mapping and failure isolation.** Initialize/pre-touch once on getGpuInfo before its Mochi route work; other startup workers may run first and must remain no-op/unknown. Test BindBridge-before-init replay without a wait. Create-new `.lmvd` file, bounded directory fallback/retention; no persistent thread or extra ABI. Restrict SEH to in-range in-page faults, preserve LastError, leave borrowed storage process-owned on Stop. Add actual source revision to metadata.
- [ ] **Step 5: Implement decoder and format documentation.** Parse strict bounded wire fields, source dictionary/version and valid publication; output SONUC.txt/Rapor.json; join bridge logs only on matching identity. Document native-time versus GPU-time, first-chance exception, unknown internal SDK cause and all unobserved conditions.
- [ ] **Step 6: Run GREEN and concrete edge cases.** Include nested/unwind/return, pool exhaustion, sequence limit, concurrent publishers, partial writes, file startup failure, mapped fault filter, stop during publication, process-birth/PID reuse, corrupt sizes/build/schema/unknown sites, real test-child termination and native x64 no-bridge. Run Windows-specific harness only if supported and label actual platform. Retain final command/output and initialize/stop integration checks; no broad release build yet.
- [ ] **Step 7: Self-review and commit.** Report exact API/fields, dictionary rules, tests and physical limits. No production GPU/SDK call-site instrumentation outside startup in this task.

### Task 2: Connect real operations, safe diagnosis and report export

**Files:**
- Modify: `OptiScaler/diagnostics/HostProgress.h`, `FaultEvidenceSites.def`; create `FaultEvidenceReport.h` and `SdkPresentDetails.h`.
- Modify: `OptiScaler/hooks/FG_Hooks.cpp`, `OptiScaler/dlssnr/amd/F5LegacyFlow.cpp`, `PresentExperimental.h`, `OptiScaler/legacy_motion/motion/OpticalFlow_Dx12.cpp`, `TrustMask_Dx12.cpp`.
- Modify: `OptiScaler/dlssnr/backend/LmxxfBackend.cpp`, `DanielNrBackend.cpp`, `OptiScaler/dlssnr/amd/AmdBridge.cpp`, `OptiScaler/framegen/nvngx/DanielRuntime.cpp`, `OptiScaler/Config.cpp`, `OptiScaler/menu/menu_common.cpp`, `OptiScaler/Util.cpp`, `OptiScaler/dlssnr/amd/CrashSnap.cpp` only at the covered boundaries in the spec.
- Modify: `OptiScaler/diagnostics/DiagnosticReportWorker.h`, `DiagnosticReport.h`, `docs/diagnostics/FAULT-EVIDENCE.md` and decoder/site schema for the stable new site bindings.
- Modify: `OptiScaler/diagnostics/NrFrameDiagnostics.h` or the existing typed guide/receipt rejection boundary if needed to record actual non-crashing rejection reasons without altering admission.
- Create: `tests/test_fault_evidence_integration_hf6.py` and fixtures under `tests/fault_evidence/`; modify existing production extraction fixtures only where new dependencies require it; wire the focused runner into CI.

**Interfaces:**
- Consumes: Task 1 typed Begin/End/Observe/Scope, real Correlation/Details and ReadSnapshot, dictionary IDs, decoder/schema.
- Produces: actual operation coverage listed in spec; report attachment `gunlukler/olay-kaydi.json` and conservative text; original raw journal detail `0x53000000 | path | (actualPresent1 << 2) | (sdkTransaction << 3)` where path 1=normal, 2=generic forward, 3=nested and 0=unknown.
- Existing F5Preparation from its reviewed component stays intact; instrumentation records worker-local evidence, never render journal writes.

- [ ] **Step 1: Add failing integration tests** for blocked original Present with an independently advancing worker, actual F5 subcall boundary, copied stale-worker correlation, real HRESULT/WAIT_FAILED distinction, source-matched completion and recorder-disabled behavior. Compile the production boundary bodies; assertions cover real call count, arguments, results, LastError and no fabricated GPU completion.
- [ ] **Step 2: Record RED** under `/workspace/library-files/lemmylevni-r5-hf6-20261129/validation/fault-integration/red` with the focused runner.
- [ ] **Step 3: Bind existing progress and Present paths.** Mirror scopes even without HostProgress attachment, add authenticated bridge binding and stable typed 0x53 detail overload. Record only the actual original branch and real returned HRESULT; no extra COM query/Present and no transport edits.
- [ ] **Step 4: Instrument remaining listed operation boundaries.** Capture real call/result and existing fence/receipt values. Worker keys are copied with scheduled jobs. Record request, demand delivery, preparation, actual dispatch/submission/completion and input/application as distinct facts. Add inner F5 shader/PSO boundaries and actual typed guide/receipt rejection (invalid source/frame/generation versus ordinary Deferred warmup). Preserve legacy Stage103 behavior; new recorder does not call its logger/mutex backend.
- [ ] **Step 5: Add conservative report integration and decoder consistency fixtures.** Snapshot/format on report worker; include availability/loss/build, matching first errors and open operations. Preserve current redaction and attachment limits. Unknown SDK internals and first-chance exception remain unknown/not necessarily terminal.
- [ ] **Step 6: Run GREEN** for integration runner plus affected host-progress, exchange/deadline, CrashSnap, Stage103, guide/history, NR ownership and report tests. Verify immutable runtime source and unchanged ABI/transport files. Report actual cross-module boundaries covered and those not observed.
- [ ] **Step 7: Self-review and commit** the task with the complete actual focused test evidence; no speculative provider-order redesign or quality changes.

### Task 3: Nonblocking local asset checks and HF6 release identity

**Files:**
- Modify: `OptiScaler/dlssnr/backend/NrEngineMenu.h`, `OptiScaler/dlssnr/DlssNr_Menu.cpp`, `OptiScaler/framegen/nvngx/DanielRuntime.h`, `DanielRuntime.cpp`.
- Create: `OptiScaler/dlssnr/backend/NrAssetCheck.h` and focused tests/fixtures `tests/test_nr_asset_check_hf6.py`, `tests/nr_asset_check_hf6.cpp.in`.
- Modify: `tests/nr_engine_menu236.cpp` and directly affected asset/runtime fixture runners, `.github/workflows/birim-testleri.yml`.
- Modify: `OptiScaler/resource.h`, `packaging/v110/test_historical_contracts.py`, `provenance/mochi110-upstream.json`, `docs/diagnostics/FAULT-EVIDENCE.md` for current release identity and durable requirement.

**Interfaces:**
- Produces: `NrAssetCheck` with owned `Inputs`, `Request(Inputs)`, `TryRead(const Inputs&)`, `Invalidate()`; immutable input contains request/selection identity, copied path settings and bootstrap/binding revision, Original and pending migration values. Completion carries both motor results and observed file/model identity.
- Produces: `DanielRuntime::NrAssetInputs`, `NrAssetResult`, `CaptureNrAssetInputs()` (snapshot only), `ProbeNrAssets(const NrAssetInputs&)` (worker I/O, no global publication), `AcceptNrAssetResult(const NrAssetInputs&, const NrAssetResult&)` (accept only current binding/token, nonblocking UI path). Keep existing synchronous `VerifyNrAssets()` usable by non-UI callers with existing validation semantics.
- Consumes: Task 1/2 recorder for actual verify-worker boundaries; pending selection must remain distinct from ObservedSelection.

- [ ] **Step 1: Add RED:** block actual checker I/O while real Draw returns and Off selection proceeds; repeated clicks make one job; late changed-model/path/binding result cannot update menu or global Daniel status. Keep bad SHA/missing sidecar rejection controls.
- [ ] **Step 2: Run and record RED** using `python3 -B tests/test_nr_asset_check_hf6.py --out /workspace/library-files/lemmylevni-r5-hf6-20261129/validation/asset-check/red`.
- [ ] **Step 3: Implement owned asynchronous probe/publication.** Single flight, held module, copied immutable input, no Context/Config/ImGui references, no join. Distinguish unchecked/pending/checked/start-failed. Move existing root/model metadata checks to the same bounded worker gate; keep the one-second observation rate without repeated full hashes. Invalidate stale results before readiness publication. Exercise the native control packet and actual consumer pass count, previously unbound menu root, stable terminal failure under contention, selected payload identity changes, and Off during an actual content digest.
- [ ] **Step 4: Run GREEN** including blocked I/O, cancelled or changed request, stale bootstrap, thread/module failure, exception, closing/reopening panel, invalid model and root, two independent motor results and actual global publication. Run affected existing menu/assets/runtime tests and recorder worker correlation case.
- Exercise protected model settings through profile/reset, Reload, migration and SaveIni. Preserve auto/unset. Run the actual queued model worker with stable settings, a changed Original choice and a changed pass count. Match the first and subsequent native PrepareModel descriptors to their published ready layouts. Verify three unchanged metadata polls preserve the original checked ticket and add no hashes.
- [ ] **Step 5: Set release metadata** to `1.1 base-r5-hf6`, fixed product `1,1,0,6`, upstream file `10,0,0,1`; document immutable HF4 runtime and permanent diagnostic CI contract. Update existing historical/version assertions only for intentional current identity.
- [ ] **Step 6: Self-review and commit.** Report worker lifetime and stale-state evidence. Controller handles combined final review, clean build, full workflow, private checkpoint, memory and necessary test package.
