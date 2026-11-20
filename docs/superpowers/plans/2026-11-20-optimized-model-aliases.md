# Optimized model aliases in the OptiScaler host

## Goal and evidence

Recognize Mochi's `CC_SILVER_AARDWOLD_OPTIMIZED` and `OPTIMIZED` Network Model spellings in the integrated OptiScaler path. Current frozen source `56dbca1a27116e3be0d56e6f946ab4a856028c3f` maps these explicit names to Small in both the host runtime and its asset picker; standalone Mochi maps them to RuntimeConfig network 3. The integrated caller supplies network explicitly, so this is a standalone/host compatibility gap, not evidence of a picker/runtime disagreement in the frozen source. The first scheduled task's older-source candidate is evidence only and must not be blindly applied.

## Contract

- Work only in `lemmylevni-optimized-alias`, branch `stabilization/optimized-alias-20`; preserve the frozen56 source and its evidence.
- Both explicit aliases select the existing Old/Classic model family and request optimization by default. Do not add/reorder model enum values or change the installed default INIs.
- A valid explicit `[Network] Optimized` boolean remains authoritative, including false, regardless of whether it appears before or after Model. Existing accepted Network boolean spellings and last-valid-boolean behavior remain unchanged. Invalid values do not erase a prior valid choice.
- With no valid explicit Optimized key, infer optimization from the last Model value only; a later Old/Small/Experimental/unknown Model must not retain an earlier alias's implied optimization. Missing Model still defaults to Old with the existing optimization default.
- Preserve existing host Original/INT4/ACO precedence and RDNA3 behavior. Preserve missing-Classic -> Small fallback and all model pin, path, shader and alias-integrity checks. Explicit Small/Experimental remain their existing families even if Optimized=true.
- PowerShell Prepare/Refresh need the Classic base for either alias when Classic is present, and retain the same missing-family fallback and host overrides. They need not interpret optimization quality to choose the base file.
- No private Daniel/NeuralHub host or model download, mutation or upload. No product ZIP/release or stable/game/GPU claim.

## Task 1: Actual C++ parsing, settings persistence and picker behavior

Owner: C++ implementer. Allowed: `OptiScaler/dlssnr/backend/mochizuki_runtime/LemmylevniSettingsCore.h`, the narrowly scoped model-flag commit in `OptiScaler/dlssnr/DlssNr_Menu.cpp`, the comparison-only persistence path in `OptiScaler/dlssnr/backend/MochizukiProfilesMenu.h`, directly relevant existing tests under `tests/`; a focused new CPU test/runner if needed. Do not edit packaging, workflows, or this plan. Inspect caller selection, settings write/read, profile validation and menu consumption before editing; report any contract conflict rather than changing unrelated paths speculatively.

1. Add independent literal-expectation regression tests and observe failures on unchanged56 production code. Cover both aliases, mixed case/comments/BOM, explicit true/false in both orders, invalid and duplicate values, last Model wins, missing Classic fallback and existing default/Small/Experimental behavior.
2. Implement the smallest parser change using the existing Old family and optimizedWanted preference. Test real parser/read/store/selection functions, not a copied implementation. Exercise actual caller mapping where practical, labelling mocked GPU boundaries.
3. Replace the previous picker regression that intentionally characterized the long alias as unknown with new explicit alias readiness requirements; retain an unrelated unknown-value negative case. Cover aliases with Classic only, missing Classic fallback, integrity failure and existing INT4 override.
4. Run directly affected tests and preserve RED/GREEN logs. Do not run the whole gate set or commit. Provide a focused independent review package and fix material findings.

### Confirmed menu follow-up within Task 1

Read-only inspection found that any successful `WriteChanges` applies `ModelFlags(lemmy.model)` even for an unrelated warmup/fast/edge edit. With canonical Old or a newly recognized alias but no Classic file, this can force Original=true and suppress the existing Small fallback. Root authorized a narrow fix: track an actual DrawNetwork selection interaction and commit host model flags only for that interaction after persistence succeeds. Preserve explicit same-family model selection and do not rely only on enum inequality. Failed writes and unrelated settings edits must leave both host flags unchanged. Add actual production-block RED/GREEN tests. Named profiles retain their existing schema, which does not capture the Optimized preference; full profile capture/apply round-trip of that preference remains a separately recorded limitation.

### Independent-review P2: comparison button must preserve Network bytes

The review probe reproduced an implicit Optimized alias losing optimization through `Capture -> ResultPreset::Target -> ApplyDocument -> PersistNetwork/Write`: Target changes only host/LUT, but full Network serialization canonicalizes Model. Fix only the result-comparison Target/Restore path using a narrowly scoped adapter/mode that avoids Network persistence when requested Network equals the fresh normalized current Network map. Reject an unexpected Network difference. Keep model/LUT Prepare and transactional Commit ordering. Keep ordinary named-profile full-write and write-failure behavior unchanged; do not globally replace profile persistence with WriteChanges, expand its schema, or skip generic ApplyDocument validation. Exercise real comparison Target/Restore, alias bytes and effective preference, model/LUT rejection, unexpected Network changes, and ordinary profile write failure. The failed review probe and fix evidence must remain in the handoff.

## Task 2: Prepare and component Refresh parity

Owner: installer implementer. Allowed: `packaging/v20/` only. Preserve historical installer sources, baseline fixtures and shipped INIs; no workflow edits.

1. Add focused real Prepare/Refresh cases with explicit expected readiness/model requirements and observe RED on unchanged helper.
2. Add only the two accepted Optimized spellings to the Classic-family requirement, preserving case/ASCII rules, true/false host parsing, file-presence/fallback policy, hash pins and source precedence. Keep INI bytes unchanged.
3. Update the helper's exact provenance pin and any derived builder pin through the existing procedure. Do not loosen sealed input/output verification.
4. Exercise both aliases with Classic only, accepted CC Classic alias, missing Classic with valid Small, retained corrupt Classic, host INT4 requirement, independent staged/live INIs and x86 root. Use compact meaningful cases; don't multiply identical permutations just to increase counts.
5. Run focused selection, alias and builder tests; save RED/GREEN evidence and independent review package. No whole CPU/build/installer run and no commit.

## Task 3: Integration and new revision gates

Root owns the plan, `.superpowers` coordination ledger, workflow additions if a new test runner needs one, commit and final evidence.

1. Review both independently, fix real issues, and verify exact combined source before committing a new revision.
2. Run the actual CPU workflow, six clean Windows PE builds, sealed internal package and applicable installer matrix from the new revision. Preserve old56 records as old56; never relabel them. Label all fixture/CPU/WARP/model/GPU boundaries accurately.
3. Save the next isolated private GitHub source/evidence checkpoint with exact reconstruction and readback identity; keep source and hosting commit IDs separate. No default-branch/workflow/release change on the checkpoint branch.
4. Update Notion and the already-created task with exact source, remaining acceptance gaps and current work ownership. Do not recreate the task or change cadence.

## Review focus

Explicit-user-preference precedence independent of line order; no stale implied optimization after duplicate Model; real host network selection, file-family parity and missing/corrupt distinction; no changes to defaults or existing named-profile contracts; patch provenance remains exact.
