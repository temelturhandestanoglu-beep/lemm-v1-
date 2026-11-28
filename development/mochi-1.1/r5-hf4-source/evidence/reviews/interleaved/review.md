# HF4 Interleaved review

Verdict: changes requested. No critical issues. One important shader-input issue.

With NR_IL_FILL=1, NR_IL_VTRUST=0, NR_IL_BOX=0 and NR_IL_TRUST unset, submit a first valid-motion frame without depth and a second valid-motion frame with depth. The second stage call seeds slot 1. The previous-depth gate at nr_renodx.cpp:2353 correctly suppresses comparison, but mode 0 has none of the four Trust-writer flags (mask 652). FILL remains enabled at nr_renodx.cpp:2403 and 2465. Both shader variants then read an unwritten or previous-frame Trust in the level-1 producer and fill pass (il.comp:431,485,632 and il0.comp:236,290,427). Gate all readers consistently on a current Trust producer, or establish a neutral Trust when no writer runs. Include debug=1's Trust visualization when considering readers. Verify both presets with this flag combination and a no-depth to depth transition. Fixtures marshal commands, not pixels.

Minor: for accurate qualifications, nr_renodx.cpp:2035-2050 can allocate a motion-copy image when the direct sampled motion view cannot be acquired. This predates HF4. Prepared IL-resource evidence applies to the normal native sampled-motion path. Physical Windows/GPU execution, real shader pixels, timing and upstream neural feature-allocation behavior were not independently exercised.

The same-field Covers compatibility, persistent allocation key, seed callback reset and warmup suppression, initialized-slot bound, two-bank clearing, normal ring rotation, capacity-relative pack geometry and preparation ownership agree with the specification on inspected normal paths. Task report and source, fixture and shader identities accompany this review.
