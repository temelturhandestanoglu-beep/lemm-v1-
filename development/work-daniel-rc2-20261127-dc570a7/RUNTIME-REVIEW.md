# Daniel NR rc2 runtime review

Compared the working tree against fab212075782a749a39608a410ffc29a0f935253 and the November 27 design and plan. Source inspection only. Verdict: request changes for preparation under memory pressure before freezing the candidate.

1. High — OptiScaler/dlssnr/backend/DanielNrBackend.cpp:255. When workspace 1 fits at the exact requested quality but workspace 2 or 3 cannot allocate, no workspace is published. The worker retries the entire context and bank after 500 ms (lines 257, 264–265). Relative to rc1 a device that can run Daniel can indefinitely get zero output; even the explicitly single-flight FG path requires all three allocations. Keep the fixed array but publish the count of fully prepared slots; never select incomplete slots. Clean up the partial slot. Only a failure of the first slot should prevent all output. Test output, Fast and throwing conversion allocation failures on later slots, full-quality admission, capacity, fence reuse and unchanged retry behavior for first-slot failure.
2. Medium — OptiScaler/dlssnr/amd/AmdBridge.cpp:644. Production submit returns on every non-ready preparation result before the new logging at line 658. The normal asynchronous generation-drain branch at DanielNrBackend.cpp:490 therefore cannot emit the promised transition reason; the event retains its generic SubmissionUnavailable. Report the actual prepare reason with bounded frequency at that boundary, without consulting an old recording receipt. Exercise generation change during a live submission through the real pre-SR orchestration.

No additional blocking defect identified in individual input/output ownership, correctly checked AddRef acquisition, producer-plus-effects submission on the same queue, fenced slot reuse, discard and failed-signal quarantine. Cache counts texture allocations for conversion, staging, outputs and Fast across all slots. The total is texture allocation accounting; it does not establish the total memory cost of descriptor heaps, pipelines or the private host.

Declined to judge actual output continuity, neural image quality and private host descriptor reuse: no driver/game trace for this candidate was taken by this review. Declined to certify packaging, native build, or full suite: assigned separately. No repository changes or tests executed.

## Final targeted re-review — both findings resolved

Final runtime verdict: approve the rc2 runtime candidate for freeze. This supersedes the initial request-changes verdict above. The parent identified dc570a7bb55138bd14921f36020459655535a40c as the frozen revision.

1. Resolved. Worker and synchronous preparation retain the fully prepared prefix, release the incomplete suffix and preserve the requested conversion and Fast configuration. Restoring a cached bank revalidates the slots and recomputes capacity. RecordOwned only selects a slot within that capacity. I reran the existing green worker binary with partial-fit and partial-convert. Both exited 0, reporting that the completed first workspace retained full selected quality and was reusable. The first attempt could not initialize LeakSanitizer under ptrace. Both successful reruns used ASAN_OPTIONS=detect_leaks=0, so they provide no leak-detection evidence.
2. Resolved. AmdBridge.cpp:644–655 reports the preparation outcome and runtime status at the early pre-SR return. An outstanding generation drain now has a specific status. The parent subsequently separated mutex contention wording from background preparation wording before freezing.

PresentExperimental.h:1864 records the Daniel producer on the same command list as the final composition, which closes at line 2060. Successful ExecuteOwned at line 2120 precedes the backend Submitted signal at line 2138, so the fence covers the recorded consumers as well as the producer.

No additional blocking runtime issue identified. The targeted review did not measure Black Flag output continuity or private host descriptor behavior, and did not inspect the clean build or certify packaging.
