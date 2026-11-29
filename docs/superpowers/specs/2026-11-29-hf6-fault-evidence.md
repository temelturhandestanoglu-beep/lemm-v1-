# HF6 reusable fault evidence

## User requirement and bounded promise

Mustafa requires a permanent diagnostic mechanism in the next patch and future releases. It must locate the failed or unfinished operation more precisely, correlate configuration changes with preparation and real output, retain evidence after helper termination, and distinguish observed facts from possible causes. It cannot guarantee the root cause of every fault inside a driver or closed SDK. A slow scope is not proof of deadlock, GPU execution time or a bad module. This contract is a release requirement, not a temporary debug experiment.

HF5 already has a single-render-owner 320-byte journal, Stage103 timing, runtime completion receipts, filtered CrashSnap and optional DRED. Their evidence must be reused without changing frame/SDK admission. A last-scope journal cannot retain multiple concurrent workers; async text logs may lose terminal records. HF6 adds a bounded memory-mapped evidence recorder and a versioned decoder. The F5 background preparation component is separate and must be preserved.

## Global constraints

- Preserve the 320-byte version-1 HostProgress ABI, existing detail IDs, public DLL exports, host deadlines, transport/ACK behavior and real Present call count/arguments/results.
- Keep HF5 snapshot completion, GPU retirement proofs, Frame Reuse settings, profiles, model selection and image quality unchanged except the separately specified F5 preparation and asynchronous local asset check.
- Keep Mochizuki runtime bytes unchanged: SHA256 `2126769905d75623e48ff7f77bae0f5c59c64743bd4aec021486855fe6e88154`. Record actual host-side runtime calls and existing runtime receipts; do not claim new instrumentation inside its binary.
- Recorder producers do no file I/O, logging/formatting, heap allocation, loader lookup, explicit flush, waiting mutex, thread join, new GPU query or extended timeout. All scans/CAS/read attempts have fixed limits.
- Diagnostic failure must disable or drop observation without changing the original operation. Preserve LastError, return/reference/exception behavior and call each wrapped operation exactly once.
- No network upload, hidden model/quality fallback, broad SEH catch, process suspension, forced hang dump or swallowing of application exceptions.
- Open operations remain separately retained until End; history churn on another thread cannot evict them. Dropped, overwritten, inconsistent, incomplete and unavailable evidence is explicit.
- Every diagnostic conclusion distinguishes direct native error, unfinished call, correlated bridge termination and unknown internal cause. Never equate memory allocation failure, device loss or model failure with a timeout without the corresponding result.
- Use the existing isolated HF6 branch; one final independent whole-branch review, one full workflow and one clean core build follow component task reviews.

## Architecture and file format

`FaultEvidenceState.h` owns a portable fixed-width wire protocol and bounded recorder; `FaultEvidence.h/.cpp` owns a nonthrowing production facade and native mapping. `FaultEvidenceSites.def` is the append-only site dictionary. Site records name the component, relative source path and operation/function; actual source line may be stored as an additional numeric field. A matching source revision and dictionary version must travel with the capture and decoder.

Use format version 1, exactly 64 live-operation slots, 256 sparse recent-event slots and 16 first-failure slots. Total mapping must not exceed 1 MiB. Document exact sizes/offsets and assert them in C++ and the decoder. Only fixed-width, always-lock-free 32-bit atomic wire words cross the storage boundary; split 64-bit values explicitly. Payload words must themselves be atomic for concurrent readers. Each slot publishes only after all its fields are complete, using two banks or an equivalent bounded committed-slot protocol. Readers retry at most three times. An interrupted update must preserve the previous committed record or be reported incomplete; mixed fields are forbidden. Counter/token exhaustion must fail closed with a loss indication rather than silently reusing an old identity. Include a checksum for immutable header and each committed record to detect accidental corruption; it is not authentication or proof against deliberate modification.

The immutable header contains magic, format/dictionary versions, total size/endian marker, architecture, PID and process creation time, per-process capture identity, QPC frequency and an observed QPC/UTC anchor, product/build text and actual source revision (or explicit unknown). Header publication follows complete initialization. A capture cannot be merged with a different process birth, bridge session or build just because its timestamp or PID resembles it.

