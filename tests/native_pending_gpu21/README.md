# Native pending GPU lifetime probe

This bounded Windows x64 / D3D12 WARP probe executes five byte-exact functions from
`OptiScaler/dlssnr/amd/PresentExperimental.h`: `WaitForPost`, `WaitForFrame`,
`TimedOut`, `Resume`, and `ReleaseBackBuffer`. It is a narrow production lifetime
test, not the full product, NR renderer, swapchain, game, or private neural host.

## What is real

- Real WARP command queues, allocators, command lists, DEFAULT/UPLOAD/READBACK
  resources, covering fences, and `ID3D12CommandQueue::Wait` on separate gates.
- A resource-using copy command is executed behind each unopened gate. No fixture
  drain occurs before the tested pending calls. Only setup uploads are drained.
- Real COM references remain in an observed `ComPtr<ID3D12Resource>` lease. The
  counter records one nonempty lease release; it is not an assertion about the
  instant the driver frees a physical allocation.
- Real Win32 event creation, positive 20 ms waits, and closing. The early-wake
  cases deliberately call `SetEvent` on that real registered event before waiting;
  the real covering fence stays pending. Fence completed values are never mocked.
- Mandatory D3D12 debug layer, an unfiltered serious-message callback, a read-back
  serious storage filter, zero stored/discarded serious messages, and a live device.

The main case must keep its resource across zero-budget rejection, timeout, early
event wake, and `Resume`. A different context/queue then completes its own GPU copy
and releases its own resource while the first context is still pending. Opening
the main gate permits completion and exactly one lease release; a repeated resume
must not release again. The post case starts with a genuinely completed main fence
and an independently pending post fence. Its four real post resource leases and
held buffer must survive until the post fence completes. All three complete
256-byte readbacks are checked against known patterns by an independent verifier.

## Deliberate boundaries

The `Context` shell, its lease observer, queue/copy workload, and logger are test
utilities. `ResetSize` is a fail-fast seam and must remain uncalled; `resizeMissed`
stays false. Full resize/reset behavior, allocation destruction timing, device
removal, unconfirmed partial submission, multi-second default timeouts, private
vendor API shutdown, physical AMD execution, display output, and game performance
are outside this test. The real FrameProvenance header is compiled because the
functions depend on it; this probe does not establish full telemetry correctness.
The final diagnostic snapshot occurs after all test contexts and queues have been
destroyed and before the D3D12 device's final release.

The early event signal is explicitly injected. It proves the real method rechecks
the real fence after an actual successful event wait; it is not claimed as a
naturally occurring driver event. No NGX backend or vendor-contract stub is used.

## Prepare from a pinned source

```sh
python3 -B tests/native_pending_gpu21/test_prepare.py
python3 -B tests/native_pending_gpu21/test_oracle.py
python3 -B tests/native_pending_gpu21/prepare.py \
  --repo /absolute/product/repo \
  --revision FULL_40_CHARACTER_COMMIT_SHA \
  --out /new/empty/pending-gpu-inputs
```

The generator reads Git blobs, requires the two working source files to equal
that revision, and extracts functions by unique signature and balanced C++ braces
while ignoring comments and string/character literals. It records complete blob,
source and range identities. Changed bodies are never taken from old offsets.
The manifest pins every generated/input file except itself. Output includes the
complete source header for independent byte-range checks and a frozen verifier.

## Build and execute on Windows

From the generated directory in an initialized MSVC x64 developer shell:

```powershell
cl.exe /nologo /std:c++20 /EHsc /O2 /W4 /utf-8 /I. probe.cpp /Fepending-gpu.exe /link d3d12.lib dxgi.lib dxguid.lib user32.lib
$manifest = (Get-FileHash source-manifest.json -Algorithm SHA256).Hash.ToLowerInvariant()
./pending-gpu.exe --events C:/evidence/pending-gpu/events.jsonl --manifest-sha $manifest
python -B verify.py --events C:/evidence/pending-gpu/events.jsonl --receipt C:/evidence/pending-gpu/process.json --manifest source-manifest.json --record C:/evidence/pending-gpu/verification.json
```

The orchestrator must preserve stdout/stderr, binary/build identities, and a
bounded child-process receipt. The receipt fields are `exit`, `timeout`,
`realWindows`, `warp`, `privateHost`, `actualGame`, `physicalGpu`, `elapsedMs`, and
`limitMs`, plus `sourceManifestSha256` matching the actual frozen manifest.
Acceptance requires exit 0, no timeout, actual Windows/WARP, false private
host/game/physical GPU, and elapsed time within the limit. A 60-second child limit
is the intended guard; genuine fence cleanup has its own 10-second bound.

Verification checks exact phase order, typed fence values, distinct live queue and
fence identities, pending preconditions, real event-path counters, lease state,
independent-context state, actual completion, full readback contents, diagnostics,
all input bytes and source-range provenance, and the child receipt. It refuses to
overwrite an existing verification record. Failed or partial traces remain failed.

`test_oracle.py` contains explicitly synthetic fixtures and deliberate corruptions
to test the verifier. They cannot establish native execution. Local generator or
oracle success must never be reported as a Windows/GPU run.
