# Daniel Live Settings Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Send the four existing Daniel NR menu settings to the running, verified NeuralHub session.

**Architecture:** Commit edits through the existing private game INI and its atomic writer, after proving the exact host's live INI reader reaches NR. Preserve the startup-frozen provider selection and host lifetime. Report transmission separately from requested settings and unmeasured GPU execution.

**Tech Stack:** C++20, actual ImGui, pinned NeuralHub 0.10.0-pre.1, Python CPU regression runners, Windows cross compiler and existing full-package verification.

**Spec:** `docs/superpowers/specs/2026-11-24-daniel-live-settings-design.md`.

## Global Constraints

- Baseline `b5159982b03b3ae060efac51284dace26d69400f`; keep version 2.3.7 and identify the settings correction in its delivery records.
- Quality Reference/Fast/Superfast; passes 1–3; structure/tone 0–2.
- No vendor binary patch, private RVA call, invented FFX key, host reload or UI-thread GPU/context change.
- Preserve NR/FG selection, models, resolution, existing external image controls and Save Settings persistence.
- No claim of physical GPU/model execution from CPU fixtures or a successful INI write.

## Review Focus

- A slider release must deliver the final value although that release frame may report no new slider change.
- An unwritable private file must preserve the last successful snapshot and permit retry.
- A pending FG selection must not change the provider of an already running shared host.
- A host without a started NR slot must not report a successful live NR change.
- Ordinary menu redraw and no-op values must not rewrite settings or touch runtime/model files.

### Task 1: Prove the missing menu-to-runtime delivery

**Files:** `tests/test_daniel_nr_live_menu.py`, `tests/daniel_nr_live_menu.cpp.in`; bounded evidence under `docs/superpowers/evidence/2026-11-24-daniel-live-settings/`.

**Interfaces:** Consume the existing Daniel menu block, Config option definitions and complete DanielRuntime.cpp without replacing the UI handler or filesystem writer. Produce a real-ImGui RED/GREEN runner with literal INI expectations.

- [x] Confirm the exact host's game/global INI timestamp check, refresh path and NR consumer; retain bounded evidence and binary identity.
- [x] Run quality selection and passes/structure/tone slider-release cases on the unchanged product: Config changes, but the expected private INI value is absent.
- [x] Preserve the RED report with explicit fake Win32/host boundaries and no GPU claim.

### Task 2: Publish committed settings and show delivery state

**Files:** `OptiScaler/framegen/nvngx/DanielRuntime.{h,cpp}`, `OptiScaler/dlssnr/DlssNr_Menu.cpp`, `OptiScaler/menu/RuntimeStatusMenu.h`, `tests/daniel_runtime_bootstrap.cpp.in`, `tests/test_daniel_bootstrap.py`.

**Interfaces:** Add `bool ApplyNrSettings(const Shared::NrSettings&)`, `std::optional<Shared::NrSettings> WrittenNrSettings()` and `std::string NrSettingsStatus()`. Apply returns success only for an unchanged or successfully written setting in a started NR session. The written snapshot is protected from concurrent access and never represents GPU acknowledgement. `NrSettingsRestartNeeded()` describes a started host without the requested NR slot, rather than a live-editable parameter difference.

- [x] Add failing runtime cases for a changed snapshot, repeated no-op, atomic-write failure/retry, shared FG preservation, not-started and FG-only rejection.
- [x] Implement the bounded private-file update using Normalize and the existing atomic writer; validate the owned directories before each update and retain startup provider selection.
- [x] Commit completed combo edits and slider releases; flush an unfinished slider once when the menu is hidden; show a retry action on delivery failure. Preserve the existing Config assignments and Save Settings semantics.
- [x] Display requested and last-transmitted values, correct the restart-only wording, and stop Daniel's page before the missing-Mochizuki fallback.
- [x] Run `python3 tests/test_daniel_nr_live_menu.py --out <fresh-out>` and `python3 tests/test_daniel_bootstrap.py --out <fresh-out>`; require all cases to pass.
- [x] Independently review the diff, host evidence and error/lifetime paths before freezing the build source.

### Task 3: Build and deliver the complete correction

**Files:** `.github/workflows/birim-testleri.yml`, release documentation and source evidence for 2.3.7. The existing `packaging/v236/run_cpu.py` derives its commands from that workflow and requires no change.

**Interfaces:** Register the new regression in the existing release CPU runner; use `packaging/v237/build-product.sh` and `package-product.sh` without bypassing their provenance or installer gates.

- [x] Record the source/host evidence and user-visible behavior, then commit a clean source tree.
- [ ] Build all seven product roles from that commit with the verified pinned tools and run the required CPU groups.
- [ ] Assemble with the exact 2.3.1 base, 2.3.6 upgrade tree, original NVIDIA ZIP/CRC and unchanged supplied NeuralHub installer; verify the full installation/rollback matrix.
- [ ] Store source checkpoint in the authorized private repository and the deliverable archive durably; update the project record with the fix and measured limits.
- [ ] Provide the complete archive and a direct explanation of the cause, changed behavior, verification and remaining unmeasured hardware result.
