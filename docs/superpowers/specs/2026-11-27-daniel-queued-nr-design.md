# Daniel NR: bounded queued recording

## Scope and evidence

Mustafa reports that XeFG and other paths now work; only Daniel NR intermittently produces output. Baseline is 1.04 rc1, source `fab212075782a749a39608a410ffc29a0f935253`. The current Black Flag PID 3368 host reports 1,922 recorded and completed jobs. Sampled output telemetry cannot establish a success rate or attribute every skipped frame.

`DanielNrBackend::RecordOwned` rejects another frame while the previous recording is retained through its GPU fence. This serializes CPU recording against GPU completion even for an already submitted job on the same queue. The existing `busy` regression explicitly expects that rejection. The three-slot pre-SR submission pool can support more than one queued job.

## Implementation choice

This is an implementation decision under the user's existing instruction to continue fixing Daniel, not a new user-approved design claim. No additional approval is needed for isolated source changes and tests.

Considered: (1) a finite CPU fence wait at the current gate; rejected because the callback holds the global submission mutex and could block a cross-queue dependency's CPU submission; (2) only diagnostics; useful but leaves the proven serial gate intact; (3) a bounded per-job workspace pool, selected.

Maintain one unsubmitted active record and at most three live jobs. Each slot owns its output, staging, color-conversion descriptors/output, Fast descriptors/intermediates, input references, actual host-substituted source reference, command list, and receipt. One context and canonical queue remain shared. A successful covering queue signal closes the active recording, allowing another free slot to record without a CPU wait. Completed slots are reusable only after their own producer-plus-effects covering fence. Signal failure or device removal retains all uncertain work.

The carrier adds an exact context/cookie/list checked AddRef export for its actual recorded copy source. The backend acquires this reference before publishing a valid recording. A missing or rejected ownership operation requires discard; the old ABI is not silently used for pipelining.

All context/model/layout/depth/device/queue ownership changes require all live slots to drain, including direct `RecordOwned` calls that bypass asynchronous preparation. Discard cannot destroy a context used by earlier submitted slots. LastReceipt remains per-call and can only acquire completion from its own cookie.

Up to three complete workspaces are prepared in the background, matching `ReservationRing::count == 3`. If an extra workspace fails allocation, retain the fully prepared prefix (one or two slots) at exactly the requested quality and admit only that capacity; a failed partial slot is never usable. The inactive cache stores a whole drained bank. Memory accounting includes conversion outputs and all selected Fast resources. Allocation failure never lowers quality, model, resolution, passes, or Fast strength. No per-frame resource allocation is introduced on the prepared path.

When Daniel FG is ready, retain the previous conservative one-job admission; the shared NR/FG ordering layer stays unchanged. XeFG is a different provider and does not imply Daniel FG readiness. No shared submission ordering or XeFG/Mochi/ANR behavior changes.

## Diagnostics and limits

Rate-limited Daniel-only fallback details must distinguish unsubmitted recording, full slot pool, conservative Daniel FG ordering, context transition, host passthrough, and actual recording failure. Public copy/source-substitution receipts are not neural inference or display measurements.

The pinned closed host's internal descriptor buffering is not present in this source tree. Public FFX dispatch records work to the caller's list, but controlled CPU/GPU fixtures cannot prove the private host's internal multi-frame behavior in Black Flag. A packaged result is a test candidate until real game evidence confirms continuity; no physical success claim is permitted.

## Verification contracts

- RED on real baseline RecordOwned: record/submit A, hold GPU completion, record B must return current B output; baseline rejects it.
- Three distinct jobs can be queued; a fourth cannot overwrite live work. Fence progression frees exactly covered jobs.
- Unsubmitted/escaped/failed-signal jobs remain protected. Device removal is never completion.
- Different slots retain independent conversion/Fast descriptors and actual host copy sources through covering fences.
- Old completion cannot mutate a newer receipt or authorize an old frame as a new one.
- Resize, model epoch, depth convention, queue, owner and shutdown transitions drain all jobs.
- Failed dispatch/discard with prior work retains the old context until drained.
- Daniel FG ready preserves one-flight behavior; working other providers remain outside the patch.
- Targeted production-boundary tests, existing required CPU/shader/build/package gates, then independent final review.