A live record carries invocation and parent invocation, entered/returned QPC, thread, site, evidence class, outcome, native result domain/value and validity flags. Correlation carries bridge session/generation/frame, render/present, viewport, request generation, owner epoch, source identity/generation and job identity when actually known. Details carry a process-local object/queue/fence/lock tag, expected and observed values, auxiliary error and phase/role/detail fields. Unknown fields are flagged, not fabricated. An opaque pointer tag alone never joins different processes, owners or generations.

Sparse history stores explicit transitions, errors, actual submission/completion milestones and observed long returns; ordinary micro-scope success does not flood it. A retained completed slot or explicit milestone supplies the last observed successful operation. Failure slots retain the first failure for the full known correlation; later success/Deferred must not relabel it. When retention is exhausted, account for loss and qualify claims of “first”. A process-wide oldest error must not be attributed to an unrelated new request.

History/failure pools are multiwriter: each slot admits one writer by bounded CAS and validates the full ticket before publication. A delayed writer cannot overwrite a newer reuse. Stale/duplicate End validates its complete invocation before any payload change. Unknown identity fields are not wildcards. Describe ordering as the first retained observation for that exact key when a stronger causal/temporal first cannot be established. A raw copy of a live file is not an atomic global snapshot; the CLI must label this uncertainty unless it obtains a validated live mapped read or a terminated capture.

## Public facade contract

Namespace: `Lemmylevni::Diagnostics::FaultEvidence`. Define these names in the portable facade; keep platform code out of existing CPU-only consumers.

```cpp
enum class EvidenceClass : uint32_t { ApplicationWork, FileIo, CpuLock, CpuWait, GpuFence, QueueSubmission, ExternalSdk, Present, Ipc };
enum class Outcome : uint32_t { Running, Returned, Failed, Deferred, Cancelled, Unwound, NoResult };
enum class ResultDomain : uint32_t { None, HResult, Win32, Win32Wait, Ffx, XeFG, Ngx, ExceptionCode, Boolean, Vulkan, Lmxxf };
struct Correlation; // named fixed-width fields and validity bits described above
struct Details;     // named fixed-width fields described above
struct Span;        // slot + unique invocation token; invalid is a no-op
enum class SiteId : uint32_t; // from append-only dictionary
enum class EventKind : uint32_t; // request, queued, started, prepared, submitted, completed, cancelled, failure, input, bridge binding
Span Begin(SiteId, EvidenceClass, const Correlation& = {}, const Details& = {}) noexcept;
void End(Span, Outcome, ResultDomain = ResultDomain::None, uint64_t raw = 0,
         const Details* finalDetails = nullptr) noexcept;
void Observe(SiteId, EventKind, const Correlation&, const Details&,
             Outcome = Outcome::Returned, ResultDomain = ResultDomain::None, uint64_t raw = 0) noexcept;
class Scope; // Begin/End RAII; Finish(outcome,domain,raw,finalDetails), Returned(domain,raw,success,finalDetails)
void InitializeNative() noexcept; // existing loader-lock-free init thread only
void Stop() noexcept;             // stop admission; never join/unmap a borrowed view
void BindBridge(uint64_t session, uint32_t parentPid) noexcept;
struct Snapshot;
bool ReadSnapshot(Snapshot&) noexcept; // bounded; report worker supplies large storage on heap
```

Scope destruction without an explicit native result is NoResult or Unwound, never an invented success. Explicit result predicates belong to the real API call site: nonzero HRESULT is not always failure; WAIT_TIMEOUT is not device loss; BOOL false may be an ordinary deferred result. WAIT_FAILED's immediately observed LastError is separate from the wait return value. End copies optional finalDetails into the same invocation, merging only explicitly valid fields so an omitted final value does not erase expected/entry observations. Worker correlation is copied at scheduling; it must not read the later render frame as its own.

The implementer may use a small installed adapter for the guarded native backend so existing CPU-only header consumers remain linkable/no-op before initialization. Tests must exercise the same recorder and publication code. Do not introduce a global waiting mutex or re-use Stage103 NativeEmit as the hot-path backend.

HostProgress.h also compiles into standalone x64 host and x86 bridge binaries. Its recorder facade must remain linkable and disabled in those targets without FaultEvidence.cpp. Verify those independent targets/fixtures; do not make a core-only patch silently depend on replacing their binaries.

