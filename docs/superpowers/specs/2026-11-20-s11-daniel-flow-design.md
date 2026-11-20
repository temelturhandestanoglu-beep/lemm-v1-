# S11: Daniel option, Present and retirement boundaries

Baseline: S10 `c6f254edc4bef8463abd5645ff9686f2149911d9`.

The user's request authorizes continuing tests and fixing demonstrated Daniel MFG failures. Three CPU reproductions execute production bodies and fail on the baseline; they do not establish vendor GPU behavior.

## Required behavior

1. D3D12 Dispatch succeeds only after its required DLSSG/Reflex option transaction succeeds. Failed enable, multiplier change, Reflex, or overlapping setters stop frame preparation and use the existing error pause/off path. Publish the accepted interpolation count only after a successful transaction, inside its existing setter gate. Preserve 2x through 6x success and reactivation after error.
2. DO_NOT_WAIT must not block on the internal FG mutex. A busy foreign owner, including operation label 2, returns WAS_STILL_DRAWING without native Present or frame preparation. Same-thread ownership is distinguishable from a shared operation label; ordinary blocking Present and TEST probes retain their behavior.
3. Daniel shutdown, swapchain retirement, and direct release must retain local resources until the required SDK off succeeds. Checked callers report false on refusal and allow retry. Destruction quarantines helpers if retirement cannot be proven. Existing guide retirement/fence behavior remains intact.

## Boundaries and exclusions

Preserve NR, XeMFG, ANR, F5, default settings, host hash/ABI rules, and sticky native Evaluate failure policy. Source inspection cannot prove first natural Present precedes native Evaluate; this remains an explicit vendor runtime acceptance item. No vendor DLL, installer, or private schema is redistributed. WARP is native Windows software rendering, not physical Radeon/Daniel MFG validation.

## Acceptance

Record baseline failures and post-fix successes with source hashes. Run the actual CPU workflow and the newly added behavioral groups, build affected Windows binaries, and obtain an independent final source review. Separately attempt exact-production swapchain binding on native Windows/WARP, recording external fixture boundaries and the workflow run identity. Preserve failures and environment gaps in the evidence.
