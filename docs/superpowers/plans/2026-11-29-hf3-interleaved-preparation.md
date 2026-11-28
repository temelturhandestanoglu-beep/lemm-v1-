# HF3: prepare Interleaved before accepting a frame

Baseline: 43546e726a21f476821dba3357043e17deb9cd22 (HF2). User reports that changing settings makes Opti and Insert disappear.

## Evidence and boundary
Both new user sessions reach NrEnqueue after enabling/requesting Interleaved 3/preset 1 and are terminated at the existing 200 ms IPC hard deadline. Their last runtime line precedes ensure_il; the subsequent depth-mode line is absent. ensure_il synchronously builds at least eight pipelines plus full-resolution images during Stage::record. Exact driver call duration was not measured. Insert lives in the terminated host, so key remapping is irrelevant.

## Chosen correction
Move requested Interleaved pipeline AND image preparation into the existing owned background network builder. Include Interleaved slots/preset in the requested resource key. Never serve an unprepared runtime for a new Interleaved request; while preparing, return the existing unavailable/bypass result without killing the host. Keep source model, quality, Fast strength, warmup and user settings unchanged. Preserve original 75/200 ms IPC bounds, exchange ownership, quarantine, ACK validation, GPU fences and final-image accounting.

### Task 1: reproduce real stage behavior before edits
Use the actual Windows nr_renodx.cpp with controlled Vulkan boundaries (or software Vulkan) to demonstrate that first use/preset/slot changes allocate pipelines/images on the frame thread. Capture a failing behavioral regression, not a source-text assertion. Include startup with Interleaved selected and live off-to-on transition.

### Task 2: background stage preparation
In third_party/mochizuki/windows/src/core/nr_renodx.hpp and .cpp add a preparation API used by ProductRuntime before publication. Prepare selected preset, grade variant, pp/mv pipelines and the requested slot count without submitting GPU commands; keep image layout transitions for the first command recording. Preserve prepared images when a frame temporarily lacks motion; invalidate logical history instead. Enforce readiness so a mismatching native request cannot silently trigger new heavyweight frame-time preparation. Keep non-prepared stage consumers compatible. Test partial construction/failure cleanup, no fake completion, no allocations during valid prepared recording and missing-motion recovery.

### Task 3: runtime selection/admission
In MochizukiNrRuntime.cpp and MochizukiComposition110.hpp derive immutable requested Interleaved resources before EnsureNetwork, include them in NetworkKey and Serves compatibility, prepare them in ProductRuntime constructor on existing builder. Account for reserved resources in VRAM admission. Reject insufficient-budget Interleaved resource-contract transitions through the existing retry path without entering synchronous Drain/ReleasesDone; retain the old runtime so reverting the setting can use it. Prevent current settings from bypassing the selected ready resource key. Cover off-to-on, preset/count changes, rapidly reversed settings, build failure, and temporary missing motion. Existing lastFinished/releaser ownership remains authoritative.

### Task 4: review, build, deliver
Independently review changes. Add the focused stage/runtime regressions to the existing CPU workflow and run its complete committed groups, including allocation/Interleaved/model-selection/settings tests, alongside a clean Windows-target build of only the changed runtime DLL. Update explicit adapted-source provenance if a pinned file changes; do not loosen historical gates. Verify PE architecture, unchanged export ABI/import module sets, source manifest and delivery bytes. Package only necessary file(s) with correct game-relative path. Save exact artifact, private source checkpoint and Notion continuation state. Do not claim real GPU/game acceptance or certainty about the individual blocked Vulkan call.

## Remaining boundary
The native neural runtime can still allocate per-feature temporal images and descriptor sets when the Interleaved network callback first runs. This occurs after the depth-mode message that is absent in both user failures and does not compile compute pipelines. No safe host-only feature preparation API exists; dummy command recording would alter layout/history/ownership. HF3 removes Stage Interleaved preparation from recording, not all possible first-frame costs or every cause of an IPC timeout.
