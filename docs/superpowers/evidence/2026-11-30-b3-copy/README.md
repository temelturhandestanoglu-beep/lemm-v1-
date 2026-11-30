# B3 — defer host copy completion to the next admission

## Result and scope

Acceptance attempt **1 of at most 2 passed: 193/193 counted cases in ten groups**.
Attempt 2 was not used. The production change is confined to
`tools/dx9-x86/host.cpp`; no protocol enum or wire layout changed.

The CPU waiting and safe reuse changes are implemented. The requested overlap of
multiple host frames remains **partial**: one shared stage and one outstanding
ACK still permit only one submitted host input. The change moves completion
service out of `Frame`, removes its busy spin, uses an event when supported, and
keeps the existing ownership contract. It does not create two concurrent host
inputs or measure a GPU/game performance gain.

No Windows product build, Windows execution, GPU execution or game benchmark was
performed. The requested final all-role product build remains after B7.

## Changed behavior

`Frame` marks completion after the shared color and depth reads, performs the
existing Present and core frame scope, then stores `PendingCopy`. It does not
call `GetData`, wait on an event, flush for completion, or send that frame's ACK.

At the beginning of the next `Run` iteration, before reading any new request,
`ResumeFrame` services this pending copy. Already-complete work has no blocking
wait. When the D3D11 device/context expose the fence interfaces, it uses
`Signal`, `SetEventOnCompletion` and an event/process wait. Otherwise it polls
the existing event query with `DONOTFLUSH`, submits once with `Flush`, and uses
`Sleep(0)` between pending checks. Event registration and submission are retained
across late slices.

A service slice is bounded by 150 ms. An unfinished copy keeps the same pending
record and emits **no ACK**. Actual query, fence, event, process or device failure
remains a fault. On completion, the original frame and lifecycle identity produce
the original `Presented`, negotiated `Deferred`, old-peer `Failed`, or
`NativeFallback` result. Lifecycle and legacy identified ACK layouts are retained.

The host's 150 ms pending state is separate from B2's bridge answer policy. The
bridge classifies a healthy outstanding answer as `Late` at 200 ms, or 2000 ms
during its startup window, and retains the shared stage until the matching ACK
or final quarantine/exit path. No new “Late ACK” exists. These tests exercise both
the host's refusal to read a new request before its ACK and the actual bridge's
refusal to capture over pending input; they are API-boundary fixtures, not a real
Windows named-pipe/GPU integration run.

When color comes from shared CPU memory and no shared depth is read,
`UpdateSubresource` has already copied the source data before returning. That
path now skips the GPU ownership marker and drain entirely. A CPU color path
with shared or packed depth still waits for depth-read completion before ACK.

## Why the ACK cannot move before Present

The marker follows every GPU read of shared input, so its completion can prove
input reuse safe before later GPU work finishes. However, the existing ACK also
reports the actual Present result and its negotiated status. Emitting that ACK
before Present would invent a result that is not yet known. This implementation
retains both proof obligations and the original one-request protocol.

## RED evidence and acceptance

The final 23-case fixture compiled with AddressSanitizer and UndefinedBehaviorSanitizer
against exact original base `13618158c033429e921c77a0c854d4480dc97499`.
It produced **16 behavioral failures and seven pre-existing safety passes**.
No compile or scaffold failure was counted as RED evidence. The test explicitly
fails when `Frame` itself polls, so replacing its old busy loop with another
bounded loop in the same place cannot satisfy it.

The fixture extracts the full production `Host` class. Actual `Frame`, `Reply`,
`Run`, completion helpers and wire layouts execute with counted Win32/D3D
boundaries. Device/stage/shader creation and shader execution are replaced; the
exact replacement list and production hashes are recorded in the result JSON.
The existing non-Windows `HostProgress` boundary is included unchanged.

```sh
python tests/test_dx9_copy_113_acceptance.py --out <new-output-directory> --attempt 1
```

| Group | Counted cases | Result |
| --- | ---: | --- |
| New actual host copy/admission cases | 23 | Pass |
| Existing host/proxy status and scope executable | 1 | Pass |
| Host transition cases | 9 | Pass |
| B2 actual Exchange/Bridge late cases | 18 | Pass |
| HF2 transport and identity safety | 50 | Pass |
| Existing host deadline 102 | 43 | Pass |
| Existing host deadline 103 | 33 | Pass |
| Bridge zero-wire NotIssued | 5 | Pass |
| Bridge deferred ACK contract | 1 | Pass |
| DX9 adapter selection | 10 | Pass |
| Total | 193 | Pass |

The host transition script also runs its existing menu, policy, window and
translation-unit checks. Legacy proxy tests retain exact identity scope,
exception cleanup, partial/missing exports, negotiated/old-peer status and
D3D9/DXGI/OpenGL result checks. Their intended timeout expectation changed to
pending ownership with no reply, followed by the original ACK after completion.

## Numeric CPU fixture comparison

The same five frames each receive a deterministic 30 ms completion delay. Linux
thread CPU time is measured around the actual extracted `Host::Run`, including
`Frame` and deferred completion service.

| Measure | Original base | B3 |
| --- | ---: | ---: |
| Thread CPU time | 150.135 ms | 0.506063 ms |
| Elapsed wall time | 150.388 ms | 150.851 ms |
| CPU / wall | 0.998321 | 0.00335472 |
| `GetData` calls | 1,347,117 | 0 |
| `YieldProcessor` calls | 1,347,112 | 0 |
| Event waits | 0 | 5 |

Thread CPU time fell by **99.663% in this fixture**. The simulated GPU delay
remained 150 ms. This measures supported-fence waiting, not real driver timing.
The query fallback's yielding and ownership behavior is tested; no numeric CPU
reduction is claimed for that fallback.

## API basis

- [Microsoft: ID3D11DeviceContext4::Signal](https://learn.microsoft.com/en-us/windows/win32/api/d3d11_3/nf-d3d11_3-id3d11devicecontext4-signal)
  defines completion after prior immediate-context work.
- [Microsoft: ID3D11Fence::SetEventOnCompletion](https://learn.microsoft.com/en-us/windows/win32/api/d3d11_3/nf-d3d11_3-id3d11fence-seteventoncompletion)
  associates an event with the requested fence value.
- [Microsoft: ID3D11Device5::CreateFence](https://learn.microsoft.com/en-us/windows/win32/api/d3d11_4/nf-d3d11_4-id3d11device5-createfence)
  defines the optional fence creation API used here.
- [Microsoft: D3D11_ASYNC_GETDATA_FLAG](https://learn.microsoft.com/en-us/windows/win32/api/d3d11/ne-d3d11-d3d11_async_getdata_flag)
  explains why `DONOTFLUSH` polling needs submission of buffered work.
- [Microsoft: UpdateSubresource](https://learn.microsoft.com/en-us/windows/win32/api/d3d11/nf-d3d11-id3d11devicecontext-updatesubresource)
  documents that source CPU data can be changed once the call returns.

`red-results.json`, `green-copy-results.json`, `acceptance-1-results.json`,
`cpu-comparison.json` and adjacent group logs contain the recorded evidence.
