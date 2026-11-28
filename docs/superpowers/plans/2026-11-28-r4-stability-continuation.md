# R4 stability continuation implementation plan

> For agentic workers: use superpowers:executing-plans for integration and superpowers:requesting-code-review for independent review. Existing authorization is to continue and complete the work.

**Goal:** Finish and deliver the narrowly corrected R4 product with reproducible validation and current transfer records.

**Architecture:** Integrate the two recovered, tested source commits into an isolated R3 worktree. Keep the published R3 package, pristine source and all earlier evidence unchanged. Freeze the reviewed combined source before release builds and fresh package validation.

**Tech Stack:** C++20, Vulkan, D3D12/XeFG, Python, PowerShell, pinned Clang/MSVC/Windows SDK cross toolchain and software Vulkan.

**Spec:** `docs/superpowers/specs/2026-11-28-r4-continuation.md`.

## Global constraints

- Source base `b0d0fde51ccbe7d0bfa90487f0103cf7288f4849`; product 1.1, release `base-r4`, numeric product version `1,1,0,4`; upstream update/file version remains unchanged.
- Preserve 1.04 Mochi + XeMFG reference, Daniel and protected dependencies; retain F5 and official optimized INT4.
- No new provider, default route/model change, resolution reduction or widened lifetime/wait safety policy.
- Never count historical or rejected attempts as fresh R4 success; no physical GPU/game claim without execution.

## Review focus

1. Exact ACO explicit alias precedence and scoped Sources must remain intact; original 12-binding hp layout, binding11 and 128-byte push range survive cold capture and warm import.
2. Reset state must belong to the exact presentId through ring reuse and both API input orders; adjacent frames must not consume each other's reset.
3. Both mandatory guides must have exact history identity for lag1/2. Distinguish missing guides from allocation failure and preserve game-requested reset.
4. Optional HUD/UI arriving after constants is not covered merely by mandatory-guide success; review the official contract and record the demonstrated scope.
5. Final release and rollback must identify exact binaries, settings, protected payloads and model inputs, with sufficient disk capacity and no stale R3-only labels.

## Task 1: Integrate recovered corrections

Files: `third_party/mochizuki/windows/src/core/nr_pipeline_binary.hpp`, `third_party/mochizuki/windows/src/pe/nr_asi_hudcap.cpp`, `provenance/mochi110-upstream.json`, `.github/workflows/birim-testleri.yml`, and the regression files named in commits `10fdae7` and `8c28060`.

- [x] Recover and verify pristine R3 source/history and package bytes.
- [x] Read original RED/GREEN evidence and check production/test hashes.
- [x] Import and cherry-pick the two commits without changing the prior workspaces; merge both provenance entries if needed.
- [ ] Run current source provenance, ACO pipeline and XeFG reset regressions on the combined source. Expected: exact native carrier on cold/warm paths; original 28 reset scenarios plus the reviewed reservation/callback/deferred-copy regressions.
- [ ] Independent review of production code and test boundaries; resolve any demonstrated correctness issues with their own RED/GREEN evidence.

## Task 2: Bind release identity and current recovery documentation

Files: `OptiScaler/resource.h`, `packaging/v110/{build,finalize,recipe,test_historical_contracts}.py`, current release documentation under `docs/releases/1.1/`, and transfer document/tooling under a current recovery directory.

- [x] Apply the already prepared R4 version diff; retain the separation from upstream file/update version.
- [x] Replace stale package recovery instructions with R4-aware durable source-chain instructions. Preserve historical files and old artifacts.
- [ ] Run historical/version and recovery validation contracts; verify a clean source tree after commit.
- [ ] Freeze the final revision, tree, complete file inventory and tool/input identities.

## Task 3: Build and validate the frozen source

Inputs: frozen Task2 source, verified R3 package, pinned 1.04 donor/model/helper inputs and task-local toolchain environment. Outputs: independent build/test receipts with exact source and input hashes.

- [ ] Run every committed CPU workflow group with explicit sanitizer environment; record any disabled environmental capability.
- [ ] Run shader/software Vulkan/readback supplements plus real-package ACO contract.
- [ ] Clean-build all three owned DLL targets (core283, native42, NR7 translation units) without mixing old object files.
- [ ] Verify exported binary/version identities, production provenance and protected dependency bytes.

## Task 4: Package, upgrade and rollback

Files: existing `packaging/v110` product assembly/installer/lifecycle tools. External runners take explicit current roots instead of baked-in prior session paths.

- [ ] Assemble the full sealed R4 package using the verified 1.04 baseline and unchanged required model/runtime inputs.
- [ ] Exercise actual R3 install, R4 upgrade and exact R3 rollback; compare complete installed file inventories.
- [ ] Run complete installer and active-Mochi lifecycle matrices with expected rejection codes. Check retired option cleanup and preservation of user-modified files.
- [ ] Finalize ZIP, verify every member/CRC/hash, then run merge tests for complete, existing-correct, missing, corrupt and conflicting archives.
- [ ] Independent final audit binds successful results and immutable input identities to this exact release.

## Task 5: Publish and persist continuity

- [ ] Publish source checkpoint and reviewable evidence to GitHub; upload final user deliverables and verify exact file identities.
- [ ] Update AKTARIM.md and the existing transfer ZIP, retain original historical contents and verified durable restore inputs.
- [ ] Update established Notion memory with source/release/download identities, fresh results and remaining physical-runtime scope.
- [ ] Deliver working links, concise installation steps, substantive changes and actual validation limits. Do not call unexecuted game acceptance successful.

## User steering: selected v0.1.0-hotfix corrections

The user requested useful changes from the official hotfix while the first candidate was being verified. Continue in an isolated worktree from `2db4dac`; keep its prior build/test evidence unchanged.

- [x] Read the official release/tag and direct source diff; verify the actual Windows x64 archive and compare 2,635 pinned inputs. Original SPIR-V, ACO records, model deltas and default INI are unchanged.
- [ ] Reproduce and correct the four native motion subrect key sites and overflow-safe high-resolution clipping. Preserve the local host geometry and output-origin behavior; reject the incompatible upstream create/evaluate normalization and output-subrect opt-in adaptation.
- [ ] Reproduce and correct non-system DXGI/factory function-body aliasing using scoped vtable entries. Preserve the current proxy/context/Present and source lease boundaries.
- [ ] Import the exact normal/INT4 alias lists and update only their catalog/runtime pins; validate cold/warm carrier behavior in both modes and block invalid package carrier coverage.
- [ ] Independently review the combined changes and explicit upstream adaptation record; freeze a new exact revision.
- [ ] Repeat Task3 and Task4 for the new revision and package. The pre-hotfix 47-group result is not the new revision's result.
- [ ] Publish the updated incremental source checkpoint and use the new identity in the final handover, package evidence and project memory.
