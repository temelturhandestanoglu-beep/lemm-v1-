# 1.03 — actual stage timing (R13)

## Implemented boundaries

`OptiScaler/misc/StageTiming103.h` provides a portable, fixed-size journal and a Windows adapter. The production calls below publish an entry before invoking the native boundary and a returned result immediately after it returns.

| Metric | Actual production boundary | Result semantics |
|---|---|---|
| `providerDestroyMs` | XeFG probe `Destroy` in `QueryMaxInterpolationCount`; `DestroySwapchainContext`, including partial startup cleanup | XeFG result bits; nonnegative success/warning, negative failure |
| `hostSdkCallMs` | `DanielNrBackend::RecordOwned` calling `s.dispatch` | FFX result, success only `FFX_API_RETURN_OK` |
| `hostSdkCallMs` | `DanielNgxBridge::EvaluateFeature` calling `functions_.evaluateFeature` | Actual NGX result, success only `NVSDK_NGX_Result_Success` |
| `fenceWaitMs` | `QueueIdle::Finish` calling `WaitForSingleObject` | Actual Win32 wait status; wake success does not establish GPU completion |
| `swapchainReleaseMs` | `WrappedIDXGISwapChain4::Release` calling final native `_real->Release()` | Returned COM reference count, not HRESULT; nonzero count does not mean destroyed |

Guard rejections and local-only Release calls do not start native-call spans. Existing fence classification remains authoritative after the wait. WAIT_FAILED captures GetLastError immediately before diagnostic work. Windows platform/log/return adapters preserve GetLastError. Final Release copies the owner address before invocation and does not dereference the native object afterward.

The approved XeFG integration also retains the parent's input-context retirement call after successful SDK destruction, before clearing publication. S8 exercises that ordering and exact generation separately.

## Observations and trace contract

Namespace: `Lemmylevni::Diagnostics::Stage103`. Public accessors: `Read(Kind)`, `ReadAll()`, `Statistics(Kind)`. Four latest samples and four counter records are retained, with a mutex protecting publication. An older invocation returning late cannot overwrite the latest newer invocation. The latest-only UI does not enumerate every overlapping active call; opt-in trace records preserve their individual span identities.

Phases are `unseen`, `running`, `returned`, `exception`, and `not-returned`. Only a returned invocation has a native result/success value. C++ unwinding publishes `exception`; scope exit without acknowledging a returned result publishes `not-returned`. A blocked call remains running. A crash/termination without C++ unwinding can leave only its start record, to be treated as unreturned at the end of capture, not assigned a made-up return code.

Durations use `std::chrono::steady_clock`; Windows records real QueryPerformanceCounter ticks, process ID and thread ID. The serial identifies a call span only. No engine-frame identifier, displayed-frame count or GPU completion is inferred. The measured interval is the CPU call stage; enabled synchronous diagnostic emission can add overhead and is not a GPU execution-time measurement.

`LEMMYLEVNI_STABILITY_TRACE=1` enables `LEMMYLEVNI_STAGE103` JSON entry/end records through the normal core logger. Logging uses one consistent Windows include/emission path in every translation unit. Other values emit no stage trace. JSON storage, site labels and snapshot storage are bounded. A running entry has null `qpcEnd`, `durationMs`, `nativeResult` and `success`; unknown ending phases retain null native result/success. The parent task integrates snapshots in the menu and parses spans without inventing frame joins.

## Verification

Executed against production headers and extracted production bodies, with external SDK/OS/COM boundaries injected:

- `tests/test_stage_timing103.py`: real CPU elapsed duration, running/failure/exception/not-returned, duplicate acknowledgement, older/newer concurrent calls, bounded snapshots. The real Windows adapter/JSON formatter additionally executes with injected OS/logger functions: trace off/on, escaped labels, supplied native QPC/PID/thread fields and GetLastError preservation.
- `tests/test_daniel_stage102.py`: 17 cases pass, including real dispatch entry assertions, no timer on pre-dispatch refusal, exact returned failure and C++ exception observations.
- `tests/test_daniel_ngx_bridge.py`: 19 cases pass, including success, native failure, guard rejection and callback exception at the actual public NGX boundary.
- XeFG S8: 46 cases pass. Lifecycle: 38. Recovery: 51. Menu retirement: 9. Old fixture metadata boundaries were extended without removing production method bodies or weakening assertions.
- `tests/test_gpu_retirement103.py`: 3 groups pass, including exact wait status and WAIT_FAILED error retention when an observer changes the injected last-error state. Existing QueueIdle fixture passes.
- `tests/swapchain_lifetime_140.py`: all production-body probes pass, with native Release entry/refcount assertions and no invented sample for a local reference decrement.
- Shared bridge consumers: provider session 20, game flow 33, dispatch options 10 cases pass. Host-switch fixture: 9 transition cases plus existing ownership/window probes pass.
- Pinned Windows clang-cl syntax: `XeFG_Dx12.cpp`, `DanielNrBackend.cpp`, `Nvngx_Daniel.cpp`, `wrapped_swapchain.cpp` all exit 0. This caught and corrected a real `DlssNr::Backend::Kind` namespace collision hidden by the isolated CPU fixture.
- Negative check: a scratch XeFG source with only the returned-result acknowledgement removed still compiles, and the new returned-state assertions fail. The live production source remains unchanged and its S8 suite passes.

The first S8 invocation failed because LeakSanitizer is unsupported under this runner's ptrace boundary. It was rerun with `ASAN_OPTIONS=detect_leaks=0`, retaining AddressSanitizer and UndefinedBehaviorSanitizer. No product workaround was applied for this runner restriction.

Run logs are in the task workspace under `v103-work/tests/stage-timing103-*`. The broader swapchain-interface fixture initially lacked the parent's new lifecycle types; its separate owner is adapting that boundary and includes the added timing dependency. That fixture is not represented as passing in this report.

No native Windows process, vendor DLL, physical GPU, displayed-frame observation, FPS benchmark, or game stability acceptance is claimed. These measurements make call stalls diagnosable; they do not prove that the reported underlying driver/SDK stalls have been eliminated. Other provider calls, interface-alias Release calls, fence registration and non-QueueIdle waits are outside the added narrow timing coverage.
