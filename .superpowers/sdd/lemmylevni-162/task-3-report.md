# Task 3 — bridge scheduling and healthy-NR recovery

Implementation commit: `a5ee1f8` (follow-up report/test-whitespace commit follows). Worktree `/workspace/scratch/033455ad17cf/work-162`; negative-control source `/workspace/scratch/033455ad17cf/v162-base`, exact delivered 1.6.1 baseline. Scope was extended by the controller to the x86 wire, host and all three proxy consumers after transport tracing proved that a normal failure ACK destroyed the healthy host.

## Root causes and behavior

- `_currentFakeIndex` previously selected both allocator and image resource. A busy preferred allocator blocked despite another completed slot. Selection now scans valid allocator/list pairs for a completed slot, and waits only once for the oldest valid positive target when none is ready. Source remains `sourceSlot = _currentFakeIndex`; all resource/state accesses use that slot, command objects use the selected allocator slot.
- Independent `_sourceReadFenceValues` are recorded for each submitted D3D12 read. D3D11 checks this source lifetime before overwriting the shared texture. Rotating an allocator never permits overwriting a busy source.
- Source and allocator waits share one **5 ms CPU event-wait allowance per Present**. The granted wait is explicitly charged in addition to elapsed-time checking. This prevents coarse or repeated `GetTickCount64` values from accidentally permitting two full waits. This allowance is not a GPU duration, frame-time prediction or throughput claim. Existing 5000 ms teardown/resize proofs remain independent.
- Empty/mismatched allocator vectors, missing command objects, out-of-range source fields, reserved fence serials, and removed-device `UINT64_MAX` cannot grant reset/reuse. Initialized source arrays cannot be resized in place and lose tracked live pointers; buffer count changes must use the existing resize/idle path.
- `ExecuteCommandLists` followed by failed `Signal` poisons the timeline after recording both the allocator and source target. Incidental high fence values do not clear poison. A bounded recovery attempt may enqueue a **new marker on the same copy queue**; only observation of that successfully signalled marker clears poison. Source writes and further copy submissions remain blocked meanwhile. Final release retains an unproved wrapper; true device removal remains a separate safe-retirement fact, never “completed GPU work.” The defensive COM retirement batch uses a sentinel target under poison, so it cannot free from an unrelated ordinary fence comparison.
- The old 31st-failure `DXGI_ERROR_DEVICE_REMOVED` fabrication is gone. Bridge and healthy FG Present failures query actual D3D11/D3D12 device health. Actual failing device reasons propagate. Otherwise the hidden chain is drained nonblocking for transport backpressure and the visible frame is returned as `DXGI_ERROR_WAS_STILL_DRAWING`; hidden success never becomes a visible receipt.
- Healthy NR settings/context are not disabled, recreated, or destroyed by this recovery path. Existing provider-switch/rollback/native-host recovery machinery remains in place; this task uses the existing checked size-repair path and adds only same-queue marker recovery. Actual hidden-window/Present errors retain their HRESULT.
- Normal safe frame retries are immediate. Expensive initialization/allocation/size repair, poison-marker retries, and error logging use 500/1000/2000/4000/8000 ms capped cooldown, at most one due attempt per frame, without sleeps/catch-up loops. Successful visible Present, successful resize and successful provider creation reset recovery. Saturated deadlines do not wrap or create retry storms.
- Duplicate `Hudfix_Dx11::PresentEnd` at the successful Present tail was removed. Each tested successful/failed tail ends Hudfix once; only successful visible Present advances the fake backbuffer and resets consecutive failures.

Controller ruling: use bounded backoff for expensive repair/logging while allowing ordinary safe-frame retries immediately; do not insert a 500 ms freeze after a single allocator timeout. The controller explicitly accepted this distinction and the healthy-device deferred-return design.

## Required x86 transport closure

Tracing `tools/dx9-x86/host.cpp::Frame` showed ordinary failed Present did not exit the host; it returned `Result::Failed` after the shared-input query. `Bridge::Answer` interpreted every non-Presented ACK as a transport fault, destroyed the host and eventually disabled it. That defeated NR retention despite the core fix.

Wire Version remains 2, every packed structure size/offset stays unchanged, and host command-line identifiers remain unchanged. Capability `HostDeferred = 4` advertises support. A new proxy sends `FrameDeferredAck = 0x200` only after that capability; the low interval byte and depth bit retain their meanings. The host emits `Result::Deferred = 6` only for a requested `WAS_STILL_DRAWING` result **after successful shared-input copy completion**. Old proxies never receive the new enum. New proxies talking to old hosts send no new frame flag and retain old failure semantics; mixed old/new pairs therefore retain wire compatibility but do not gain the complete recovery behavior.