## Native lifetime and preservation

Initialize once in the existing `getGpuInfo` thread before its Mochi route initialization, outside DllMain/loader lock. Other startup workers can already run concurrently; pre-init observations remain no-op and early coverage is explicitly unknown. BindBridge arriving before initialization must retain its authenticated binding in bounded process-local storage or be reapplied after initialization; add no startup wait. Use a create-new file under the core directory's `Tani` folder; bounded fallback to a dedicated directory under TEMP if unavailable. Log the chosen path/status only from initialization or report worker. Filename includes PID and process creation identity and uses `.lmvd`. Never truncate another capture. Create a fixed file-backed mapping, initialize/pre-touch and publish the ready pointer last. No new persistent initialization thread: the x64 host otherwise waits for unknown core startup workers. Keep CrashSnap independent.

Mapping access uses a small C-like SEH leaf. Handle only EXCEPTION_IN_PAGE_ERROR with enough exception parameters and an address inside this mapping. Disable recording via process-local state without touching the faulty mapping again; do not unmap while another producer may hold it. A fault outside the mapping continues normally. Stop only disables admission and leaves process-owned handles/view for kernel cleanup if necessary. One mapping per process bounds this retention. OS scheduling/page-fault latency and power-loss durability are not guaranteed. File-backed publication is intended to survive process-only TerminateProcess without requiring a shutdown callback; actual Windows acceptance must be labelled separately from CPU emulation.

Stop is monotonic even when called before or during initialization: a late ready publication must not reopen recording. No DllMain/startup wait is permitted to establish this order.

Initialization/report maintenance retains at most 16 definitely terminated, valid, own-format captures per directory plus currently live or unclassifiable captures. Bound the scan, skip reparse points/unrecognized files and do not delete a PID-reused/live/access-denied process capture. Run no cleanup on frame threads. A failure to enforce disk retention is reported rather than deleting uncertain files.

## Production coverage in this release

- Existing HostProgress scopes and guide details mirror into the recorder even in direct x64 execution where no bridge journal is attached. Authenticated attach binds real bridge identity without changing the v1 mapping.
- Original normal, generic-forward and nested Present/Present1 calls record the actual branch/API/SDK-vs-physical role and returned HRESULT. Add stable `0x53` raw detail codes to the existing journal word so the unchanged x86 reader distinguishes the forwarding path.
- F5 worker plus actual Init subcalls (optical flow, trust, shader compilation, root signature, pipeline, heaps/readbacks) record begin/result without touching the single-render-owner journal from a worker. Include shader/PSO boundaries inside OpticalFlow/Trust where the outer Init would still be ambiguous.
- Existing Mochi prepare/model/dispatch/info/retire and submitted/completed receipt boundaries carry copied job/session/model/setting generations where already available. Runtime internals not observed by those boundaries remain unknown.
- Daniel asset validation, demand write/ack, preparation worker, public context/dispatch, actual submission and retirement carry request/owner/epoch identities. Preserve current provider ordering for now; speculative prewarm redesign is not part of this diagnostic task.
- Config NR request, existing Insert/menu toggle observation and applied overlay state are separate events. No new key polling or altered focus/capture semantics.
- Existing CPU lock, frame/guide fence wait, queue signal and device removal observations use only values already read by production. Do not add blocking probes or count recorded work as submitted/completed work.
- Existing typed guide/NR receipt rejection reasons also cover non-crashing failures: wrong source/frame/generation, unavailable inputs and stale or unsubmitted output. Observe the real rejection decision and available expected/observed identity; ordinary warmup/pending is Deferred, not a fabricated error. Sample repeated identical rejection states sparsely while preserving loss/coverage counters. Do not infer image correctness from a successful API return.
- Existing filtered CrashSnap records the exception observation and dump outcome. A first-chance exception is not automatically a crash; no new forced dump is added for a timeout.

## Decoder, report and future release gate

