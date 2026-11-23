# FPS incident — 23 November 2026

User priority: resolve FPS drops across ANR, XeMFG and Daniel before any new package.
Baseline source: `53b9e562554b82da8e551e7a71b0ae05b99b976a`.

## NR motion validity

Implementation: original frame motion pointer now follows the actual `flowValid` result.
This preserves valid-motion frames and all model/quality/pass settings.

Evidence in this task:

- `diagnostics/motion-validity/red`: 16 cases, 7 behavioral failures, compile exit 0.
- `diagnostics/motion-validity/green`: the same 16 cases, all passed.
- `diagnostics/motion-validity/foveation`: 32 existing production-routing cases passed.
- `diagnostics/motion-validity/guides`: 41 existing guide checks passed.
- GCC/UBSan used; unavailable GPU/SDK boundaries modeled. No Windows, GPU, FPS or image comparison run.

## Exact XeFG output-count receipt

Commit `2fd5a1606839b9cabbc4fb16a29818716c775854` replaces the contradictory
before/latest-marker tests with the captured SDK ID and a ledger reset epoch.
Successful, exact status queries can now apply a one-frame warning group or an
empty group without weakening generation telemetry or source/overlap checks.
The captured accepted count bounds the query result. SDK ID zero is valid data.

- RED: `diagnostics/xefg-batch/red`, 25 scenarios, 12 behavioral failures, compile 0.
- GREEN: `diagnostics/xefg-batch/green`, 25/25 passed.
- Missing/late counts can still leave temporary requested counts or already-sent
  wrong markers. Actual proprietary output ordering remains unmeasured.

## DLSSG native-forwarding marker

Commit `bdcdbb83815aac0e4651bdc50376f8bd8c9b1306` captures the original per-call
route intent and moves its existing `dlssg_present()` notification after deferred
submission and local Daniel admission, directly before native Present/Present1.
Locally rejected calls do not consume notification phase. Forwarded native
errors preserve their existing notification, HRESULT and argument behavior.

- Original RED: 22 behavioral failures among 28 scenarios, compile 0.
- The first relocation passed 28 but failed six additional route transitions;
  the per-call intent refinement passed all 34.
- Review added exception propagation and a blocked timeline with pre-existing
  nonzero phase. Final GREEN: `diagnostics/dlssg-marker-boundary/final-green`, 38/38.
- All four final-fixture additions fail against exact baseline LocalPresent for
  premature notification or ordering: `final-review-red` (compile 0).
- ASan and UBSan enabled; fixture leak detection disabled. Vendor/COM boundaries
  remain doubles. This corrects the notification boundary, not its modulo type.

## Existing regressions and independent review

`diagnostics/fps-priority/minimal`: telemetry 93, nonblocking Present 86, Daniel
wrapped Present 22, XeFG admission 75, history hook 46 — all passed. The NR
foveation 32 and guide 41 cases above also passed. These counts represent
different bounded CPU suites, not measured frames or a full CI run.

An independent reviewer found no new P0–P2 defect in the three bounded product
fixes and independently passed seven XeFG scenarios. Its minor blocked-timeline
oracle finding was fixed before the final 38-case run. New tests are registered
in the existing unit workflow. No release number was changed.

## Remaining source boundary

For ANR/Daniel, requested 3x with four real-only groups produces the ordinal
labels real/generated/generated/real. The frame-type error is reproducible;
it is not proof of its driver-latency contribution in this specific game.
The current public bridge does not carry actual per-native-Present output type.

NGX exposes OutputReal and OutputInterpolated resource roles, but the final
Streamline copy/composition selection is not associated with a native buffer,
submission and presentation attempt in this adapter. The required identity is
that exact resource write and output attempt, not a persistent pointer tag,
input frame ID, aggregate count or guessed index. Relevant boundaries:
`Nvngx_FG.cpp`, `Nvngx_FFX.cpp`, `Nvngx_Combo.cpp`, `DanielNgxBridge.h`,
`dlssnr/submission/CommandListProxy.h`, and `wrapped_swapchain.cpp`.

Windows-target product-build verification is being prepared independently of
release/installer workflows. Existing remote Windows CI does exist, but an old
native-depth/WARP result is not validation of these new source changes. Physical
GPU, model image comparison and game frame-time acceptance remain open.

## Investigation rulings

- Preserve the DLSSG frame-type modulo RED. Do not replace missing actual output-type evidence with another ordinal guess or silently disable AntiLag2. Its complete correction is still open.
- Defer producer-fence asynchronous NR optimization while concrete batch/marker defects are addressed. The researched design must preserve current-frame F5 data, full consumer fence, held resources, queue ownership, reuse and resize protection.
- The three-reset CPU replay applies to generic DLSSG (ANR/Daniel), not native XeFG cutOwner routing. Existing replay labels suggesting otherwise are not proof of XeFG behavior.
- No final package or measured-FPS claim follows from these source-level corrections.
