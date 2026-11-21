# Lemmylevni 2.2 W1 — native D3D12 idle release verification

## Intent and authority

Mustafa asked to continue work after the delivered 2.2.0 candidate.1. The next useful validation is the new NR idle-release boundary on native Windows. This is a test-only follow-up under the existing stabilization authorization. The delivered product and archives stay immutable. This document records the implementer's concrete choices; it does not attribute those choices to the user.

## Source and constraints

- Product commit: `6746634143d6690866a6d5a352a854d1686fe65a`; source tree: `11318b38a2c140f19cbde7fa7dc3504decd0be07`.
- Full source is present in the delivered source archive and local product repository. This commit is absent from the connected private GitHub repository (API 422, checked in this turn).
- CI foundation: private `temelturhandestanoglu-beep/lemm-v1-`, parent `a1760193fdd0c80d23b1f1f554ed9945a9daa723`, tree `71e6a8045a5402e8efebc93197a0e1696bc53bfa`.
- All remote additions live in `ci/nr-idle-22-w1/`, the new workflow, or new documentation. No production-path changes, release, merge, settings change, automation change, or notification to another person.
- Test branch: `ci/lemmylevni-22-native-idle-w1-20261121`. Its dedicated workflow runs on `windows-2025`, with `contents: read` and no persisted checkout credentials.
- Copy full relevant source files byte-for-byte under the CI directory, verify SHA-256 and Git blob IDs against the immutable local commit, and extract production function bodies without renaming identifiers, altering clocks, or shortening the actual `kDrainWaitMs = 2000` timeout. Preserve a source-range/body-hash report.
- Real D3D12 device, WARP adapter, command queues, command lists, resources, copies, fences, queue Wait/Signal, timing and debug-layer messages. These objects must not be mocked.
- The containing host/session scaffolding, neural enqueue/retire interface, Vulkan completion interface, session destructor, DLL/module token, and private model host are explicitly controlled seams. This is not full DLL execution, native Vulkan validation, physical GPU validation, neural image generation, or game acceptance.

## Approaches

1. Repeat R11's compute-to-Present scene. Cheap infrastructure reuse, but it exercises no new 2.2 production body and would not close the NR lifetime gap.
2. Run the complete runtime and private model on physical Windows/RX 9070 XT. Stronger end-to-end acceptance, but no such runner or private host/model is available in this workspace.
3. Extract the exact 2.2 lifetime/submission bodies, execute them against native D3D12 WARP, and mark the external seams. Selected because it materially extends the existing CPU fixtures without claiming the inaccessible end-to-end result.

## Cases and expected behavior

The fixture uses two real queues. The runtime knows Q1; actual host submission escapes to Q2 before a controlled EnqueueHip rejection, so only the production host tracking path supplies Q2 to idle proof. Q2 waits on a native fence gate while native producer/consumer copy lists are queued. A separate fixture guard retains GPU resources until cleanup, including intentionally broken negative variants; the guard is not counted as product lifetime proof.

| Case | Required observation |
| --- | --- |
| `blocked_host_queue` | Q2 is demonstrably pending; exact SubmitOwnLists tracks it; exact IdleTick/release cannot delete the session. After the real 2-second drain bound it reports Queue/Retained, preserves session/module/queue leases, and does not retry or silently release when the test later opens the gate. Readback verifies the actual completed copy. |
| `completed_host_queue` | The same native copy completes before idle proof. Both queues are covered; exact idle proof selects one session deletion and host Released, clears its queue leases/cached status, and preserves correct readback bytes. |
| `producer_escape_throw` | A native producer executes on Q2, then the deferred-consumer callback throws. Exact submission marks idleUntracked. Exact IdleTick retains the session without calling the release export. The queued producer is completed and its bytes verified during safe fixture cleanup. |
| `builder_busy_retry` | A modeled healthy builder is busy while native queue work exists. Exact release returns Builder, the host restores its live session and queue leases. After modeled builder completion and actual native queue completion, a later idle attempt releases once. |

During the blocked proof the control thread must obtain the host record and job mutexes, showing that the real drain wait occurs outside those locks. Observe state under locks or with atomics; no test-side data races. Use literal independent expected reasons/states and byte patterns.

Two separate generated negative variants deliberately omit Q2 host tracking or bypass proof of the non-session queue. They must be rejected by the blocked-queue behavior assertion with a deliberate nonzero exit, not a compile error, crash, unrelated timeout, or fabricated failure marker. Production snapshots and the positive variant remain unchanged.

Builder check: Q1 is present in both the session and host tracking from setup. For each negative variant, record that Q2 is still natively pending and that the tested delete decision has already occurred before rejecting the result. Do not let an earlier queue-count assertion substitute for this observed unsafe decision. The fixture's extra resource guard prevents intentional mutant cleanup from creating a device hang.

## Evidence and acceptance

The native executable emits structured per-case observations and a final summary only after all assertions and debug checks. Every normal case must complete within a runner timeout. Any serious D3D12/debug-layer message fails acceptance. The oracle rejects missing/duplicate cases, wrong source/mode, unexpected state/reason/deletion/lease counts, missing native observations, wrong readback counts, or incomplete summaries. The oracle itself gets deliberately corrupted reports with literal failures.

Record compiler output, source/extraction manifest, generated unit hashes, executable hashes, adapter/OS/compiler identities, exact commands/exit codes, native JSON/logs, and oracle results. Export complete evidence as compressed Base64 with original byte lengths and SHA-256 in Actions logs, because the existing artifact quota can reject ZIP upload. Restore and validate those original bytes locally; do not equate a successful GitHub job with proof if a required log is missing.

Review the harness before remote execution and inspect the final source-bound native result afterward. Save the new test source and evidence in the private repository and a downloadable evidence archive, then append an accurate 2.2 W1 record to project memory. A passing result extends controlled native coverage only; the product remains candidate.1 until physical hardware/game acceptance exists.

## Follow-up: close the two observed coverage gaps

Mustafa's next instruction, “Devam dahada eksiklikleri kapat”, authorizes continuing the incomplete W1 work and improving its concrete remaining gaps. The already reviewed cleanup guard remains intact.

1. Initialize the complete 8-byte readback with a known sentinel before submitting the gated work. The throwing-consumer case must prove the producer's first four bytes arrived and the consumer's last four bytes stayed at that sentinel; a deliberately submitted consumer must fail this observation. Keep the normal full-copy literal unchanged. This is actual copied-byte evidence, not reliance only on `consumerExecuted`.
2. Replace the finite, scheduler-sensitive mutex observation with a bounded handshake at entry to the controlled release wrapper. The worker has already detached the lease and released host locks, but has not entered the production export. The caller tries both host locks and observes the native pending fence, then lets the worker enter the unmodified export. Report `mutexAccessibleAtExportBoundary`, not `mutexAccessibleDuringProof`; document this narrower, deterministic observation. Handshake failure must fail closed with bounded cleanup, without losing the detached lease. The real 2000 ms production drain is unchanged.

Update the independent oracle and its corruptions for these declared observations, and preserve all source-body identities. Both changes belong only to the test fixture. Four positive cases and the two unsafe-delete variants remain required. Native execution still follows integration and review.
