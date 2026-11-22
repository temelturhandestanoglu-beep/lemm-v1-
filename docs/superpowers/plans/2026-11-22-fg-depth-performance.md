# FG and Depth Performance Correction Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Remove five demonstrated redundant-work or settings-transition defects without weakening NR/FG correctness.

**Architecture:** Preserve existing SDK adapters and resource ownership. Gate depth work by consumer intent, separate sampling history from GPU retirement, and acknowledge control transitions per owner/context. Implement independent file scopes in isolated worktrees; root integrates and packages them.

**Tech Stack:** C++20, Direct3D11/12, embedded SM5 HLSL, Vulkan/FFX SDK adapters, Python replay and packaging tools, real PowerShell file transactions.

**Spec:** `docs/superpowers/specs/2026-11-22-fg-depth-performance-design.md`

## Global Constraints

- Baseline is immutable `7b63c219e046db6ba07d78cfc6395f727526dff4`; do not modify candidate.3 source or outputs.
- Preserve current C3 native Vulkan admission, XeLL retirement and Vulkan source/guide lifetime protections.
- Do not change quality/model defaults, `NrSourceDetail` default-off, public ABI exports or installer transaction logic.
- Preserve source RED evidence and label controlled counts separately from physical FPS, latency or image quality.
- Preserve the 30-frame depth confidence threshold, ambiguous fallback and allocator/slot fence retirement.
- FSR restore defaults are 0.1 ms / 0.1; DX12 extras false / 2 / false. Keep saved custom values and current support floors.
- Every new replay runner accepts `--repo` and `--out`; failed scenarios return nonzero. Root executes the actual workflow step bodies before the final freeze.
- Production fixes require independent scope review; final release requires fresh full gates and immutable source/archive identity.

## Review Focus

1. A cold FG request with an inactive provider must still capture depth and reach startup (Task 1).
2. A paused command list and late histogram completion must not contaminate a new sampling lifetime (Task 1).
3. Full-Off acknowledgement must survive healthy idle but be invalidated by owner/option changes and stronger reentrant release requests (Task 2).
4. Rejected FSR defaults restoration must remain pending while saved custom settings remain unchanged (Task 3).
5. The current archive, tested installer input and full source must represent the same final commit; stale/partial CLI results must be rejected (Task 4).

---

### Task 1: Depth consumer gating and sampling lifecycle

**Files:**
- Modify: `OptiScaler/with_dx12/dx11_with_dx12_sc.cpp`
- Modify: `OptiScaler/dlssnr/amd/Dx12SceneDepth.h`
- Modify only the qualified native depth pause hunk: `OptiScaler/menu/menu_overlay_dx.cpp` (D24-R2 review ruling)
- Create: `tests/test_depth_perf24.py`, `tests/depth_perf24_bridge.cpp.in`, `tests/depth_perf24_native.cpp.in`
- Create if needed for exact shader extraction/compilation: `tests/compile_depth_shader24.py`
- Existing source-adjacent fixture adaptations require a concrete compatibility failure and root coordination.

**Interfaces:**
- Consumes existing FG/NR/FSR intent and `Dx11wDx12SC::Present`, complete crossing ownership, Tracker `Present/PresentLocked/OnDraw/OnBarrier/OnReset/Select/Drop/Collect/Convert`.
- Produces unchanged rendering interfaces plus a portable actual-source regression runner. Internal lifecycle/helper names remain implementation choices; external behavior is the spec contract.

