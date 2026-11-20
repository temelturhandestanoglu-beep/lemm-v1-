# Whole-branch independent review — approved for new-revision gates

## Decision

**APPROVED for source freeze and the required new-revision CPU, build, package and installer gates. No open P1/P2/P3 findings in the reviewed change.** Full product/model/GPU/game acceptance is still open; this is not a release approval.

Reviewed base `56dbca1a27116e3be0d56e6f946ab4a856028c3f`, worktree `stabilization/optimized-alias-20`. Scope is all 12 changed/new source, test and plan files below. No production files, commit or external system were changed by this review. Existing raw evidence was checked; broad tests and builds were not repeated.

## Cross-component findings

1. The shared C++ parser accepts precisely the two intended new spellings as the existing Old family. Implicit optimization follows the last Model only until a valid explicit Optimized key appears. Valid false/true wins in either order, later invalid booleans do not erase it, and absent/unknown/Small/Experimental behavior retains the specified defaults and fallback. Model enum, installed INIs and runtime quality algorithms remain unchanged.
2. The PowerShell matcher adds the same two complete ASCII names to Classic requirements. This agrees with the unchanged C++ picker, which reuses the parser, and the actual host caller mapping. Optimization quality does not require a different base file; explicit Optimized=false still means Classic for these aliases. Effective INT4/ACO and Original priority, legacy-name precedence, missing-versus-corrupt Classic, model pins and path/shader verification remain intact.
3. RenderMenu now records the real DrawNetwork interaction and applies host Original/INT4 flags only after successful settings persistence for that interaction. Unrelated edits preserve independently chosen flags and missing-Classic Small fallback. An explicit click on the already shown family still commits its host choice; the fix does not rely on enum inequality. Failed publication leaves INI and flags unchanged.
4. The independently found comparison-button P2 is addressed in a comparison-only adapter. Target/Restore still use real Capture, Merge, Prepare, Commit and undo ordering, but do not rewrite Network. The requested normalized map must match a fresh normalized capture, otherwise no host/LUT commit occurs. This preserves alias bytes and optimization, including a newer user Network choice made while comparison was active. Generic full-profile persistence, validation and publication-failure behavior are unchanged.
5. New tests enter the existing CPU workflow through the existing runner. They bind actual production methods/statements and the real CPU ImGui Network widget, with literal expected outcomes. Existing unknown-model, tamper, schema, missing-file, symlink and host-priority negatives remain. The packaging helper pin matches its exact current bytes; target patch descriptors and historical installer/INI fixtures are unchanged.

## Evidence checked

- Parser RED: host 24 passed/17 failed; Classic-only alias asset assertion failed. Parser GREEN: host41/41 and assets pass. These are successive stages, not additive final coverage.
- Menu RED: host44 passed/9 failed, with model selection and write-failure controls passing. The final tests preserve host flags for four unrelated edit classes with both canonical Old and an Optimized alias.
- Comparison RED: host57 passed/8 failed. The final suite additionally checks restoring after a newer user-selected Small model.
- Final C++: host66/66, assets pass, real ImGui object compile0 and host/assets compile/run0. Every source hash recorded in the final C++ result matches the reviewed working files. Report SHA256 `200f02d751d0e05409a5783e52970ca94154bc688058cd168ccec7b58a967ef6`.
- Installer RED73/79 → GREEN79/79, identical ordered expected specifications. The six failures are all new alias cases; previous70 cases remain passing. GREEN case processes exit0 and assert actual expected application failures, INI byte preservation and live-game byte preservation. Report SHA256 `54f435ac4e5236c66728817030f0f280c34042f5e7abec31551d15965ae1304f`.
- Existing model filename suite16/16 and builder11/11 are recorded in the focused logs. The independent installer review verifies RED helper=frozen56, GREEN helper=current pinned bytes and unchanged other patched script identities.
- `git diff --check` passes. Final C++ independent review is approved, with its earlier comparison P2 explicitly retained and closed. Its reviewed patch SHA256 is `ea8da71a64f57ff6f0f27ac88629089c8a4eb2222b0d035741a1bd2d14dce673`.

