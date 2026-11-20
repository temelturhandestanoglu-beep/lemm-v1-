# Mochi model selection parity

## Goal

Make installer preparation, installed-component readiness, and the engine picker validate the model the unchanged Mochi runtime will actually use. The shipped Classic default must install without a redundant Small model when Classic is available.

## Spec and evidence

The binding runtime contract is `OptiScaler/dlssnr/backend/mochizuki_runtime/LemmylevniSettingsCore.h`, `lemmy_settings.hpp`, `MochizukiNrRuntime.cpp`, and `third_party/mochizuki/windows/src/core/nr_model_paths.hpp`. The external reproduced failure is `/workspace/scratch/6421d6e9d4e7/continuation20/model-prepare/DEFAULT-SELECTION-RED.json`. The frozen validated base is commit `59b2160d596caa6050e85a92b13043108a278688`, tree `3e1563d9f9b9635b20c61072ceb594357b8f7ce8`.

## Architecture

Reuse the runtime's settings parser in C++ rather than introducing another model-name interpretation. PowerShell gets one shared model-selection helper, applied reproducibly through the v20 packaging layer to the pinned baseline installer. Prepare and refresh consume this helper. Keep model discovery, hash validation, and network preference parsing separate: a discovered corrupt Classic must never become a successful Small fallback while runtime would still select that Classic path.

## Tech stack

C++20 runtime/menu; PowerShell installer; Python build/verification runners; existing host compiler and PowerShell 7.4.6 for controlled behavioral tests. Windows PE builds remain a separate gate from model/GPU execution.

## Global Constraints

- Work only in `lemmylevni-model-default`, branch `stabilization/model-default-20`; preserve the frozen `lemmylevni-native-clear` source, package, and evidence.
- Do not modify the runtime model preference/default/quality/resolution, rewrite user INIs, remove feature choices, or weaken model hashes, alias checks, path checks, or package seals.
- Effective `MochizukiInt4 && MochizukiAco` requires Classic plus INT4. Explicit `MochizukiOriginalModel` requires Classic. Otherwise `[Network] Model` decides; absent key/file defaults to Classic when its resolved path exists, and falls back to Small when Classic is absent. Explicit Small/Experimental/unknown model value uses Small. Optimized is a separate preference and keeps Classic as its base.
- The three host flags follow actual `Config::readString/readBool` and SimpleIni value parsing: only `true`/`false` are explicit boolean values; missing, `auto`, or invalid values fall back to ACO=true, INT4=false, Original=false. Inline comments must not be stripped differently from SimpleIni.
- Parser behavior must match the real runtime: case-insensitive names/sections; trim whitespace; strip UTF-8 BOM and semicolon/hash comments; last duplicate Model wins; Old aliases are `CC_SILVER_AARDWOLD`, `old`, `310.8`, `original`; Experimental aliases are `CC_SMALL_FP8_EXPERIMENTAL`, `experimental`; other explicit values use Small.
- Preserve legacy path priority over CC aliases. Preserve the existing optional INT4 preparation behavior. Runtime selection must not depend solely on receipt `available` booleans.
- Resolve both INIs from their actual staged or installed runtime locations, including x86 `OptiScaler64` and partial component updates.
- Engine-menu validation must follow changed Network selection without reading entire INIs or hashing model payloads every rendered frame. Existing explicit refresh remains available.
- Tests execute real changed function bodies. Fake only unavailable model hash/executable/GPU boundaries and label those limits. Literal expected outcomes must be independent of production selection helpers.
- No private Daniel host/model download, change, inclusion, upload, or product ZIP/release. Do not claim full startup, model conversion, GPU, game, or stable acceptance from these tests.

## Review Focus

Selection parity at the discovery boundary; missing versus invalid Classic; duplicate/comment/BOM parsing; partial-stage path selection; engine cache invalidation; patch source hashes and provenance; preservation of existing rejection paths and preferences.

## Task 1: PowerShell installer parity

Ownership: `packaging/v20/` only, including focused new tests and needed pinned baseline fixture. Do not change historical `packaging/h024/` files or `.github/` workflows. Root owns the workflow step that calls the new regression runner.

1. Add focused failing behavior tests using the real v20-patched installer functions and exact default two-INI combination. Preserve the external RED report unchanged.
2. Cover both legacy Classic and accepted Classic CC alias with no Small; default absent Network key; explicit Small and Experimental despite Classic presence; Old missing Classic with valid Small fallback; explicit Original and effective INT4 requirements; ACO-off INT4; malformed/unknown explicit model; BOM/comments/duplicate key precedence; invalid legacy shadowing valid alias; Stage/Game and x86 paths for refresh. Choose compact table cases with explicit expected model requirements/readiness. Assert INI bytes remain unchanged.
3. Add one shared PowerShell network-selection helper and reproducible exact baseline patching for Prepare and L11-RefreshAssets. Determine required models after discovery/recovery can know the effective Classic path. Keep failure-before-target-write and strict hashes unchanged. If presence and verified discovery disagree, fail safely rather than report the wrong runtime model ready.
4. Integrate helper/spec/target identities into v20 build provenance and package verification. Do not edit the frozen package or baseline fixture. Existing alias tests that intend explicit Small must say so in their Network fixture, rather than accidentally relying on the old incorrect default.
5. Run the new RED/GREEN suite and directly affected alias/build-contract tests. Report exact commands, exit codes, case counts, output locations, and fixture boundaries. Do not run the whole CPU/build/installer matrix or commit; the controller integrates and freezes the combined change.

## Task 2: C++ asset picker parity

Ownership: `OptiScaler/dlssnr/backend/NrEngineAssets.h`, a small new nearby selection/cache helper if justified, `OptiScaler/dlssnr/DlssNr_Menu.cpp`, and focused related files under `tests/`. Do not modify packaging or workflows. Do not change runtime Settings/Parse semantics.

1. Extend real VerifyMochi/menu-selection behavior tests and observe the actual default Classic-without-Small failure before fixing it.
2. Reuse the runtime parser and actual resolved Classic path policy for asset requirements. Effective original/int4 flags retain precedence. Preserve pin verification, required shaders, alias validation, and symlink rejection.
3. Connect menu availability invalidation to real Network model selection/path availability at a bounded polling cadence, not only the two Opti flags. No model hashing or full INI reads on every rendered frame. Test preference changes and absence/presence transitions at this real helper boundary.
4. Cover the same interpretation and fallback cases as Task 1 where applicable; tests must catch a return to flag-only validation. Explicit Small/Experimental must not be promoted to Classic simply because it exists. User INIs must stay byte-identical.
5. Run affected real C++ CPU tests under existing harness conventions; record RED and GREEN evidence. No whole CPU/build matrix and no commit; controller coordinates the freeze.

## Task 3: Integration and durable continuation

Controller ownership: this plan, continuity ledger, CPU workflow integration, review artifacts, final source checkpoint and status.

1. Add the Task 1 regression runner to the actual CPU workflow and validate runner/provenance discovery.
2. Review both tasks independently against the diff and actual test evidence; fix any material findings before freeze.
3. Commit the reviewed source as a new isolated revision. Run the necessary new-source CPU gate and relevant production build/package/installer checks; never attribute frozen59 results to the new revision. If a gate remains open, record it explicitly and keep release blocked.
4. Save exact source identity, patch/checkpoint, tests, remaining startup/model/GPU gaps and next commands in the durable continuation record for the already-created 48-hour task. No new product delivery.
