# Native renderer fixture regenerated for Lemmylevni 2.1

Production source: `8aea4106ee21eb35c82c2190b39242b0308ebc7a`, tree `f24d7558254d22d5cd42b5d397fbf3e179b2e543`. Renderer/backend/seams inherit rendered-R7 hosting commit `5c387b7cf2886889283a128d6db16fbd41ff0275`; the production files and selected functions are regenerated from the new product Git objects. This is a test executable, not the full product binary or private neural host. The new 86-case synchronization and pending-GPU probes are separate entries under `ci/native21`.

# Native game simulation

Prepare from the pinned source tree, then build/run on x64 Windows with PowerShell 7, MSVC and the Windows SDK.

```sh
python3 -B ci/native21/prepare_game_sources.py --repo /path/to/reconstructed-product --revision 8aea4106ee21eb35c82c2190b39242b0308ebc7a --fixtures ci/game-simulation --out build/game-sources
```

```powershell
./build/game-sources/run-native.ps1 -Profile smoke -OutDir build/game-smoke
python -B ./build/game-sources/verify.py --evidence build/game-smoke --record build/smoke-verification.json
./build/game-sources/run-native.ps1 -Profile soak -OutDir build/game-soak
python -B ./build/game-sources/verify.py --evidence build/game-soak --record build/soak-verification.json
```

Each process creates a real DXGI HWND flip chain, D3D12 WARP DIRECT queue, render targets, allocator/list, fence and readback buffer. The fixture DLL makes the host-classified GetDevice call. Its published image interval uses the pinned IsHostCaller body. Source tags and moving rectangles go through GPU clears/copies. Each NGX parameter packet passes through the pinned provider, session and bridge. The owned backend copies the actual source into the current swapchain buffer and adds the moving synthetic rectangle. Each image is read back after fence completion and immediately presented through the extracted wrapper. `capture-*.ppm` is the full mapped RGB image from selected smoke groups. The `slot` field equals -1 on each rendered source, then 0 through multiplier minus 2 on its generated outputs.

The native factory-plus-bind block, entire interop and wrapper Present bodies retain exact Git bytes. `source-manifest.json` gives blob IDs and half-open byte ranges. Test-owned surrounding dependencies include the module/export provider, NGX callbacks, config state, unused Vulkan declarations, outer wrapper storage, unwrapped COM lookup and LocalPresent forwarding. The endpoint observer delegates both non-TEST and direct TEST calls to DXGI. A second thread holds the actual OwnedMutex for busy nonblocking Present1. Generation readiness comes exclusively from a real forwarded non-TEST S_OK. Physical scanout, private neural model output, complete production LocalPresent/Streamline and AMD hardware remain outside this measurement.

Smoke launches early, injected and healthy cases as separate processes. In both negative cases the production first native error is persistent across two independently initialized provider instances and their queues. The healthy case changes multipliers and buffer sizes, minimizes/restores its HWND and releases A before B advances. Soak emits one source group at a time with 50 ms pacing, cycling 2x to 6x, and stops only after 300 seconds between completed groups. Timing includes CPU, software rendering, synchronous GPU fences and DXGI. Every fence wait has a 10 s limit. The native children have 120 s/420 s caps and smoke has a combined 300 s budget.

Save the evidence directory's text files, including source manifest, build records, raw JSONL, PPM captures, stderr, and `evidence.json`. The latter records text byte counts, SHA-256, binary measurements and process results. Binaries stay local. The verifier independently reconstructs allowed event order, packet/call/fence relationships, pixel values and completed soak progress. Run `python -B test_oracle.py` for rehashed semantic negative controls.

For timing analysis, each group records monotonic microseconds `beginUs`, `endUs` and `workUs`. Time between group completions includes pacing. Every forwarded present has native API duration `nativeUs` and full wrapper duration `wrapperUs`. The slowest process determines the observed WARP cadence. An offline verification record explicitly distinguishes recorded binary hashes from locally rehashed PE bytes. The smoke verifier also rewrites observed TEST readiness, packet index, generation and generated pixels in four copies of the real trace, recomputes each byte hash, and requires a semantic rejection.

Each forwarded `present` row records the actual `buffer` before the DXGI call and `postBuffer` immediately after its return. A mutex refusal records −1 for both because the native call was skipped. On this specific two-buffer FLIP_DISCARD fixture, every unflagged S_OK must advance from index 0 to 1 or from 1 to 0. The next image must use the previous observed post-index for its chain and generation. TEST and status returns record the observed post-index without requiring rotation. Resize begins a new index history.

All timestamps use one monotonic clock. JSONL `t` is floored to milliseconds. Each image, packet, capture and present must lie in its group's inclusive millisecond buckets. The sum of serial wrapper durations must fit the exact microsecond group work interval, and consecutive groups cannot overlap. For soak, a high-resolution Windows waitable timer targets 50 ms between group starts. The verifier computes actual idle as the next begin minus the previous end, and expected pacing idle as `max(0, 50000 − previousWorkUs)`. Each idle gap is limited to 1 s. The sum of positive idle above the pacing allowance is limited to the greater of 1 s and 5% of first-to-last completion time. Under-budget gaps cannot cancel over-budget gaps. Slow measured WARP work consumes the group interval and can exceed the target. The verification record reports observed maximum idle, total idle, excess and its allowed budget.

Both resize and chain retirement submit a new fence signal on the creation queue after the last Present and wait at most 10 s before releasing old resources. This fence is separate from the image readback fence, which completes before Present. Smoke flushes each JSONL row. At and after its first resize the healthy child also writes and flushes operation entry/return pairs, API return values and DXGI/device-removal snapshots to stderr. When available, ID3D12InfoQueue1 reports ERROR/CORRUPTION immediately to stderr and contributes to the existing debug failure check. The timed soak keeps its original per-group log flushing.
