# Task 1 independent C++ review — approved

Base: `56dbca1a27116e3be0d56e6f946ab4a856028c3f`. Worktree: `stabilization/optimized-alias-20`. Scope is the tracked optimized-alias plan, C++ parser/persistence/picker tests, and the authorized menu follow-up. Packaging is reviewed separately.

Decision: **approved for integration and the required source/build/installer gates**. No open P1/P2/P3 findings in this scoped review. This is not full-product, model, GPU or game acceptance.

The final eight reviewed source/test files match `cpp-final-green/results.json` byte-for-byte by SHA-256. Exact reviewed patch and identities are in `cpp-reviewed.patch` and `cpp-review-identity.json`. Packaging is outside this approval.

## Closed finding

### P2 — Model-result comparison silently cleared an implied Optimized choice — ADDRESSED

`MochizukiProfilesMenu.h:80–82` captures the parsed base family through `Updates(options, nullptr)`. An on-disk `Model=OPTIMIZED` therefore becomes canonical `Model=CC_SILVER_AARDWOLD` in the captured document, without an Optimized key. `ResultPreset::Target` changes only host/LUT fields and leaves the network map unchanged, but `ApplyDocument` (`MochizukiNamedProfiles.h:214`) still calls `MenuAdapter::PersistNetwork` (`MochizukiProfilesMenu.h:115`). That calls `Write`, whose `Updates(options, nullptr)` writes the canonical Old name into the INI. The new alias's inferred optimization is then lost.

This affects the normal **Model Sonucunu Göster** comparison button and its return path, not only explicitly loading a named profile. It violates preservation of unrelated settings while using the newly recognized alias. Existing explicit `Optimized=1` does not have this particular loss because the unrepresented key remains in the INI.

Focused evidence: `review-result-preset.cpp` and `review-result-preset.log` in this directory. The probe executes actual `ReadOptions`, `Updates`, `ResultPreset::Target`, `document::Update` and parser functions; the surrounding UI/adapter route was traced statically, not executed in full. Compile and probe exit 0. Observed:

```
before_model=2 before_optimized=1 target_network_unchanged=1 after_model=2 after_optimized=0
```

The fix adds `ResultPresetAdapter`, used only by `DrawResultPreset`. Its persistence check compares the requested Network map with a fresh normalized capture and performs no Network write. The generic `MenuAdapter`, full profile write and `ApplyDocument` transaction remain unchanged. Prepare still validates model/LUT availability before Commit; changed or stale Network requests fail before host/LUT Commit.

Final behavioral tests execute actual Capture/Prepare/PersistNetwork/Commit, ApplyDocument and ResultPreset Target/Restore. They preserve exact INI bytes for an implicit alias and explicit false/true, restore after a newer user-selected Small model without overriding it, reject missing models/LUT preparation and changed/stale Network requests, and retain ordinary full-profile publication-failure and positive-write behavior. Comparison RED was 57 passed/8 failed; final GREEN also adds the newer-user-model restore control.

## Parser, persistence and picker review

- Parser inference follows the final Model when no valid Optimized key exists. A valid explicit boolean takes precedence regardless of order; invalid later booleans do not erase it.
- Defaults, existing model enum values, unknown-value fallback and explicit Small/Experimental families are preserved.
- The focused harness executes actual settings Read/WriteChanges, store transformation, host frame flags, caller network selection and asset readiness logic. CPU/Win32/GPU fixture boundaries are stated.
- Parser RED report matches the frozen56 parser SHA-256 `544830d28675dd49896ea9a0753152cd11f1786b415cf4ac37fb2bd0e7cc35f3`: host 24 passed/17 failed and the Classic-only alias picker assertion failed. Parser GREEN is host 41/41 and all asset assertions passing.
- The full named-profile schema still does not capture Optimized preference; its broader round-trip support is outside this patch's stated scope. The unrelated comparison loss was closed separately as described above.

## Menu follow-up — verified

The production draw block captures the actual `DrawNetwork` return value. The save block updates host Original/INT4 flags only after successful settings persistence and an actual model selection event. It does not infer a selection solely from enum inequality. The unmodified Network widget returns true even for a click on the currently selected item, preserving explicit same-family selection.

The harness compiles real CPU ImGui and the actual draw/save source blocks. It drives real mouse events for same-family Classic and INT4 selections. Four unrelated edit types preserve host flags and missing-Classic Small fallback for both canonical Old and the optimized alias. A rejected model write preserves INI and host flags. Final menu RED had 44 passed/9 failed; the same affected cases pass in final GREEN.

## Final evidence and limits

`cpp-final-green/results.json`: ImGui compile exit 0; host compile/run exit 0; assets compile/run exit 0. Host reports **66 passed, 0 failed**; the asset runner passes the full selection/watch/integrity assertions. All eight reviewed files match the final report's source hashes. The reviewer inspected implementation, extraction bindings, tests and captured evidence, and ran the focused original comparison-loss probe; the full final suite was run by the implementer, not duplicated by the reviewer.

Win32 file publication is a controlled single-writer boundary; ImGui has no graphics backend; device metadata is supplied; the comparison fixture backs one host field and substitutes LUT GPU preparation. Model hash callbacks use owned fixtures. These tests do not execute the Windows product, real model weights/converter, GPU, game or frame generation. The scheduled whole-source gates remain root-owned and pending at review time.