- [x] Preserve qualified bridge, native rearm and stats RED receipts; add a portable runner extracting current production bodies. Assert all-disabled retained-provider frames produce zero depth draws/SRVs, while individual FG/NR/FSR consumers and inactive-provider startup still capture.
- [x] Add same-owner off/on, null queue recovery, sticky failure, owner/size change, stale ListState, old published depth, late histogram completion, source reset, 29/30-frame threshold and equivalent-format rotation controls. Also record an A-buffer copy and select different-format B in the same Present; require zero B conversion/warmup until B actually receives a copy. Assert no allocator/fence reset or repeated Setup on steady frames.
- [x] Run the expanded runner on the baseline and record actual RED/healthy results; compilation failures are not product REDs.
- [x] Implement consumer-intent capture gating without skipping Deactivate/EvaluateState. Re-arm Tracker with clean logical sample state and retained physical retirement state. Stop only unused histogram work after convention acknowledgement.
- [x] Run `python3 -B tests/test_depth_perf24.py --repo . --out <fresh-evidence>`; require every behavior case to pass and the mandatory conversion counts to remain unchanged.
- [x] Close D24-R1 and D24-R2 from independent review: preserve older in-flight slot descriptor contents while converting a new buffer, and execute the actual qualified native caller's null-queue/bypass pause and same-queue recovery. Include healthy foreign/current-owner controls. No repeated heap allocation or new global wait is allowed.
- [x] If HLSL changed, extract its exact source and compile with `/workspace/scratch/1212ce9bf493/work21/toolchain/f5-sm5/compile.exe` through `/workspace/scratch/1212ce9bf493/work21/toolchain/assets/wibo-x86_64`, using the compiler's observed CLI. Record compiler command, source hash, DXBC output identity and success. Do not infer GPU execution.
- [x] Run the existing directly affected depth/scene lifetime controls, self-review the spec, commit only owned source/tests, and write an implementation report with commits and actual evidence.

### Task 2: Daniel acknowledged idle shutdown

**Files:**
- Modify as needed: `OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp`, `.h`, `DLSSG_Common.cpp`, `.h`
- Modify existing instance cache: `OptiScaler/framegen/dlssg/DanielOptionsCache.h`; minimal existing fixture extraction/member declarations only for concrete compatibility failures.
- Modify only missing-guide pre-Deactivate caller hunks: `OptiScaler/with_dx12/dx11_with_dx12_sc.cpp`, `OptiScaler/menu/menu_overlay_dx.cpp`, `OptiScaler/with_dx12/dx9_with_dx12.cpp` (DANIEL-1). These are distinct from Task 1 depth capture/native pause hunks.
- Create: `tests/test_daniel_idle24.py`, `tests/daniel_idle24.cpp.in`

**Interfaces:**
- Consumes actual Common option admission/epoch and `DLSSG_Dx12::EvaluateStateUnderLock/Deactivate` semantics.
- Produces a caller-side proven-full-Off idle fast path. Explicit `DisableInterpolation` API semantics and healthy On/Reflex behavior remain unchanged.

- [x] Port the actual-body Daniel RED/control harness. Pin initial successful On-to-Off to one DLSSG/Reflex pair and 120 unchanged subsequent disabled frames to zero further pairs.
- [x] Add or retain failed/busy retry, inactive-but-SDK-On, retained-to-full transition, explicit Off calls, settings/owner/context/viewport/setter changes, external On mutation and reentrant stronger release cases. Include DLSSG-success/Reflex-failure or missing setter (no idle eligibility; later retry), Reflex setter replacement, and game-only Reflex enable after successful full shutdown (game value remains, zero idle SDK calls). Do not change the public Off success/resource-release contract. Record baseline RED separately from compile/environment failures.
- [x] Implement only acknowledged same-owner idle gating, using existing synchronization and option identity. A failed or unproven acknowledgement must retain the normal retry path.
- [x] Close DANIEL-1 with actual upper-caller sequence tests on all three routes. Only raw-disabled and effective-disabled Daniel skips the redundant pre-Deactivate; effective-On, enabled guide loss, ANR/XeFG, guide hold and pending format failure behavior must remain.
- [x] Add actual worker-health/guide-retirement regression coverage for FG24-INT-1. Preserve disabled cleanup on terminal evaluation failure and missing runtime/local chain, including failed queue retirement or Off retry, without restoring redundant healthy idle calls. Independent integrated closure remains a Task 4 gate.
- [x] Run `python3 -B tests/test_daniel_idle24.py --repo . --out <fresh-evidence>` and directly affected C3 Common/Daniel/native Vulkan controls; require behavior success without new active-path Reflex caching.
- [x] Self-review, commit owned changes and write the report with exact source hashes and explicit control-count limitations.

### Task 3: FSR custom pacing disable and retry

