# FG reliability — 2.2.0-candidate.2

## Goal and authority

Mustafa requests an audit and fixes for ANR, Daniel MFG and XeMFG across old/new game routes, with latency, stutter and visual errors considered, a new full package and complete source, and a durable project record. This authorizes isolated implementation, verification and candidate delivery. Routine implementation choices need no additional confirmation. Candidate status is essential: Linux fixtures and Windows cross-builds cannot establish universal game compatibility or physical input latency.

## Baseline

Start from `87b0117996af4d554af94d0f34100e7b149f07fc` (tree `0af5dbe7974e2de4829b6801996bbb666042caa4`), including the subsequent transactional XeFG rollback and secondary-window fixes. The prior shipped candidate.1 was `6746634143d6690866a6d5a352a854d1686fe65a`. Preserve both historical evidence sets; neither is fresh candidate.2 verification.

## Confirmed defects and contracts

1. **Shared ANR/Daniel guide handling.** DLSSG's process-wide HUDless format array rejects every later HDR/new-format resource and survives provider recreation. Format tracking must belong to the provider/context, request a transition when needed, and allow fresh resources after rebuilding without admitting incompatible resources before the transition. Streamline explicitly identified resource frames that have aged out of the collector must be rejected, rather than relabelled as the current frame. Preserve tracked late frames and the existing unscoped legacy-tag route. Token zero is a valid modern ID; distinguish it from absence at the call boundary where needed.
2. **XeFG failed state changes.** A failed/absent SDK disable, or an ambiguous failed enable, must not permit an ordinary display call to reach a potentially enabled SDK with rejected or stale inputs. Keep context-bound present-safety evidence separate from generic admission flags. Refused cleanup/reset must not erase uncertainty. A confirmed disable may permit real-only forwarding; actual new context creation resets this evidence. Cover normal, inactive/paused, dynamic 1X, rearm and DO_NOT_WAIT paths with the existing ownership rules. Return `DXGI_ERROR_WAS_STILL_DRAWING` on unsafe display calls; do not claim a visible successful frame. Do not add GPU-idle waits or replace proxy objects outside existing transactional retirement.
3. **XeFG latest-status attribution.** A same-owner `DXGI_PRESENT_TEST` can overwrite the SDK status between a real Present and its status query. Invalidate such an observation, including overlap in either order. Preserve flags/results and TEST's lack of frame/history advancement. Do not turn a probe into a frame. Reuse a small ownership-scoped observation mechanism; do not serialize native display calls with a new blocking lock. Unrelated secondary windows must not invalidate the owner's sample.
4. **Optional menu work on nonblocking calls.** The optional overlay stage currently takes a blocking mutex and can wait on render resources after a DO_NOT_WAIT call has passed earlier try-locks. Skip this optional overlay stage for DO_NOT_WAIT. Preserve the existing preceding NR/source processing, source ownership, and native Present arguments/result. This closes the menu-stage wait; it does not certify all legacy bridges, NR work, drivers or telemetry as fully nonblocking.

## Boundaries and compatibility

Keep the current API/architecture gates. No new Vulkan/OpenGL/D3D10 Daniel backend is implied. No invented motion/depth for games without valid guides. Record implemented native D3D12, D3D9/D3D11 bridge and x86 host routes separately from experimental final-image routes and unsupported routes. Same-source DO_NOT_WAIT redispatch and its watchdog remain an investigation unless a valid failing expectation is established; do not undo one-dispatch-per-source based only on an incomplete fixture.

Keep ANR B20, XeSS 3.0.2, XeFG 1.3.1.78, XeLL 1.3.2.10 and MFG Unlocker 1.7.1 pins. Preserve user NR Fast/Interleaved choices, models, INI files and Daniel configuration. Do not reset working settings to make tests pass.

## Release and Daniel setup

Release identity is `2.2.0` / `candidate.2`. Deliver a fresh full package, complete Git-backed source archive, verification report and evidence. Build all six produced PE roles from the same clean frozen commit; run the release CPU workflow and targeted new regressions, installer preservation/update checks (including candidate.1 to candidate.2), and complete source restoration.

The user's original `NeuralHub_v0.10.0-pre.1.zip` was recovered: 46,927,379 bytes, SHA-256 `0c6f9a8a517fe3a09a9501333de046319a7ec9641eaabeaca5f827b0f6df170e`. It contains the vendor Windows installer. Include it unchanged as an optional companion inside the full package, with explicit setup instructions. Do not run it in Linux, silently install it, claim the private host/model was executed, or label the host as installed/bundled directly. Do not include private model data or the vendor binary in the Git source tree. Verify its exact hash and retain provenance in build metadata.

## Evidence and persistence

For every fix, demonstrate the original defect with actual production bodies and controls, then green verification including opposite and failure paths. Repair only relevant stale fixture extraction without changing the production behavior to satisfy a fixture. Final review must inspect the integrated source and source-bound release evidence. Preserve source/deltas and evidence durably, append the current state and truthful remaining limits to Notion. No physical-GPU, every-game, measured-latency, ghosting-free or stable-release claim without that evidence.
