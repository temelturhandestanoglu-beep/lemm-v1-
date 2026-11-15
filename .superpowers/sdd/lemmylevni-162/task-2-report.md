# Task 2 — depth capture recovery

Status: implemented and native API-boundary checks pass. Windows build and physical GPU validation remain controller/release work.

## Root causes and final behavior

- `failed` was a lifetime-sticky latch, so even a transient allocation/view/command failure prevented capture recovery after any delay or device/geometry change. It is replaced by monotonic `GetTickCount64` admission: 250, 500, 1000, 2000, then 4000 ms capped delays. A successful draw resets the delay to 250 ms. A valid changed device or geometry starts a fresh epoch. Missing views, missing bound depth, invalid source geometry/sample count/format/bind flags, null devices/context, and zero dimensions do not start retries or emit warnings.
- `Used` previously discarded its last-slot evidence after a failed queue Signal, leaving an older fence eligible to release/reuse resources. Failed or missing queue/Signal now quarantines the entire ring behind device-removal-only proof; one such ring blocks new allocation even after geometry/device changes. Failed queue-transition Wait follows the same rule. No timeout establishes completion. Repeated captures/releases do not accumulate additional quarantined rings.
- Capture executes D3D11 work before the caller's later interop operations. An early caller fallback can therefore leave a capture that never reaches `Used`. A separate shared D3D11-write fence now marks every submitted draw. Release requires both write and read completion (or the respective device-removal proof); it retains textures, target views, shaders, deferred context, fence interfaces and shared handles. D3D11 Signal failure also quarantines rather than releasing under an older marker.
- Independent replacement D3D12 queues can otherwise advance one shared read fence out of order. `Used` retains the last queue identity and inserts a GPU queue Wait only when the queue changes, before the new Signal. Same-queue frames add no extra D3D12 wait. The existing three-slot D3D11 read-before-overwrite waits remain intact.
- Deferred retirement uses a deliberately retained raw holder for the callback, matching the existing `GpuRetirement::Batch` shutdown-drop convention. An unprovable lifetime remains retained even if callback dispatch stops. Quarantine is represented by a weak reference so a completed retirement can actually release its resources.
- Public method signatures are unchanged. Controller confirmed the existing `PresentExperimental::PrepareGuides` real-depth signature bit already resets the relevant flow history once on real/fallback changes. No extra context/history reset or caller hook was added.

## TDD and regression evidence

The new runner compiles the complete real `Dx11DepthCrossing` class and real `GpuFence`/`GpuRetirement` implementation; only includes/API boundaries are modeled. No production methods or branches are replaced. Real public Capture, CaptureView, Used, Release and destruction execute against controlled COM/D3D/clock/deferred-release boundaries. The fixture checks returned depth, allocation admission, monotonic timing, ordered queue completion, slot waits, retained COM references, balanced ordinary lifetimes/handles, and bounded pending retirements.

Before implementation, transient retry failed at the expected successful 250 ms capture, and failed Signal, missing queue and capture-without-Used failed because the observed texture had already lost its owner reference. Before the queue ordering addition, the later independent queue incorrectly completed the shared fence and the failed-Wait quarantine assertion failed.

Fresh final focused run:

`python tests/test_depth_crossing_recovery.py`

14/14 cases passed under ASan and UBSan, `-Wall -Wextra -Werror`: transient, backoff, epoch, missing, signal, missing-queue, writes, ring, write-failure, teardown, invalid-epoch, host-input, queue-switch, queue-wait-failure. LeakSanitizer is disabled because this host is traced; ordinary COM/handle/deferred lifetime balances are explicitly checked. The missing-queue case intentionally retains an unprovable lifetime.

Repeatable original-source negative controls:

`python tests/test_depth_crossing_recovery.py --source-root /workspace/scratch/033455ad17cf/v162-base --case CASE`

All five independent original-source controls fail at their intended behavioral assertion: `transient`, `signal`, `missing-queue`, `writes`, `queue-switch`. Logs and machine-readable records: `/workspace/scratch/033455ad17cf/depth-task2-negative/results.json`.

Existing regression commands:

- `python tests/test_fg_sc_recording159.py` — passed recording ring, busy reuse, failed Signal, teardown and error cases.
- `python tests/swapchain_queue_idle_140.py` — passed owner isolation, stale events, timeout/retry and balanced retirement.
- `python tests/test_nr_live_diagnostics.py` — 5 tests passed.
- `python tests/test_bridge_final_release_157.py --out /workspace/scratch/033455ad17cf/depth-task2-final-release-rerun` — all 14 cases passed. Initial execution failed compilation while Task 1's simultaneous source edits introduced `_copyTimeline` / `_sourceReadFenceValues` absent in its fixture. Controller routed that fixture correction to Task 1; rerun passed. Initial diagnostics remain in `/workspace/scratch/033455ad17cf/depth-task2-final-release`.
- Full `.github/workflows/birim-testleri.yml` native suite equivalent — all 18 entries passed: 5 C++ cases and 13 Python drivers. Per-entry logs/results: `/workspace/scratch/033455ad17cf/depth-task2-ci/results.json`.
- `git diff --check` on owned source/test files — clean.

## Scope and limits

Changed production file: `OptiScaler/with_dx12/dx11_depth_crossing.h`. Added `tests/test_depth_crossing_recovery.py` and `tests/depth_crossing_recovery.cpp.in`. No other task's source/fixture was edited.

These are native executable API-boundary tests, not real Direct3D execution, software GPU dispatch, Windows/game/Radeon execution, visual validation or FPS measurements. Added shared-fence allocation and one D3D11 Signal per capture need the real Windows build and driver integration checks. Unconfirmed submission intentionally stops automatic capture allocation until removal proves safety; arbitrary delay or successful older fence never resumes it. This is bounded safety retention, not a claim that a missing submission marker can be recovered without proof. The controller owns whole-release binary rebuilds and physical-device limitations.

## Minor review follow-up — invalid case selection

Read `/workspace/scratch/033455ad17cf/v162-research/DEPTH-REVIEW.md` and reproduced `--case unknown-case` incorrectly returning zero without running tests. Added a selected-case guard in the native fixture: an unknown name now prints its diagnostic and returns 2, which the unchanged Python runner propagates as failure. This keeps the case list in one place and covers direct native invocation as well. No production files changed.

Verification after the change: unknown-case invocation failed with the expected diagnostic and no PASS output; the normal all-cases invocation exited zero with exactly 14 PASS lines under the existing ASan/UBSan configuration. `git diff --check` passed on the fixture/report.