`tools/read-fault-evidence.py CAPTURE [--bridge-log LOG] --out DIRECTORY` uses only Python's standard library. It emits Turkish `SONUC.txt` and structured `Rapor.json` with format/build, coverage/loss, open operations, first observed matching errors, last observed completed milestones, and separately verified bridge outcome. Bridge matching requires available full session/PID/generation/frame identity; time-only matching is forbidden. A timeout without internal return remains “SDK iç nedeni bilinmiyor”. Corrupt/unsupported/truncated data is rejected or explicitly incomplete, never silently promoted to valid evidence. The decoder is usable without running the game again.

The existing on-demand diagnostic report worker adds a bounded/redacted current recorder snapshot and conservative summary under an explicit attachment allowlist entry. Snapshot formatting/reading is not on the frame thread. Include recorder availability and capture location for retrieval if the menu can no longer open. Raw minidumps retain the existing separate explicit handling; no automatic upload.

Create `docs/diagnostics/FAULT-EVIDENCE.md` documenting schema, stable site additions, producer API usage, result predicates, inference limits and mandatory compatibility/fault-injection tests. Future releases keep the decoder's old-version behavior and never reuse site IDs. Gate the current format by round-trip/corruption/concurrency tests wired into CI. Release identity is `1.1 base-r5-hf6`, product fixed version `1,1,0,6`; upstream file version remains `10,0,0,1`.

## Asynchronous local asset verification

The explicit menu button currently hashes files synchronously. Replace it with one module-retained owned worker carrying immutable selection/path/binding inputs. UI shows unchecked/pending/checked/start-failed and never accepts a stale result. Off stays available when the schema allows it. Probe Daniel assets separately from publishing nrAvailable/NrStatus so a stale worker cannot overwrite current bootstrap/status. Keep existing validation of host, models, carrier and sidecars. Model/path/migration/binding changes invalidate; existing one-second metadata observation stays off the render thread and does not rehash files each second. No raw UI/Config pointer, worker ImGui call, future destructor wait or per-click thread flood. Instrument the actual worker with the new evidence API.

Bootstrap, request invalidation and accepted result publication require one linearized identity-tagged state, not check-then-write to unrelated global bool/status fields. IsNrAvailable and RuntimeStatusMenu must use that same current-state validity. Test a new binding/request arriving after the old worker's validity check but before its attempted publication. A changed before/after file identity invalidates the probe; a successful disk check describes its observed instant, not perpetual file immutability.

Model settings use an owned snapshot across INI reload, named-profile commit, reset, runtime migration and background save. Saving retains the optional configuration value. A queued model preparation sends its captured flags and pass count to the runtime and publishes the same layout as ready. Fence the production worker after queueing and compare its actual ABI descriptor and ready layout for unchanged settings, an Original change, and a pass-count change. Each subsequent request must use its current layout. The worker owns the compatibility control overrides applied to session defaults. Both SetControls and PrepareModel consume the captured pass settings. A rejected required control packet leaves the model unprepared. The first valid module/data roots remain fixed. Menu consumers observe an unresolved root without probing the filesystem. File observations cover the receipt and each selected executable, weight and shader used by the verifier. A terminal host failure retains its own status during file checks.

## Validation boundaries

Test actual production code for blocked operation A while B churns history, nested/unwound scopes, slot exhaustion, old-token/epoch rejection, writer overlap, partial publication, sequence exhaustion, native error domains and LastError. Exercise real mapped-file child termination in a supported test host, and preserve a Windows-specific harness for the target termination behavior; do not call Linux/stub results physical Windows evidence. Test access denial/disk/startup failure and mapping-specific exception filtering. Test contradictory/corrupt/mixed-session inputs and old schema/unknown site decoding. Integration tests must verify exact call counts and actual results at wrapped boundaries, correct fresh worker correlations, known fence proofs and expected unavailable states. Existing host timeout/ACK, CrashSnap, Stage103, guide, NR ownership and report tests remain required.

Include an invalid-receipt case that reports its real typed rejection while a valid warmup/pending control remains Deferred. No observed rejection changes admission or recovery policy.

Primary platform references: https://learn.microsoft.com/windows/win32/memory/reading-and-writing-from-a-file-view ; https://learn.microsoft.com/en-us/windows/win32/memory/closing-a-file-mapping-object ; https://learn.microsoft.com/windows/win32/api/minidumpapiset/nf-minidumpapiset-minidumpwritedump .
