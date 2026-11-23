# NR motion validity — bounded correctness fix

## User goal and priority

Mustafa reports continuing FPS drops in 2.3.1 and the same symptom with ANR,
XeMFG and Daniel. Resolving the FPS problem precedes all new features and any
new installer/release. Preserve full image resolution, the selected model,
actual model pass count, and existing valid temporal inputs. Do not give the
user a test/log collection assignment. CPU tests are not game/FPS validation.

## Confirmed defect and scope

Released source `53b9e562554b82da8e551e7a71b0ae05b99b976a` creates the NR
`AmdPreSr::Frame` with a non-null motion allocation even when `flowValid` is
false. This allocation may contain only the cleared placeholder. The backend
uses pointer presence to enable temporal processing. The foveation-specific
guard does not cover the unfoveated path, and warp fallback restores the
unfiltered original frame. Consecutive invalid-flow frames can have reset=false.

This change corrects input validity. It does not establish that this defect
caused the observed sustained FPS drops or that those drops are fixed.

## Approaches and decision

- Gate the original frame's motion pointer on the actual `flowValid` result.
  This covers the normal path and every fallback while preserving valid motion.
- Add separate guards to every foveation branch: duplicates the invariant and
  leaves future fallbacks exposed.
- Gate motion on FG quality eligibility: rejected because valid computed motion
  and FG confidence are different contracts.

Implementation decision: use the first approach; retain the existing foveation
guard if removing it would need unrelated cleanup. The user's authorization is
to fix the software, not an agreement that this is the FPS root cause.

## Required behavior

1. `flowValid=false` yields a null NR motion input even when storage exists.
2. A second invalid frame with reset=false remains non-temporal.
3. Normal, foveated, warp-refused and unsupported-foveation routes obey the same
   invariant.
4. `flowValid=true` preserves motion even if FG eligibility is false.
5. Colour, dimensions, depth validity, reset reasons, model and pass settings
   retain their existing behavior.
6. No quality gate, frame-generation reset rule, synchronization, ABI or version
   label changes belong to this patch.

## Evidence and release gate

Tests must execute extracted current production statements and the backend's
actual temporal-input expression, using doubles only at unavailable GPU/runtime
boundaries. Observe a behavioral failure before the one-line correction; then
run the relevant existing foveation and guide-conversion regressions. Preserve
red and green outputs and source hashes. No installer is authorized by passing
these CPU tests. The larger FPS issue remains open pending its own causal and
performance verification.
