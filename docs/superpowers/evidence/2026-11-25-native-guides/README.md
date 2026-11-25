# v2.3.8.2 native guide hold, admission and diagnostics

Date: 2026-11-25. These are CPU regression receipts from extracted production bodies with SDK, graphics and queue boundaries replaced by test doubles. They are not a Windows product build, GPU execution, game test, displayed-frame measurement or FPS result. The complete release CI receipt is a separate authority.

## Behavior and preserved limits

Native final-image DLSSG inputs now use the existing retained-Off guide hold for temporary missing guides. The provider is not immediately destroyed. Recovery still requires the exact current frame's mandatory tags, token and accepted constants. The existing 2000 ms expiry, 250 ms retirement retry and 50 ms retirement fence budget remain. An unacknowledged Off or uncompleted retirement retains resources and refuses unsafe forwarding.

The native DLSSG owner lease covers preparation through forwarding, including guide-only operation with NR disabled. The existing nonblocking admission lease is reused. XeFG's explicit optional-mutex behavior is preserved.

Native readers no longer inspect the owner's plain guide lifecycle booleans. They increment the existing NativeUse counter before loading the atomic Open/NeedsOff/Changing publication. A writer closes admission before checking that counter. Both operations use sequentially consistent atomics, preventing a reader from accepting an old Open value while the writer misses its live use. An admitted continuation remains limited to its matching provider, generation and swapchain receipt.

Writers retain or nonblockingly acquire the existing FG owner mutex. A foreign thread cannot be mistaken for an internal nested writer. Public lifecycle reentry is refused; private retirement helpers retain their outer publication. ReleaseSwapchain always uses a try-lease, including with the optional mutex setting disabled. A refused void Deactivate preserves its full-Off request in the existing pending-disable bits.

The D3D12 options override keeps admission closed through the real options transaction. Common ApplyOptions checks the final selected mode after pending requests have been consumed, before invalidating acknowledged-Off evidence or calling the SDK. Off and Off-to-On changes defer while native use remains; pending bits are restored. A healthy already-On update remains permitted during native overlap. D3D12 Prepare is virtual, so base-pointer and presentation-observation calls use the guarded path. The internal deactivation continuation is explicitly qualified. Vulkan does not register NativeUse and retains the base path.

Disabled evaluation and teardown also verify native quiescence and pending Off before releasing copies. The root-owned wrapped native forwarding path uses the same reader guard. Root separately fixed factory callers to stop when ReleaseSwapchain returns false.

No resolution, NR model, quality threshold, Fast setting, NR pass count or warmup setting changed. No GPU wait/pass or provider fallback was added. This counter protects the measured CPU forwarding scope; it is not a provider-object reference count or proof that every SDK worker/GPU task has finished. The existing retirement fence remains necessary.

## Diagnostic meaning

NativeGuideDiagnostics uses only already-published CPU data. Source, generation, guide epoch, context, serial, extent and timestamp must match before a safety reason is attributed. Current observations and older completed samples are distinguished by sampleSerial, ageFrames and sampleCurrent. Reasons accumulate within a source scope, with at most one warning per two seconds per provider; context changes cannot bypass that budget.

Logs identify ANR, Daniel MFG and XeFG. Guide-reset requests, provider SetReset requests and wrapper Present calls are separate counters. SDK consumption and actual display are explicitly unmeasured.

## Red/green record

The JSON files record their individual source hashes. Intermediate receipts describe the stage actually executed; they must not be presented as a single final Windows/GPU run.

| Regression | Red receipt | Green receipt |
| --- | --- | --- |
| Native missing-guide teardown and unsafe rearm forwarding | red-rearm.json | green-native-final.json |
| Native owner lease, including NR-off guides | red-lease.json, red-lease-nr-off.json | green-lease.json (61 checks) |
| Bounded/source-qualified diagnostics and sample freshness | red-diagnostics.json, red-sample.json | green-diagnostics.json (18 checks) |
| Honest reset and wrapper counter meanings | red-metrics.json | green-metrics.json (7 checks) |
| Native Present versus first Off/rearm/retirement | red-native-race.json (5 failures) | green-native-final.json |
| Foreign and same-thread public writer overlap | red-public-writers.json | green-native-final.json |
| Non-held Deactivate and deferred ANR teardown | red-nonheld-deactivate.json (3 failures) | green-native-final.json |
| Deferred Off through retry, Dispatch, base Prepare and disabled copy release | red-deferred-options.json (5 failures) | green-native-final.json (95 checks) |
| Existing terminal/idle and retirement behavior | — | green-idle.json; green-pending-retirement.json |

Other focused executed regressions include dispatch-token handoff, guide identity/format retirement, Daniel dispatch options, cache/lifetime boundaries, native nonblocking admission, guide-safety/readback policy, and history-reset/delivery logic. ASan/UBSan boundary tests were run with leak detection disabled where this ptrace-based environment rejects LeakSanitizer; that is not leak validation. Test extraction was updated to include the actual new private helpers, virtual overrides and real OwnedMutex. The old native-enabled idle expectation was changed to require the newly specified retained guide hold.

## Sustained rejection audit and limits

The source audit did not establish a deterministic serial age-two defect or full/half-resolution denominator mismatch. Native submission uses serial+1 followed by the covering fence signal; the safety export validates that serial, provenance and dimensions. F5GuideCopy counts full-resolution output pixels. Half-resolution raw flow is sampled through its coordinate mapping, with vectors expressed in full-resolution pixel units. Existing confidence/mask and rejection thresholds remain unchanged.

The log-supported feature reconstruction interruption is addressed by the transient guide lifetime path. Persistent F5 quality rejection, steady-state FPS loss, ghosting and physical frame pacing remain unmeasured. CPU success must not be described as those symptoms being resolved.

`source-snapshot.json` lists the owned source/test files at handoff. No commit or push was performed by this implementation agent.
