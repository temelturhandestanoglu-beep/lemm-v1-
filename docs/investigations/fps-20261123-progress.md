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

## Investigation rulings

- Preserve the DLSSG frame-type modulo RED. Do not replace missing actual output-type evidence with another ordinal guess or silently disable AntiLag2. Its complete correction is still open.
- Defer producer-fence asynchronous NR optimization while concrete batch/marker defects are addressed. The researched design must preserve current-frame F5 data, full consumer fence, held resources, queue ownership, reuse and resize protection.
- The three-reset CPU replay applies to generic DLSSG (ANR/Daniel), not native XeFG cutOwner routing. Existing replay labels suggesting otherwise are not proof of XeFG behavior.
- No final package or measured-FPS claim follows from these source-level corrections.
