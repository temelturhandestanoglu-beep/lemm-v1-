# Lemmylevni 1.3.7 implementation plan

User approved implementing useful compatible upstream fixes, automatic root nvngx_dlssnr.dll detection, faster installation, extensive tests and full 1.3.7 package. Baseline: affa3ee86b869379197640ebcc517d9d1a8dbf4f (1.3.6). Independent source/package copies protect 1.3.6.

## Global constraints
Preserve Mochizuki-only NR, existing NR provenance/lifetime checks, x86 proxy to x64 host, Turkish UI, rollback/receipts and full SHA verification. Existing explicit model selection takes precedence; reusable validated models must not be needlessly rebuilt. Automatically detect nvngx_dlssnr.dll in the package root before asking for a model. Never search the whole disk or silently trust unvalidated model output. Model bytes stay outside the released archive. NR-off/MFG-only must not demand a model. Retain MFGUnlocker 1.7.0, XeFG 1.3.1.78, XeLL 1.3.2.10 and FlipQueue=off unless evidence justifies a change. Do not import entire upstream forks or replace custom NR host. No Windows/GPU execution is available: report source/build/CPU/filesystem checks separately from game stability.

## Tasks
1. Installer autodetection and measured safe performance improvements. Add behavioral regression tests using the real PowerShell installer with fake closed model-tool boundary only. Preserve rollback/tamper/ownership checks. No broad shared hash cache. Record fresh benchmark measurements with exact scope.
2. Port bounded upstream fixes after local review. Prioritize Reflex markers, XeLL/Anti-Lag device ownership and sleep/marker duplication, Vulkan device shutdown, linker COMDAT identity. Evaluate other patches with dependency/risk matrix; defer broad interop/Vulkan/HUD rewrites without hardware proof. Add meaningful tests for changed decisions/lifetime where feasible; full host clean build required.
3. Update version metadata/docs/manifests to 1.3.7. Clean host/runtime/replay builds; fresh existing and new Python/native/PowerShell filesystem/component/model/language tests. Verify produced PE identity, package/source consistency, joiner hashes and archive CRC. Independent final review; fix blockers. Package full/source/test evidence/checksums and split download files. Persist outputs and present precise changes and limitations.

4. User-added colour stability task: automatic source-colour-conditioned paired log-chroma estimator, bounded immutable reference bank, same-frame luminance-preserving application, optional preferred-tone recapture. Defaults enabled on supported SDR owned Present paths; exact off/NR-off/route-colour-zero bypass. No model retraining, image-history blending, downscaled NR or HDR guessing. Actual shader software Vulkan and CPU/admission/ABI/lifetime tests, explicit source/build/game limitations. See `docs/release-137-colour.md` and task-4 report.

## Preflight / interfaces
| Area | Owner | Decision |
|---|---|---|
| installer assets/transaction + test fixtures | Task 1 | Production PowerShell remains authoritative; model selection only before extraction; output pins unchanged. |
| core lowlatency/reflex/Vulkan/linker | Task 2 | Local adaptations only; existing lifetimes and source identity preserved. |
| version/manifests/generated artifacts | Task 3 | Refresh only after implementations; tests use refreshed real package. |
| shared tests/package snapshot | controller | Agents do not edit staged production package. One implementation agent at a time. |

## Authorized workflow rulings
User has approved scope and asked to execute; no new approval pause is necessary. Cloud SDD scripts were unavailable as skill resources; equivalent brief/diff/ledger files are maintained manually. Repository copy retains untracked licensed source assets; final source manifest includes required files, excludes caches/toolchain. Review evidence must be reproducible. Performance claims use measured scope only.
