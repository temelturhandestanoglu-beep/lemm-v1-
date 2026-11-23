# 2.3.6 NR Companion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. Continue under the user's existing authorization to complete and deliver the package.

**Goal:** Deliver the full 2.3.6 package with the verified original NR model source inside it.

**Architecture:** A separate companion assembly recipe consumes the immutable delivered ZIP and official NVIDIA assets. It updates only model companion files, their documentation and truthful package metadata, then reseals the package. The original compiled binaries and installer stay byte-identical.

**Tech Stack:** Python 3, existing release sealing helpers, existing PowerShell installer.

**Spec:** `docs/superpowers/specs/2026-11-23-v236-nr-companion.md`

## Global Constraints

- Original binary source: `76d3e8527a10703d212be4643746a12925d6f2f2`.
- Original ZIP: 348521846 bytes, SHA-256 `1739056de3f350c46550c52373bbd6aa9b8201d068e2926863778b46eaacdd44`.
- NR DLL: 266424944 bytes, SHA-256 `2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f`, version 310.9.16.0.
- Model import uses NeuralHub Settings / Import. Existing FG and NR share the user's current data directory.
- No original release/source mutation, public upload, host replacement, runtime route change, model inference claim or rewritten old test result.

## Review Focus

- Added model must be in the final ZIP, not merely mentioned in a document.
- Root instructions must name the exact existing path and distinguish inclusion from import.
- A same-version update must accept the new package seal and preserve user files.
- Original build evidence must remain attributed to the original binary source.
- A tampered model or altered binary must be rejected by the companion verifier.

## Task 1: Assemble the companion

**Files:** Create `packaging/v236/nr_companion.py`; create `docs/releases/2.3.6-nr-dahil/` documentation overrides; no product source edits.

**Interfaces:** Consumes the original ZIP, frozen original source, official NVIDIA source directory and new companion documents. Produces a separate full package tree, an exact allowlist diff, and companion provenance. Exposes a CLI for assembly and verification with explicit absolute input/output paths.

- [ ] Write concise Turkish setup, model and source notes with exact bundled DLL path.
- [ ] Implement input hash checks, safe extraction, addition of original model/notices, explicit metadata addition, resealing and exact difference validation.
- [ ] Run assembly on the real inputs, verify unchanged runtime/binaries and reject deliberate model corruption in a disposable copy.
- [ ] Commit only companion source/docs after checking the actual result; preserve original binaries' source identity.

## Task 2: Verify and deliver

**Files:** Create `packaging/v236/test_nr_companion_install.py` only if existing harness cannot directly exercise the variant; outside-source evidence and ZIP outputs.

**Interfaces:** Consumes Task 1's package tree and the immutable original full package. Produces fresh focused installer evidence and a separate final archive/receipt.

- [ ] Run actual PowerShell package verification, fresh install, same-version base-to-companion update, repair/rollback/uninstall where needed for the changed seal; check protected user files and absence of the companion DLL in the game.
- [ ] Independently review the recipe, exact diff and installation evidence.
- [ ] Create the full ZIP, reopen every entry and verify sizes/hashes against the new inventory.
- [ ] Save the archive and receipt; deliver a direct link with one-time import steps and the untested physical GPU limitation.

## Execution note

Packaging and documentation are independently assigned; root owns integration and the final source commit. Original 36 CPU groups and full binary rebuild are not repeated because no compiled source changes. New checks target the actual model/package and changed package seal. An external companion worktree preserves the frozen source identity used by original verification.
