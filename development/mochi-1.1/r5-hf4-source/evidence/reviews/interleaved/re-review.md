# HF4 Task 2 scoped re-review

Ready. Critical 0, Important 0. Prior Important finding closed.

nr_renodx.cpp:2416–2427 matches both shader mode-0 Trust writer masks (652). When reprojection has no writer and FILL or the Trust debug overlay will sample, it clears the full R16_SFLOAT image to 1.0 before dispatch. Both image barriers retain GENERAL and cover the sole color mip and layer. The compute read/write to transfer-write dependency protects the clear; transfer-write to compute read/write makes the value visible to the inline pyramid, subsequent fill and debug overlay. A unit weight preserves the current increment; step 4 returns and the red overlay contributes zero. Restart with no movement runs none of these readers. Subsequent seeded or steady frames regain the neutral path if previous depth is unavailable; once a confidence writer resumes the extra clear is skipped.

Compared final source/fixture/shader hashes with the review manifest. Inspected the producer/reader checks and the both/fill-only/debug-only/disabled matrix for presets 1 and 2. Existing evidence records four expected failures before the fix, 47/47 Stage cases after the fix, and 25/25 admission cases. No suite rerun or hardware/pixel claim. The updated task report qualifies the preexisting motion-copy allocation fallback.
