# HF7: Daniel ownership, preparation evidence and Present locks

## Authorization and evidence

Mustafa explicitly approved the four corrections from the HF6 LMVD report on 2026-11-29 and asked to use the available plugins. The requested scope is implementation, verification and a usable update, not another design approval. Routine implementation choices below are engineering decisions, not additional user requirements.

Base: ea9e2765b67b3584f14ed05082933807b79ac88b, tree 609ff4a1b1f004b40933eddf85b3234f5c34fcb3. The two supplied HF6 captures are the historical read-compatibility evidence. PID4716 has DanielFileReplace/Boolean=0/auxiliaryError=5. PID5060 has a failed Daniel preparation scope then open normal/nested SDK Present spans at frame520. Their inner SDK cause is not established.

## Binding constraints

- Preserve selected model, quality, resolution, passes, Fast settings, FG providers, and the 200 ms bridge hard budget.
- Preserve existing LMVD v1 layout (152080 bytes), site IDs 1–107, immutable first retained error per exact known key, loss counters, and conservative bridge authentication. Append site IDs only and resynchronize the dictionary.
- Do not alter old capture bytes, reinterpret old Failed records as Deferred, claim physical GPU/game execution from CPU doubles, or claim the HF6 Present1 root cause is proven.
- No vendor binary patch, extra model copy, broad mutex removal, or unconditional UNAVAILABLE suppression.
- Preserve canonical verified host/runtime/model/carrier paths. Mutable configuration must be private to one host process lifetime.
- New tests execute production functions or extracted production boundaries; use doubles only for unavailable Windows/GPU/vendor boundaries.
- Main product and user-facing diagnostic prose remain Turkish.

## Design decisions and alternatives

### 1. Private mutable Daniel binding

The host ABI already separates storeDirectory, runtimeDirectory, dataDirectory, iniPath and logPath. Project mutable store/config/log paths to `DanielMFG/sessions/<PID>-<birth>/` once during bootstrap before publishing state.binding. Use real process creation FILETIME, not PID alone; missing identity fails closed. Keep names `store/settings.ini`, `neuralhub.ini`, `daniel-mfg.log` and all verified immutable asset roots. ApplyNrSettings continues using the same binding. Check every newly introduced owned ancestor against links/reparse points on bootstrap and live writes. Do not remove another process's directory.

Serializing writes to the old shared file was rejected: it still lets one host change another host's settings. Copying DLLs/models was rejected because the public ABI supports separate mutable roots. File evidence must carry a stable target role and path fingerprint, with exact Win32 codes; normal logs identify the chosen session and targets.

### 2. Truthful Daniel preparation boundaries

Retain current workspace/context lifetime and admission semantics. Record separate preparation stages for retirement, carrier readiness, context readiness, output/staging allocation, conversion, Fast resources and exceptions. Include slot/role where meaningful. Preserve actual HRESULT/FFX values through existing wrappers, distinguish an absent carrier/invalid context from a successfully created context, and never equate successful settings-file publication with ready workspaces. Optional extra workspace failure must not discard a fully ready first workspace. The aggregate Worker result remains honest and no ready marker is emitted after a failed preparation.

### 3. Present lock safety and visibility

Keep the owner mutex held across external Present until current post-Present completion/fence obligations finish. The actual code has a same-thread reentry hazard when the current thread holds a different operation label before the blocking Present acquisition. Reject that admission before frame mutation with the established WAS_STILL_DRAWING outcome; preserve normal nested SDK Present1 forwarding and valid label2 ownership. Prove this with actual production entry functions and the real OwnedMutex, including the default mutex-enabled Dx11wDx12 route. Add a live lock-held scope for every ownership acquired by FGPresent, correlated by mutex object and thread, so a blocked acquisition can be distinguished from an owner waiting inside external Present. Keep scopes and actual unlock aligned on all return/unwind paths.

Early unlock was rejected: GenerationAccess only excludes selected mutations, and modernEndPresent/consumer-fence obligations still use the owner. No claim of observed cross-thread deadlock is made.

### 4. Retention without rewriting the wire format

Mochi prepareModel returns UNAVAILABLE for both genuine errors and asynchronous preparation. Only classify diagnostic outcome Deferred when that very call returns UNAVAILABLE and the same worker thread's immediately retrieved GetLastError exactly matches a known asynchronous pending message emitted by the pinned runtime. Fail closed on unknown/empty/truncated/unavailable error text, failed error retrieval, other return codes and real allocation/format failures. Preserve raw result and all actual retry/admission behavior. Runtime error storage is thread_local and the supported prepare path calls Fail before returning, making this immediate check meaningful. Do not parse a later status/UI string.

Keep v1 first-error semantics and truthful saturation. The replay must prove more than 16 known pending probes do not displace a subsequent real Daniel error. This is not an unlimited guarantee after 16 unrelated real failures. A v2 class pool is unnecessary for the requested observed defect and would increase compatibility risk.

The Python decoder and native report should show auxiliary Win32 values, target/stage details, and retained errors found outside the first-error pool without duplicating copied scope endings or implying an HRESULT for domain None. Old captures still decode with the same underlying facts.

## Acceptance

Baseline existing recorder, integration and Daniel runtime suites are green. Each correction gets an observed failing regression followed by production changes and green targeted tests. Final acceptance includes the committed CPU workflow once, clean cross-build with exact-source metadata, independent branch review and a checksummed update/archive. Windows/GPU/vendor/game execution is reported separately and never invented.
