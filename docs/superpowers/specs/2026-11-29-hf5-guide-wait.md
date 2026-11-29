# HF5: bounded guide completion and precise prepare diagnostics

## Evidence and outcome

Base source: `06222f809475575e7edabd990bdbf56f089eaabc` (HF4).
The user's 29 November 2026 03:09:50–03:12:02 Turkey-time session
`11400839959937025` loaded HF4 core and runtime. After the first real NR
frame, 31 full FG windows contain 3,694 presents: 12 interpolated, 16 single,
3,666 unprepared. Of 32 active-NR guide samples, 31 have producer-pending
with completed=required-1. All sampled IL3 jobs use one actual pass.

HF4 correctly separated the guide snapshot's producer fence from the NR
consumer fence, but polls the snapshot only once without granting any of
the remaining guide budget. That poll can reject a normally progressing
producer before its imminent completion. Fix that admission regression.

The terminal host sample is CoreGuides/GuidePrepare (0x47000010), with an
inclusive age of 172 ms. It does not identify a single blocked API. Add
suboperation diagnostics, including cold F5 initialization, without
claiming to have fixed that separate unexplained stall.

## Required behavior

1. Only an actually submitted and successfully signalled independent
   snapshot may receive a bounded CPU wait on its own fence. Use the
   existing total guide deadline (default/cap 16 ms), including time already
   spent waiting for the previous frame, recording and submitting. Recompute
   the remaining grant after event setup; do not start a new full allowance.
2. Poll first. Completed work incurs no wait. Zero/expired budget, failed
   signal, event failure, a pending fence or device removal never fabricate
   completion. A final real fence observation is authoritative even if an
   event wakes spuriously or a timeout races completion. Never arm a null
   event (that API would block indefinitely). No busy spin or infinite wait.
3. An event, if used, is owned by the Context/snapshot lifetime, reused
   safely, and retired only with the existing real completion/retirement
   proof. No per-frame allocation loop or accumulated registrations. Failure
   to allocate or arm the event leaves a truthful poll-only/fail-closed guide
   result; it must not disable or falsely complete NR.
4. Use one final identity-bound completion observation for current scene-cut
   readback, F5 safety, producer validation and guide export. Preserve every
   frame/source/epoch/queue/fence/list/depth validation and SDK lease. The
   main and post fences still govern allocator/resource reuse and retirement.
5. Preserve the existing no-snapshot, native, postscaled, nonpipelined,
   guides-only and failed-submission paths. Do not wait on the full NR
   consumer in the independent snapshot path. Do not increase host deadlines.
6. Add stable noncolliding detail IDs to the existing 320-byte version-1
   journal. Instrument the previously unlabelled potentially blocking
   PrepareGuides calls: depth description/device queries, heap binding and
   handle queries, motion/depth UAV creation and clear, state transitions,
   depth copy, descriptor stride query, native motion copying, F5 construction
   and first Init. Distinguish motion and depth and the transition direction.
   Existing detail values remain unchanged. Preserve LastError, exceptions,
   return values and parent identity/time behavior; no per-frame file logging.
7. Add a low-frequency flow-provider transition record from the render
   owner, including old/new provider and current source/frame identity, so a
   first F5 selection can be correlated with its Init detail. No speculative
   F5 async redesign or descriptor caching in this patch.

## Release boundary

Only the core DLL is rebuilt as `base-r5-hf5`. Runtime remains exactly the
HF4 binary and edition. File version 10.0.0.1 and product version 1.1.0.5,
exports/import module set, journal layout, shader/model/profile choices,
Frame Reuse preference, bridge and host timeout policy stay unchanged.

Delivery is one ZIP with exactly `OptiScaler64/OptiScaler.dll`, installed
over HF4. No runtime rebuild, full installer or new dependency. CPU tests
and cross compilation are not physical GPU/game acceptance.

## Validation

Reproduce an initially pending producer that completes inside the remaining
grant while the NR consumer stays pending. It must be exported with the
real matching proof after the fix; HF4 must reject it. Test delayed-current
scene cut/F5 safety, already-ready/zero-budget/expired-budget, device removal,
failed signal, event creation/arm/reset/wait failure and stale event wake.
Test budget consumption during event setup, pending main/post ownership,
resize/retirement and unchanged no-snapshot fallback. Use actual production
Context sections, not a reimplementation of the wait algorithm.

For diagnostics, block real extracted PrepareGuides boundary callbacks in
CPU fixtures and observe the real shared journal from another thread. Pin
F5 Init and at least one motion clear/UAV and depth-copy boundary, preserved
parent entry time and no changed call result/order. Preserve evidence that
the new assertions fail against HF4 rather than merely fail to compile.

Run the final committed full CPU workflow once and a clean core build,
verify the binary interface and exact two-stage source/build provenance,
then package the one required DLL. Record game acceptance as pending.
