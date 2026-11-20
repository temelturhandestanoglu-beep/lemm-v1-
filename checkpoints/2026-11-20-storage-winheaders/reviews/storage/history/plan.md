# Mochizuki Storage Roots Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Make host and runtime use one process-lifetime data root in copied-DLL installations.

**Architecture:** Keep moduleRoot separate from dataRoot; freeze the host decision and bind it through the existing Create assets_directory field with explicit capability/flag negotiation. Keep receipt/model checks tied to their real file roots.

**Tech Stack:** C++20, Win32/portable filesystem boundaries, Python production-function extraction, existing CPU workflow.

**Spec:** `design.md` in this directory.

## Global Constraints

- Base a762; all changes in lemmylevni-storage-roots branch only. Parent owns commits and full gates.
- ABI1, struct sizes and exports unchanged. New Mochi feature16 and Create flag4 only.
- No global Util changes, installer changes, model downloads, pin weakening, arbitrary search or CWD fallback.
- Preserve Optimized/profile/page-reset behavior and atomic INI publication.

## Review Focus

- Early host access vs later runtime access: explicit binding keeps the earlier selected root.
- Failed Create after valid arguments: no cache or output-context mutation.
- Legacy runtime: normal colocated data allowed, split/unsafe roots rejected.
- Local directory becomes unsafe: reject without changing cached root.
- Correct original DLL plus tampered copy: verify the copied module, not the original.

### Task 1: Actual-path RED and root/lifecycle implementation

Files: new storage test runner/fixture and shared storage header; controls, menu, profile preflight, host runtime request and runtime Create files from the spec.

- [x] Add a production-function fixture reusing existing extraction; execute the copied-DLL scenario against a762 and record the expected wrong-file failure.
- [x] Add lifecycle inputs for actual runtime Create and feature reporting, with only device/Win32 boundaries substituted.
- [x] Implement one shared resolver plus immutable host snapshot and thread-safe runtime binding. Only module/EXE parent candidates are permitted.
- [x] Carry dataRoot through assets_directory with capability16/flag4; preserve ACO retry flags and normal legacy colocated behavior.
- [x] Switch controls, model preflight and menu model selection to the snapshot; preserve all settings transformations and transactions.
- [x] Adapt existing multi-directory-in-one-process fixtures to one fixed module root; retain assertions.
- [x] Run the focused storage and model/profile suites. Save commands, source hashes, generated units and raw logs.

### Task 2: Split-root trust verification

Owner: delegated implementer. Files only NrEngineAssets.h and tests/nr_engine_assets.cpp.

Interface: `VerifyMochi(moduleRoot, dataRoot, const ModelSelection&, Verify)` plus retained single-root wrappers.

- [x] Write and observe the real split-root RED with unchanged pins/fixtures.
- [x] Verify DLL from moduleRoot; manifest, models and required shaders from dataRoot.
- [x] Add real DLL SHA-256 routing negatives and preserve every previous pin/symlink/alias assertion.
- [x] Run asset tests and return source/hash-bound evidence; no commit.

### Task 3: Integration and review

- [x] Add a distinct storage-root CPU workflow step, retaining all eleven existing steps.
- [x] Run focused integrated tests; parent performs the twelve-step CPU workflow and build/package gates after freezing source.
- [x] Obtain an independent whole-change review and address concrete issues with targeted tests.
- [x] Report exact source changes, red/green evidence, compatibility boundaries and remaining Windows/GPU limits to parent; do not release.

Parent-owned remaining acceptance: final independent closure against SOURCE-FREEZE.json, all12 CPU workflow run steps, full native PE/package gates, the source-only native Windows path probe, and eventual real host/game/GPU acceptance. No release is authorized by these focused CPU results.
