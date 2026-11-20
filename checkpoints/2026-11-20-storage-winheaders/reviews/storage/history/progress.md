# SDD ledger — plan: .superpowers/sdd/storage-roots-20261120/plan.md

Base: a7629f2a347b798b859a03c217f78bda9efd4131, branch stabilization/storage-roots-20.

Pre-flight: Task 1 consumes Task 2 VerifyMochi(moduleRoot,dataRoot,selection,verify); signatures agree. Parent approved exact files and compatibility before production edits.

Ruling: Parent owns commits, broad gates and persistent checkpoints; this agent keeps source uncommitted and evidence under the explicitly selected ignored workspace. Parallel ownership of the two trust files is authorized by parent and higher-level delegation instructions.

Task 1 in progress: roots-red compiled actual production bodies successfully; copied layout 3 pass/5 fail, normal/x86/both/no-data pass. Unsafe candidates, absent binding feature, frozen timing and second binding fail as expected. Legacy Create passes. Full raw logs and source bindings in roots-red.

Task 2 implementer reports complete: assets-red compile0/run-6 at correct split-root acceptance, then same fixture assets-green compile0/run0. All previous assertions retained. Pending independent integration review.

Ruling: Existing host/profile harness uses one process-wide module root with data reset between groups. Do not substitute a mutable fake root resolver to bypass production caching.

Task 1 host-request RED pending under host-request-red; no host negotiation implementation yet.

Task 1 update: host-request RED compiled/run failed as expected, then roots-green all 15 scenarios passed and profile-green retained 111/111 host/profile assertions plus asset suite. Parent requested two bounded compatibility checks before freeze.

Ruling: Parent explicitly retains known module/EXE roots through Steam-library junction parents. Remove new blanket parent/root reparse rejection; retain owned data/model/receipt/DLL entry protections. compat-red reproduced the unintended parent-link rejection and trailing-separator inequality before the correction.

Ruling: Runtime DataDirectory keeps its existing cached return path to avoid repeated module-path queries/large buffer allocations per frame. Binding freezes the same root before this cache is populated; a conflicting later bind remains rejected.

Task 1 and Task 2 complete in the candidate source, not released. Parent-junction compatibility and trailing separators passed compat-green.

Independent review: storage_roots_review found drive-root/long-path, replaced-data/marker cleanup, missing retry backoff and menu-result lifetime issues. Root added initial-invalid recovery and LogLine revalidation requirements. A single targeted correction pass produced review-red2 (compile0, all six scenarios expected-fail, 17 failing assertions), then review-green (all six pass). The failed declaration-order compile in review-red is fixture development only.

Ruling: A failed resolver result is not a committed root. Binding::Read caches only a valid selection; host returns a synchronized value snapshot. Successful initial selection remains process lifetime, even if data later disappears or a second directory appears. Invalid owned directories block operations without retargeting; same-root repair recovers.

Ruling: Both host module and process EXE queries use the bounded Mochi-specific growth helper. ParentDirectory preserves the root separator, and stored paths normalize ordinary trailing separators. Global Util and AmdBridge remain unchanged; full-product longpath support is not claimed.

Ruling: DataDirectory keeps its process-lifetime root snapshot but checks current usability for each access. LogLine always calls it before writing. BuildMarker cleanup checks again and never throws from its destructor. These are deterministic between-call replacement checks, not a new handle-based concurrency/TOCTOU guarantee. Existing file/model pin mechanisms are unchanged.

Ruling: Admission failures enter the existing 2s-to-60s retry policy before diagnostic COM queries. ACO fallback still removes only its own flag. Menu failure results remain visible and root repair is polled on the existing one-second budget; explicit manual checks refresh immediately.

Final focused verification: final-storage-green compile0, 23/23 scenarios, 119/119 assertions; final-profile-green host compile/run0, 111/111 assertions; asset compile/run0. All source hashes match current files, and git diff --check returned0. No Windows/product/GPU execution. SOURCE-FREEZE.json binds all18 changed source/test/workflow files.

Frozen handoff: parent owns final independent closure, commit, twelve-step CPU/full PE/package gates, native Windows probe, and persistence. Implementer will not change source after this manifest.

Final closure follow-up (parent authorized): independent reviewer withheld approval because EnsureRuntime loaded a supplied mismatched/relative path before EnsureSession checked it. The old SOURCE-FREEZE and approved=false review are preserved byte-for-byte under *-before-loader-fix names and LOADER-HISTORICAL-BINDINGS.json.

The only further production edit adds the actual host root admission to EnsureRuntime before LoadLibrary, export calls and cached-runtime return. Absolute/usable/equivalent module root is required. Rejection enters existing SessionStartFailed backoff; loaded-module identity comparison remains. Global Util/AmdBridge and the shared header are unchanged.

The unchanged independent probe (efe7f13ec4bb935283a6c99115d47d09c07c090d6c09217d60195843a5f674e0) passed all four cases in loader-closure-green. New permanent test test_mochizuki_storage_loader20.py passed the same four cases and exercised actual EnsureSession/SessionStartFailed retry timing. It is the second command in the existing storage workflow step.

Mismatched and relative roots produce zero loader/export calls. Valid root loads and invokes each expected export. An unexpected loaded path is unloaded before any export lookup. Raw logs, generated units, compile commands, source/header include graph hashes and counters are recorded in final-loader-green.

The previous 23-case and 111-assertion generated C++ inputs were regenerated read-only and remain byte-identical; their old whole-file Backend.cpp hash is explicitly historical. Full suites were not repeated. The new loader test binds the changed production body. Parent runs all full gates after final closure. SOURCE-FREEZE schema2 binds every currently changed file; no commit.