The producer accepts Deferred only for matching frame/generation, negotiated capability, and exact busy HRESULT. It clears the outstanding input ownership, keeps host/context/stage/settings, does not increment visible-present counters, and returns a non-presented outcome. D3D9/DXGI proxy APIs return their busy HRESULT; OpenGL returns FALSE with ERROR_BUSY. The ordinary native path is retained for unrelated failures. The host also stops incrementing its presented counter on failed Present.

Inherited pipelined mode still returns transport submission acceptance before its eventual ACK is known; this task does not change that established scheduling contract or claim Post is scanout. A Deferred ACK is acted on when collected, and is excluded from actual presented counters.

## Executed verification

Tool environment: `/workspace/scratch/033455ad17cf/v162-toolchain/environment.sh`. Native C++ tests use GCC C++20 with ASan/UBSan and `detect_leaks=0` because LSan cannot run under this environment's tracing.

Focused results: `/workspace/scratch/033455ad17cf/bridge-task3-focused/results.json`. Four unchanged-production-method replay drivers were each executed against both baseline and changed source; all four baseline controls failed at the intended behavioral assertion, all four changed runs passed:

1. `tests/test_bridge_copy_162.py`: actual D3D11 source-copy, D3D12 command-copy, and queue-idle methods. Baseline fails “busy preferred allocator must not block available slot.” Changed exercises original-source identity with a different allocator, source ownership fence, source overwrite refusal, one total wait budget even with repeated clock, failed-Signal poison, no subsequent Execute/write, no false idle proof, removed sentinel.
2. `tests/test_bridge_recovery_162.py`: baseline fallback lambda or changed failure/recovery methods, plus actual Present tail. Baseline fails hidden-success/removal behavior. Changed tests 100000 failed frames with bounded warning output, real DX11/DX12 health reasons, six size repairs before 20 seconds, healthy failed FG Present, successful next Present, and exactly one Hudfix end.
3. `tests/test_bridge_deferred_162.py`: exact producer `Answer`. Baseline faults a Deferred ACK. Changed keeps the host, excludes counters, resumes on the next actual Presented ACK, rejects stale frame, stale generation and unnegotiated Deferred, and preserves actual device-loss faults.
4. `tests/test_bridge_host_proxy_162.py`: exact host `Frame` and proxy Present entry bodies. Baseline fails missing Deferred response. Changed proves shared query must complete first, old-peer Failed compatibility, successful Presented counter, true loss exit, D3D9/DXGI busy propagation and OpenGL failure, and unchanged ordinary native calls.

`tests/bridge_copy_policy_162.cpp` exercises the same helper invoked by production: ready scan, oldest single wait, true completion versus stale event, null objects, malformed vectors, independent source lifetime, poison and explicit recovery-marker proof, bounded attempts/logs, saturated/time-reversed deadlines. Initial stubs failed the intended scheduling and signal-poison assertions before implementation. Two later executable negative controls caught coarse-clock double budgeting and maximum-timestamp retry storms before correction.

Inherited regressions:

- `python3 tests/test_bridge_final_release_157.py --out /tmp/bridge-final-162-poison`: **16/16** passed, including two new cases proving an incidental high fence cannot release poisoned work while true removal can. Original 14 cases retain their assertions. Fixture shape/include maintenance is the only adaptation to pre-existing cases.
- `python3 tests/d3d9_prefetch.py`: passed original production Present prefetch/ACK ordering and failure/identity gates. Fixture adds the new member/capability constants; assertions unchanged.
- Full `.github/workflows/birim-testleri.yml` native suite equivalent: **18/18** passed (5 C++ and 13 Python entries). Logs/results `/workspace/scratch/033455ad17cf/bridge-task3-ci/results.json`.
- `python3 tests/test_host_fg_switch.py --out /workspace/scratch/033455ad17cf/bridge-task3-host-switch-rerun`: host identity/transition policy, **14** production boundary outcomes, **7** fallback-window cases, and hidden-window cross-translation-unit identity at O0/O2 passed. Initial run failed compilation because the extraction fixture lacked `_bridgeRecovery`; the fixture now includes the real policy field, and rerun passed with no assertion weakening. Original diagnostics retained in `bridge-task3-host-switch`.
- `tests/test_bridge_anr_shortcut.py`: **11** shortcut/startup cases passed (`bridge-task3-anr-shortcut`).
- `tests/test_bridge_menu_mouse.py`: raw input/hidden cursor/button/wheel/drag and separate presenter thread checks passed (`bridge-task3-menu-mouse`).
- `tests/test_bridge_xell_sleep.py`: **23** pacing/marker boundary cases passed (`bridge-task3-xell`), preserving inherited single-sleep behavior.

