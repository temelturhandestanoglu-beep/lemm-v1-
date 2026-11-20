# Lemmylevni 2.0 native Windows boundary test

Production source commit: `59b2160d596caa6050e85a92b13043108a278688`.
Production source tree: `3e1563d9f9b9635b20c61072ceb594357b8f7ce8`.

This additive CI package tests a small production source subset on native x64 Windows with DXGI/D3D12 WARP. The 2.0 label identifies the product lineage; the commit above is the frozen post20 fix candidate source, not a newly delivered release or a full-product acceptance result. Earlier private Windows runs reported six passing cases and two failures at the private-data observation helper. Native run 44779813063 then passed nine of eleven cases on the previous 864f540 source and reproduced two production isolation failures. The source pinned above contains the narrowly reviewed private-data retirement correction. Native acceptance of this new commit must be recorded by a new run.

## Source and fixture boundaries

`source-manifest.json` records Git blob IDs, byte lengths and SHA-256 values for every snapshot:

- Four full files are copied without transformations: `DanielSwapchainInterop.cpp`, `DanielSwapchainInterop.h`, `DanielRuntime.h` and `DanielHostContract.h`.
- `production/IsHostCaller.inl` is the complete `DanielRuntime::IsHostCaller(const void*)` function, taken as a contiguous 427-byte range starting at byte 18,146 of the frozen `DanielRuntime.cpp` blob. No newline is added; any existing following newline is included. The enclosing 19,050-byte translation unit is identified but is not compiled.
- The original reviewed 2.0 payload matched its earlier C6/S10 snapshot bytes. That is historical provenance. This refreshed payload reads every snapshot from the frozen commit above. Changed selected snapshots versus the reviewed 2.0 payload: `DanielSwapchainInterop.cpp`, `DanielSwapchainInterop.h`.

The production interop source runs against real Windows APIs, COM objects and native vtable pages. Only logging and provider selection are replaced by the small `shim` headers. `runtime_identity.cpp` compiles the exact classifier function against test-controlled publication of the fixture module range and includes the complete pinned interop cpp unchanged exactly once. The interop cpp is not a separate translation unit in this harness build. This arrangement permits fixture-only ownership of its actual atomic install gate; no production header, phase, queue or result is modified by the test control.

`lemmylevni-20-caller-fixture.dll` is a test DLL. Its actual return addresses exercise the production classifier, and its exports exercise the public host ABI. It is not NeuralHub or Daniel. The actual vendor loader, identity/hash gate, private runtime or model, production factory hooks, swapchain wrappers, NGX/Streamline provider and Evaluate path do not execute.

## Native cases

Each case runs in its own process so process-local DXGI vtable changes do not leak between cases.

| Case | Observed boundary |
| --- | --- |
| `bootstrap-abi` | x64 HostArgs layout, UTF-16 pointers, version/ABI gates and explicit fixture refusal |
| `native-binding` | Real COM association, native interface aliases, classifier return addresses, restored vtable protection, non-host behavior, first native Present and retained queue usability |
| `selection-input` | Rejection of non-Daniel selection, null inputs, a device instead of a queue, and a COPY queue |
| `rebind-lifetime` | Per-swapchain queue identity, repeated binding, released caller references and retained queue use after swapchain release |
| `resize-implicit` | Native ResizeBuffers without explicit queue replacement preserves the association |
| `resize-explicit` | Successful ResizeBuffers1 with explicit queues invalidates retained old associations and clears native private data |
| `resize-failure` | A real failed ResizeBuffers1 with a retained backbuffer preserves the current association |
| `manual-unbind` | Native private-data removal restores fallback behavior while a separately retained queue remains usable |
| `native-private-data-clear` | Real DXGI Interface(null) and zero-size SetPrivateData tuples, without predicting the returned byte count; retained real queue references remain usable |
| `resize-cancel-isolation` | A successful real resize followed by production CancelPending(A) must preserve B lookup and copy/fence; the full wrapper is not executed |
| `resize-repeat-isolation` | A second real explicit resize on A must preserve B lookup/copy and allow a new C Bind/lookup/copy |
| `pending-retry-present` | Controlled install-gate contention produces RetryLater and a non-resolving real association; released gate allows RetryPending, the same queue/association, first real Present and copy/fence |
| `pending-resize-cancel` | Pending A undergoes a real explicit resize and direct production CancelPending; public and retained-record retries reject, the old record cannot resolve, and a later independent B Bind/lookup/copy succeeds |

Queue usability is exercised with real D3D12 command allocator/list creation, upload-to-readback CopyBufferRegion, queue submission and a bounded fence wait. WARP is the software adapter; this does not test a physical GPU.

### First Present coverage and limit

The earlier native harness never called Present. This version extends its existing `native-binding` case with the following sequence on a newly created native swapchain:

