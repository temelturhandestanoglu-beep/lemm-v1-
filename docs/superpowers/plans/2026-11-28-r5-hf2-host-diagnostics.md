# R5 HF2: preserve host-failure evidence and retire unposted frames locally

## Evidence and limits

The returned BOII test loads HF1 commit `000512c3ee8a`. The latest selected output is XeFG. A 119-present window reports 105 SDK-interpolated presents before the first real NR submission. NR subsequently submits through runtime frame 66. The x86 bridge reports HostLost in two sessions; the last report is at 23:48:04.539, following a soft miss at 23:48:04.418. Existing logs cannot distinguish a peer exit, transfer error, malformed acknowledgement, or hard deadline, and do not retain the last unfinished host/core phase. No claim that the observed HostLost root cause is fixed is warranted.

A separate production defect is reproducible from the worker: if a lifecycle job is scheduled only after its deadline, the first write is never issued, but the current failure path terminates the healthy host. Recover only that proven zero-wire lifecycle case. A started write, including an incomplete or zero-byte write attempt, retains the existing hard-failure and quarantine behavior. Control messages retain their existing policy because duplicated remote handles require separate ownership handling.

## Changes

1. Add exact Exchange terminal diagnostics, captured before cleanup/termination. Terminal data is readable only after the finished event. Pending diagnostics contain only immutable request metadata.
2. Return a distinct NotIssued outcome for lifecycle timeout before any WriteFile attempt. The bridge retires the local pending frame, restores undelivered text, presents natively, and does not fabricate an ACK or advance frameAcknowledged.
3. Create an optional, parent-owned, fixed-size named progress mapping. An existing name is rejected. Parent/host PID, session, magic, version and size are validated. Host opens only the mapping supplied by the authenticated parent. Wire layout/capabilities remain unchanged.
4. Publish the latest host/core phase before potentially blocking calls. Use a bounded, atomic, double-buffer journal: a killed writer leaves the previous fully published record. No render-thread disk writes, polling thread, extra SDK/GPU query, or added wait.
5. Snapshot progress and Exchange evidence only on soft/hard failure. Diagnostics never authorize frame reuse or change acceptance. Existing frame identity, fence, PresentSafe, confirmed-Off and quarantine gates remain intact.
6. Record previously silent NR exceptions once while preserving the existing stop/return behavior.

## Work ownership

- Root: progress journal/mapping, host and proxy integration, delivery/build evidence.
- Host agent: Exchange diagnostics and zero-wire fix; production wire fixture tests.
- FG agent: wrapper/SDK phase boundaries and affected fixtures.
- NR agent: NR phase boundaries, silent exception reporting and affected fixtures.

## Verification

- RED/GREEN: production Exchange late worker start with no wire write must not terminate the peer; a partial write still must fail closed.
- Production bridge paths: NotIssued clears only local pending work, restores text in order, never counts a host ACK, and allows a later valid frame; regular soft/hard/resize/identity cases remain.
- Journal: exact x86/x64 layout, owner/session rejection, nested phases, bounded concurrent read, interrupted publication retaining the last complete record, no mapping as a no-op, exactly-once calls and exception unwinding.
- Existing targeted HF1/XeFG/NR regressions affected by the instrumented bodies, with trace access explicitly doubled where the fixture does not model Windows mapping.
- Independent review of the final delta before release; clean Windows x86 proxy, x64 host and x64 core cross-builds; import/export/PE checks; artifact contents and hashes verified.

## Delivery

One BOII test ZIP containing only changed binaries: root x86 `dxgi.dll`, `OptiScaler64/OptiScalerDx9Host.exe`, and `OptiScaler64/OptiScaler.dll`. Preserve user INI and runtime/model assets. Do not describe cross-compilation or CPU fixtures as Windows/GPU/game validation. Explain that the separate zero-wire defect is fixed but the returned HostLost cause still requires the new diagnostic result.