The implementation commit's diff check identified one trailing space in a new Python fixture; the report follow-up removes it. No behavioral test was weakened or skipped to obtain a pass.

## Trace insertion map for Task 4

Controller owns trace definitions and insertion after implementation commit:

| Production point | Evidence available | Interpretation |
|---|---|---|
| `Present`, `_copyWaitStarted` | frame admission timestamp, `_currentFakeIndex` | CPU start/source identity |
| `_CopyDx11BackBufferToShared`, around `SourceWritable` | source slot/read target, bool result, granted/remaining budget | CPU source-lifetime wait, never GPU work time |
| `_CopyDx11SharedToDx12FGBackBuffer`, around `AcquireAllocator` | sourceSlot, selected allocator or InvalidSlot, targets, bool readiness | CPU allocator selection/wait |
| `ExecuteCommandLists` + `Timeline::Submitted` | allocator/source slots, actual Signal HRESULT/serial, poison state | CPU submit elapsed + submission proof status |
| `_RecoverCopyTimeline` | poisoned state, due marker attempt, observed proof | repair/recovery stage |
| `_BridgeFailure(step)` | exact failed stage string, device health, consecutive count, retry due | deferred frame/cooldown; not displayed frame |
| visible `_fgSwapChain->Present` result before existing provenance publication | actual result and existing source token | visible-present API result; no new SDK polling |

Extraction fixtures may need telemetry boundary stubs after hook insertion. Preserve the original production bodies in those replays.

## Binary closure and integration limits

Changed production sources require rebuilding **core x64 DLL**, **OptiScalerDx9Host.exe x64**, and **all three x86 proxies** (`d3d9.dll`, `dxgi.dll`, `opengl32.dll`). Shared `bridge.h` and `dx9_wire.h` are consumed by each proxy. Rebuilding only DXGI or pairing new host/core with inherited proxies cannot claim the complete NR-preserving transport feature.

Controller owns build scripts, complete production rebuilds, export/PE checks and package pins. Existing build entry points are `tools/build-dx9-host-cross.py --toolchain <windows-cross> --out <output> --revision <release-commit>` and the controller's generalized `tools/build-dxgi-proxy-cross.py --kind {d3d9,dxgi,opengl32} --toolchain <windows-cross> --out <output> --revision <release-commit>` (use its actual declared kind names). Core uses the release's complete core build procedure. Do not label old DLL bytes as rebuilt from this source.

Task 3 tests execute CPU production policy/methods at controlled COM, fence, Win32, IPC and SDK boundaries. They do **not** execute real Direct3D, Windows games, Radeon hardware or SDK GPU presentation. No FPS gain, physical scanout, visual equivalence or game-specific reaction to busy/failure returns is certified. Persistent poison without a successful same-queue marker/device removal intentionally retains memory and blocks unsafe reuse; no timeout grants release. Per-game treatment of D3D9/DXGI busy and OpenGL failed SwapBuffers remains a required runtime acceptance check.

## Minor M1 clarification — dedicated fence contract

The independent review's M1 is addressed without changing production behavior. `BridgeCopyPolicy.h` now explicitly requires a dedicated copy queue/fence: every writer uses the same queue and monotonically increasing serial, the serial is not reset while the fence is reused, and non-removal completion cannot exceed that submitted serial. `Recover` relies on that ownership when choosing `++serial`; it is not a general recovery algorithm for foreign or arbitrarily advanced fence writers.

The policy test keeps the anomalous-high-completion check confined to `Proven` with no recovery marker. The actual recovery replay starts with serial/completion 9, fails submission 10 and recovery Signal 11, then accepts marker 12 while completion remains 9. A second poll remains poisoned and adds no duplicate Signal. Only explicitly advancing completion to the captured marker permits reuse. The Signal stub no longer rewrites completion, so accepting work and completing work remain independent evidence.

Fresh focused verification (CPU UBSan only):

```text
g++ -std=c++20 -O1 -fsanitize=undefined -fno-sanitize-recover=all -IOptiScaler tests/bridge_copy_policy_162.cpp -o /workspace/scratch/033455ad17cf/v162-bridge-minor-fix/bridge-copy-policy-162
/workspace/scratch/033455ad17cf/v162-bridge-minor-fix/bridge-copy-policy-162
PASS bridge scheduler/source lifetime/recovery policy
```

Both compile and execution returned 0. Exact commands, captured logs and SHA-256 values are in `/workspace/scratch/033455ad17cf/v162-bridge-minor-fix/results.json`. Scoped `git diff --check` passed. Only the production comment and policy fixture changed; the controller retains independent re-review/final-release gates.

Scoped clarification commit: `0f601ae` (`test: clarify bridge recovery monotonic fence ownership`).