1. Verify the private association is absent before Bind and record zero prior Present calls.
2. Call the exact production Bind and verify the fixture can resolve the creation queue.
3. Check native debug queues, call the first real `Present(0, 0)` and record its exact HRESULT.
4. Check native debug queues again and verify the same canonical queue and association identities remain available.
5. Complete a real command-list copy through the resolved queue.

The hidden HWND is not shown, no backbuffer content is compared, and no displayed frame is observed. `S_OK`, `DXGI_STATUS_OCCLUDED` and other successful HRESULTs are distinguished in JSONL. A successful non-S_OK status may satisfy this API/association boundary while still reporting no displayed-frame evidence. Even S_OK is not treated as display evidence. A failed HRESULT, changed queue/association or unexpected severe debug message fails the case.

This is a direct native Bind-to-Present test. It does not establish the real product's factory/wrapper startup sequence, the first vendor Present/compute-ready/Evaluate order, generated frames, DLSS-versus-FSR fallback, or game acceptance.

### Controlled pending boundaries

The two pending cases acquire the real production atomic install gate through a fixture-only RAII lease. A failed acquisition never owns or releases another holder's gate. The lease is released explicitly before retry and automatically on exceptional exit. The logged contention is deliberately controlled; no concurrent installer is executed.

Both cases use real native swapchains, private-data associations and COM references. The retry case calls production TryBind/RetryPending and the same first-Present checks described above. The cancel case starts in an isolated process with only A pending, confirms the association identity after real ResizeBuffers1, and calls production CancelPending directly. After releasing the gate, both public RetryPending and the retained record's exact pinned private-ABI Retry must reject; its Resolve must return E_NOINTERFACE/null. This tests invalidation without requiring the canceled record to remain in private-data storage. B is first bound after cancellation, so a prior B installation cannot mask the cancel boundary through a shared native vtable. These cases assume no equality between native vtables and do not execute the full wrapper or vendor host.

## Debug and remaining limits

D3D12 debug-layer availability, DXGI debug queue availability, DXGI factory debug request/acceptance and both message queues are reported separately. If DXGI debug is available, the factory requests `DXGI_CREATE_FACTORY_DEBUG`; factory creation failure is not retried with debug disabled. Missing debug components remain explicit unavailable results.

Unexpected error/corruption messages from available D3D12/DXGI queues fail the case. Messages from the one intentionally failing ResizeBuffers1 call are marked as expected. Native device, queue or swapchain creation failures remain failures; there is no portable fake-OS or CPU fallback.

Manual private-data removal is not a production unbind API. Lifetime checks prove retained-reference usability, not complete leak freedom. The harness does not claim native wrong-device identity coverage because repeated device creation on the same WARP adapter need not produce distinct canonical device identities. Hook installation races and all driver/vendor implementations are not exhaustively covered.

## Execution and evidence

From a checked-out repository on native Windows with x64 MSVC and Windows SDK:

```powershell
./ci/post20-native/run-native.ps1 -OutDir C:/temp/lemmylevni-20-native-evidence
```

The new workflow triggers only for pushes to `ci/lemmylevni-20-native-20261120`, uses `windows-2025`, grants `contents: read`, sets a 15-minute job timeout and attempts evidence upload with `always()`. It does not delete, change or disable an existing workflow. All added repository paths are under `ci/post20-native` and the single new workflow path.

The runner verifies source hashes before compiling. The local `.gitattributes` preserves reviewed snapshot bytes even on a checkout configured for automatic Windows line-ending conversion. Individual cases have a 90-second process limit and fence waits have a 10-second limit. Evidence includes production provenance, harness source hashes, the distinct CI commit, observed compiler/SDK versions, compile commands and logs, binary hashes, per-case JSONL/stderr and `results.json`. Native case failure remains workflow failure.

The source-only transfer payload contains no compiled binary, vendor host, model, installer or secret. Diagnostic-controller snapshots and historical build evidence were omitted to keep this package focused. Local cross-compilation, PE inspection and PowerShell AST parsing are preparation evidence only; none executes Windows, WARP, the product or the vendor host. This package makes no stable-release claim.

## Native regression history and refreshed source

This harness has thirteen cases. Every GetPrivateData observation records HRESULT, buffer capacity, returned byte count and pointer-null state. Optional Association reads additionally accept exactly S_OK plus a pointer-sized null interface; required reads remain strict and all other malformed successful sizes still fail. The native clear probe records both clear representations without assuming an eight-byte or zero-byte result.

The two isolation cases observe raw private data without invoking the optional Association helper. They reach B lookup, and the repeated-resize case also records new C Bind, before asserting isolation. Retained B copy success cannot compensate for a failed fresh B lookup or C Bind. These exact assertions reproduced the old production failures and remain mandatory for the corrected source.

Only the private CI source scope is authorized. The root agent owns remote changes. This local harness is not a new product package or a stable-release claim. The approved observable workflow preserves text evidence in job logs; binary archives are optional duplicates. Native outcomes remain pending until the new run executes.