## Remaining acceptance boundaries

The tests are Linux CPU/PowerShell fixtures. Win32 attributes and publication use controlled single-writer I/O; CPU ImGui has no graphics backend; device metadata is supplied; one captured host field and LUT preparation are fixture-backed; real model hashes are substituted for owned sentinels. They do not prove genuine optimized-weight generation, full Windows product startup, Daniel host/Evaluate/frame presentation, RX9070XT game behavior, FPS or visual quality.

Ordinary named profiles retain their existing schema, which does not capture Optimized preference. Full profile capture/apply can still canonicalize an implicit-only alias; this separately declared behavior is not claimed fixed or validated as a full preference round-trip. The repaired comparison path is distinct. Root must preserve this limitation in product acceptance and continuation records.

Same-source full CPU, six clean PE builds, sealed internal package, applicable installer matrix and exact reconstruction are root-owned gates after freeze. Frozen56 results must not be relabelled as new runs. No product ZIP/release is authorized by this review.

## Exact reviewed identity

Combined source diff SHA256 `a83c8ccc619266b5ebd53c20a9ba307f5196b9f2570be28ac9e2ca088d9f3cbe`. The definition is the full-index tracked diff from the base followed by sorted full-index untracked file diffs against `/dev/null`. Exact bytes are saved in `whole-branch-reviewed.patch`; machine-readable identity is `whole-branch-review-identity.json`. New commit identity is intentionally absent until root freezes these bytes.

| Path | Status | SHA256 |
| --- | --- | --- |
| `OptiScaler/dlssnr/DlssNr_Menu.cpp` | modified | `20e4e40b878cbe5abf04c432da4f9bc2a218de2ff7288fb2985a396a648c6c6c` |
| `OptiScaler/dlssnr/backend/MochizukiProfilesMenu.h` | modified | `ccbb4b4a21b9e615b2bd1fb77bfdee39a53c239230e048bc75b33c3640d350d0` |
| `OptiScaler/dlssnr/backend/mochizuki_runtime/LemmylevniSettingsCore.h` | modified | `f8ff008d7ef8e190c1615be6fabdd7651ffec65fee05fdb59188fe73c7260688` |
| `docs/superpowers/plans/2026-11-20-optimized-model-aliases.md` | new | `1ffd86d0a68a82e606756cf9346f95b26520385d969b4d3d8749d20dcd3aa349` |
| `packaging/v20/installer-model-selection.patch.json` | modified | `b2b84d278d32e59a4e5be3720159be010c7ebea706b692c4482e7ac15f7c3095` |
| `packaging/v20/installer-model-selection.ps1` | modified | `1fd59396e6afee49e4271ff9b4317713974d71d71d2f1768cdb7e15421a8a1ed` |
| `packaging/v20/test_model_selection.py` | modified | `10068d42975406398fbf0cf617a77a90040d363d96bcf3a8652345e999fd707c` |
| `tests/mochizuki_model_alias20.cpp.in` | modified | `dc779050dd59ddbe75db96ba5d0177684d8d714f8088f6593a5fa95a087cb9d3` |
| `tests/nr_engine_assets.cpp` | modified | `a734bf3041a02877e1386932233c758e6e9953828e773acb55462bc4ddd1b3eb` |
| `tests/optimized_alias_menu_flags.cpp.in` | new | `69efb0dd6d9696f0111d299efb5478b6b85826e36936131c9757776960bcd57b` |
| `tests/optimized_alias_profile.cpp.in` | new | `42723b9d43013c920d9c5b3caaaf80c2f612df3817daf0ff1ecd020bae351364` |
| `tests/test_mochizuki_model_alias20.py` | modified | `ac5ffbf0f005584532a69ed18bec5d53019a6c4345e652f6fc98785400ecd794` |
