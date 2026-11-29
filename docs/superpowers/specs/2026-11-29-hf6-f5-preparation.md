# HF6 F5 background preparation

## Evidence and goal

Baseline is HF5 `59b6e3fafdfe567ba7519316fe1c5b5722b4ba91`. The returned first session reached the 200 ms host deadline with the coherent render owner in `CoreGuides / F5Init (0x47000065)`. Init contains device objects, shader and pipeline creation; the exact blocked D3D call is unknown. The last full active NR/SDK windows had 2,574 interpolated groups in 2,609 presents. The guide wait repair works in those windows; first F5 construction remains synchronous. This specification removes that construction from the render path without weakening guide admission or extending host deadlines.

The second session died in SdkPresent, not F5Init. Its Daniel repair is a separate component of the same HF6 release. Neither this specification nor successful CPU tests prove physical game recovery. The earlier runtime revision may affect scheduling; these logs do not establish when the regression first appeared.

## Binding constraints

- Keep host deadlines, transport behavior, public DLL exports, 320-byte version-1 progress journal and all existing diagnostic values unchanged.
- Preserve HF5 bounded snapshot completion and its independent main/post retirement proofs.
- Preserve profiles, model selection, image quality, Frame Reuse controls, F5 safety gates and submission/fence ownership. Do not write settings as a fallback.
- Keep `MochizukiNrRuntime.dll` unchanged at SHA256 `2126769905d75623e48ff7f77bae0f5c59c64743bd4aec021486855fe6e88154`.
- Render and context destruction must never join a preparation thread or wait for its result. Workers must never publish into the single-render-owner HostProgress journal.
- One F5 initialization job may run process-wide; cancelled jobs retain this permit until their actual completion. No queued job collection, per-frame thread creation or unbounded retry loop.
- No incomplete, wrong-device or invalidated candidate may reach Record, safety/debug views, status claiming F5 ready, or Submitted.
- All GPU recording, adoption and active-object retirement remain under existing Context owner/fence rules.

## Ownership and interface

Add `F5Preparation` alongside `F5LegacyFlow` in the existing header and implementation. Its public interface is:

```cpp
class F5Preparation {
public:
    enum class State { Idle, Pending, Ready, Failed };
    F5Preparation();
    ~F5Preparation();
    F5Preparation(const F5Preparation&) = delete;
    F5Preparation& operator=(const F5Preparation&) = delete;
    State PollOrStart(ID3D12Device*, std::unique_ptr<F5LegacyFlow>& active);
    void Invalidate();
    void RetryFailed();
    std::string_view Error() const noexcept;
};
```

Error lookup must not allocate. A diagnostic view of a worker failure remains valid until the ticket is invalidated. If allocation fails while logging or formatting a preparation failure, the effective provider continues and the last published status can be retained.

The implementation may use a private shared work ticket. The ticket owns a strong device reference and candidate, with release/acquire publication. It must not retain Context, command lists, frame images or pointers into mutable configuration. A worker calls only construction and Init, disposes of a failed partial candidate on the worker, publishes a completed result once and never touches an adopted candidate. Render polls and moves the complete candidate once. Device changes invalidate pending results. A detached ticket remains valid until its worker releases it.

Acquire a real module reference before CreateThread using the existing FROM_ADDRESS pattern. On every startup failure, balance module/device/job/permit ownership. On worker exit, destroy stack-owned state before FreeLibraryAndExitThread. Handle an Init exception as a failed result. Logging from the render owner reads the completed ticket; workers do not write render progress. Thread creation and driver calls have no absolute OS latency guarantee.

## Effective provider and reset behavior

Resolve effective provider before guide signature, FrameStamp and transition logging. Native keeps precedence. Explicit FFX selection keeps existing behavior. When F5 is requested but incomplete, continue already initialized healthy FFX only; `RecordFlow()` must not trigger cold `FlowReady()` on this fallback. If neither provider is ready, retain cleared invalid motion, mark provider none, return no valid guide and allow original real-frame fallback. Once a valid F5 result is adopted, existing F5 warmup, cut, confidence and submission rules decide eligibility.

Selecting F5 while warm FFX continues must not itself reset the effective FFX history. Actual FFX/none-to-F5 adoption changes the signature/epoch once. Pending, failure and ready status must remain distinct from the effective provider. F5 availability/status/debug consumers must never dereference a partial candidate.

Hard `ResetGuideHistory(false)`, source/size/generation changes and context destruction invalidate pending tickets. Ordinary same-source `ResetGuideHistory(true)` retains a healthy pending job so gaps cannot starve initialization. Native precedence or selecting FFX invalidates the pending request. Existing adopted-object retention and failed-object retry rules remain valid; `RetryFailed` may reopen a failed ticket only at an existing safe reset or an explicit reselection.

## Verification

Behavior tests compile the production preparation/PrepareGuides code with a real controllable test worker. Block Init with an event and prove two render calls return while it remains blocked; assert one job, effective warm FFX and no F5 access. Repeat with cold FFX and assert no synchronous FFX initialization and no valid guide. Release the event and prove one adoption, one provider boundary and normal F5 warmup.

Exercise cancellation for FFX/native, source/device/context replacement, hard versus soft resets, two competing contexts, startup/module failures, Init failure and exception, destruction during blocked Init, no stale adoption and balanced device/module/job ownership. Keep journal owner and LastError unchanged. Preserve tests for unsignalled recording, source identity, Frame Reuse and all 27 HF5 guide completion cases. Red evidence must fail on HF5 at the actual synchronous boundary; use a bounded external timeout and always release the blocked worker during test cleanup.

Only focused tests run during implementation. Controller runs one broad workflow and one clean core build after combined HF6 source is independently reviewed. Physical acceptance remains same host/session, responsive Insert and first actually submitted F5 guide. First Record still has size-dependent allocations and must be measured in game.

## References

- Local evidence: `/workspace/library-files/lemmylevni-r5-hf5-feedback-20261129/analysis/f5-design.md`, host and guides reports adjacent to it.
- Device methods are free-threaded; command-list/allocator and GPU resource lifetime still require ownership: https://github.com/microsoft/DirectX-Specs/blob/master/d3d/CPUEfficiency.md
- Background heap creation guidance: https://learn.microsoft.com/en-us/windows/win32/direct3d12/residency