**Files:**
- Modify: `OptiScaler/framegen/ffx/FSRFG_Dx12.cpp`, `.h`, `FSRFG_Vk.cpp`, `.h`
- Create a focused shared command/snapshot header under `OptiScaler/framegen/ffx`; minimally update the two tuning publication actions in `OptiScaler/menu/menu_common.cpp` and remove/replace the obsolete `State.h` tuning-change flag if needed.
- Create: `tests/test_fsr_pacing_reset24.py`, `tests/fsr_pacing_reset24.cpp.in`

**Interfaces:**
- Consumes current `ConfigureFramePaceTuning()` entry points, change signal, version checks and per-swapchain SDK context lifetime.
- Produces acknowledged custom/default pacing state for each context. No Config/menu/default-value schema change is needed.

- [x] Port the RED harness with actual adapter bodies and pinned AMD setter/default fields. Assert custom 0.75/0.4 becomes SDK 0.1/0.1 when disabled, with DX12 extra defaults false/2/false and stored user settings unchanged.
- [x] Add first-disabled no-call, repeated unchanged no-call, enable-disable-enable, failed apply, failed restore followed by retry, no context, replaced/recreated context and unsupported-version controls for both APIs. Record baseline RED and healthy controls.
- [x] Implement context-lifetime applied/pending tracking and checked SDK acknowledgement. Preserve a retry after failure, and avoid invoking unsupported APIs or restoring into a replacement owner using stale state.
- [x] Close independent review findings: failed Apply followed by unapplied slider editing retries only the submitted snapshot; two live contexts in either polling order both receive Off/Apply. Add immutable command generation, per-context acknowledgement and newer-command supersession, with SDK calls outside the shared lock and same-address lifetime controls.
- [x] Run `python3 -B tests/test_fsr_pacing_reset24.py --repo . --out <fresh-evidence>` and directly affected FSR configuration/version controls; require all behavior cases to pass.
- [x] Self-review, commit owned changes and write the report. Keep FSR evidence distinct from ANR/Daniel/XeFG and from real pacing measurements.

### Task 4: Integrate candidate.4 and deliver exact artifacts

**Files:** root owns release identity, version/source fixtures, `.github/workflows/birim-testleri.yml`, release documentation, package baseline pins and external release/evidence helpers.

**Interfaces:** consumes independently accepted Task 1-3 commits and completed immutable candidate.3 delivery. Produces candidate.4 source, binary package, evidence, reports, checksums, GitHub checkpoint and Notion continuation.

- [x] Review each task against its brief and diff; close concrete Critical/Important findings before integration. Preserve separate RED and GREEN receipts.
- [x] Set `2.2.0 candidate.4`, pin the actual candidate.3 source/manifest/critical inventory for same-version upgrade, and update source identity fixtures to reject older candidates.
- [ ] Add workflow calls using each runner's actual `--repo/--out` contract; execute all new step bodies before freeze. Integrate actual SM5 proof into release evidence if shader changes.
- [ ] Write release notes with before/after operation counts, true settings/API mapping and physical-test limits. Update the ledger and obtain whole-branch source review.
- [ ] Freeze a clean final source; perform six fresh PE builds, complete CPU workflow, full-source archive plus offline restore, sealed package assembly and actual candidate.3-to-candidate.4 installer matrix. Preserve any rejected attempt under its own identity.
- [ ] Obtain separate artifact review; create and verify all ZIP members, full-file hashes and checksums. Save six deliverables, verify the private GitHub checkpoint and update all three existing Notion memory pages with actual receipts and current remaining limits.

## Plan rulings

- Existing explicit user authorization covers these routine reversible fixes and the already established package/memory workflow. No new provider, public deployment or shared-branch merge is proposed.
- C3 source/output immutability is the dependency, not waiting idly for its installer process. Separate branches may implement now; C4 acceptance waits for completed C3 delivery.
- Independent file ownership permits concurrent implementations despite generic serial-workflow advice. Root alone integrates shared version/workflow/docs; no task may spawn its own reviewer or mutate another task's files.
- The controller owns Task 4. Fresh implementers own Tasks 1-3; independent scope reviewers and the final reviewer verify their outputs.
