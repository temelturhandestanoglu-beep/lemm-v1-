# F5 admission after complete validated target repair

## Problem and the policy being changed

The F5 export shader can reconstruct an invalid target vector from the verified,
current GuideMotion inputs. It validates the exact four donors, mapped raw
evidence, confidence, mask, dimensions, optional depth, weights, finite candidate
and the candidate's RG16F round trip. It writes the candidate and increments
`repairedOnly` only on success. Original invalid counters are intentionally kept.

`LegacyGuideSafety::Gate::Classify` currently returns `InvalidMotion` whenever
the original `invalid` counter is nonzero. This prevents a fully repaired sample
from ever reaching the normal quality and two-sample admission checks. `Publish`
already recognizes complete validated target repair for motion continuity, but
the eligibility decision still rejects it indefinitely.

This deliberately supersedes the 2026-11-15 R4 spec's **no promotion to Ready or
MFG eligibility after repair** rule. That rule was conservative while introducing
the repair boundary. The current producer contract distinguishes a validated
finite reconstruction from zero sanitation and retains the original evidence.
The new policy evaluates the consumed, repaired guide through the existing
quality gates instead of treating its historical target defect as a permanent
admission veto. This is a policy correction, not proof that this condition caused
the user's current game failure or that a physical FPS increase has occurred.

## Narrow admission contract

The original statistics validation runs first and remains unchanged. A nonzero
original invalid count may continue to normal quality classification only when:

- `invalid == invalidTargetMotion == recovery.repairedOnly`;
- `invalidRawMotion == invalidConfidence == invalidMask == 0`;
- `recovery.failedRepair == 0`.

Any other invalid sample remains `InvalidMotion`. Successful reconstruction does
not replace invalid counters, invent evidence, or excuse missing statistics.
The existing quality checks still reject an unreliable share of at least 15%
or a rejected share of at least 98%. Low texture structure alone remains a
diagnostic. Passing these checks classifies the sample as `Ready`; the existing
two consecutive clean-sample rule must still be satisfied before `eligible` is
true. The first admitted recovery sample retains the existing history-reset
behavior. Three bounded continuous samples remain necessary to clear
`continuityReset`.

All current source, generation, epoch, dimensions, sample serial, same-fence
completion, adjacency, delayed-sample age, current-flow validity and scene-cut
rules remain unchanged. A cut, stale or foreign sample cannot borrow the repair
exception. No shader, producer, SDK, motion scaling, quality threshold, wait,
allocation or model setting changes are required.

## Producer evidence and limits

`F5LegacyFlow::Record` obtains the successful current `BuildGuides` view and
records the copy immediately on the same owned command list. The view identifies
the actual post-Uncover input. Statistics are published only after the recorded
frame serial matches a submitted signal on the same completed fence. The owning
Context waits before reusing the next frame's resources; a pending F5 recording
prevents reuse. Resource pointers by themselves are not presented as frame
completion evidence.

The verified 2.3.1 package contains a 24-case software Vulkan recovery run using
the production shader and real FP16 textures. The current F5 copy shader,
F5LegacyFlow producer, TrustMask producer and Vulkan harness match the recovered
2.3.1 files byte for byte. This supports the repair contract and does not replace
Windows/D3D12, proprietary FG or game-hardware validation. The current uploaded
game log has no repair counters, so its exact rejected-guide reason is unknown.

## Scope and acceptance

Product change is confined to `OptiScaler/dlssnr/amd/LegacyGuideSafety.h` after
parent design review. Add a direct-header portable regression and adapt only the
two older policy assertions that explicitly require the superseded prohibition.
Do not change general `lowConfidence` to reset behavior or the parent's routing
work. No commit by the implementing subagent.

The regression must fail on the unchanged header for complete repaired
admission while passing controls for partial/failed repair, invalid raw evidence,
bad counters, cut, source/epoch/size, fence, age, duplicate and current-flow
failure. Preserve original diagnostics in both admitted and rejected decisions.
After approval, run the regression and affected policy/readback/report tests.
No claim of complete FG timing/output-order correctness follows from this fix.
