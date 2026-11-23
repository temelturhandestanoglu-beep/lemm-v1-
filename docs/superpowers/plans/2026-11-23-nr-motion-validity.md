# NR motion validity implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. Execute the bounded task with a failing behavioral regression before product edits.

**Goal:** Prevent an invalid allocated motion texture from being presented to NR as valid temporal input.

**Architecture:** Gate the original `AmdPreSr::Frame::motion` assignment on the existing `flowValid` result. All normal and foveation fallback paths inherit that validity. No reset-policy or synchronization change.

**Tech Stack:** C++20, Python test runner, GCC/UBSan production-fragment fixtures.

**Spec:** `docs/superpowers/specs/2026-11-23-nr-motion-validity-design.md`

## Global constraints

- Baseline: `53b9e562554b82da8e551e7a71b0ae05b99b976a`.
- Full resolution, selected model, actual model passes and valid motion remain unchanged.
- Use `flowValid`, never FG `lowConfidence`/`lastMfgEligible`, for NR motion presence.
- No new package, version bump or claim of measured FPS improvement.
- Preserve red/green evidence; do not change production behavior merely to satisfy a fixture.

## Review focus

- Consecutive invalid frames whose second reset flag is false.
- Foveation off and unavailable, where the old foveation-only guard is bypassed.
- Foveation warp fallback that returns the original frame.
- Valid motion with low FG confidence, which must stay temporal.
- Valid captured depth versus synthetic depth and unchanged colour/size/reset data.

## Task 1: Correct the shared NR frame input

**Files**

- Modify `OptiScaler/dlssnr/amd/PresentExperimental.h` at the original `AmdPreSr::Frame f` construction.
- Create `tests/test_nr_motion_validity.py` and a fixture only if one improves readability.
- Reuse existing `tests/test_foveation_present.py` and `tests/test_mochizuki_guides_155.py` for integration coverage.

**Interfaces**

- Consumes existing `flowValid`, `AmdPreSr::Frame`, foveation routing and backend temporal predicate.
- Produces no new runtime API; only correct nullability of `Frame::motion`.

- [x] Extract and execute the actual frame-construction and routing statements. Assert literal expected motion/null results for the review-focus cases and unchanged valid-frame fields. Include the actual downstream temporal predicate rather than copying a second implementation of the production decision.
- [x] Run `python -B tests/test_nr_motion_validity.py --out <evidence>/red`; expect behavioral failures for invalid-flow normal/fallback cases, not a compilation/environment error.
- [x] Change the original assignment to `f.motion = flowValid ? motion.Get() : nullptr;`.
- [x] Run the same test to `<evidence>/green`; expect all cases passing with UBSan enabled.
- [x] Run `python -B tests/test_foveation_present.py --out <evidence>/foveation` and `python -B tests/test_mochizuki_guides_155.py --out <evidence>/guides`; inspect every result. Any unrelated environment error must be stated separately.
- [x] Review the diff, record exact evidence paths/source hashes and commit the bounded change. Leave the overarching FPS incident open.
