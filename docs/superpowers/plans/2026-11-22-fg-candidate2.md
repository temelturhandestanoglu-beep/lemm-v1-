# FG candidate.2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Correct reproduced guide/presentation defects and deliver a fully sourced 2.2 candidate.2 package.

**Architecture:** Keep the existing engine adapters and ownership/retirement rules. Fix narrow state transitions, reject stale input, invalidate ambiguous status observations, and bypass optional menu rendering on nonblocking calls. Independent worktrees permit non-overlapping guide, XeFG and menu tasks; root integrates and owns packaging.

**Tech Stack:** C++20, D3D12/DXGI, Streamline, XeFG, Python source-body regression fixtures, Windows cross-compilers, PowerShell installer tests.

**Spec:** `docs/superpowers/specs/2026-11-22-fg-candidate2-design.md`

## Global Constraints

- Baseline `87b0117996af4d554af94d0f34100e7b149f07fc`; version `2.2.0` / `candidate.2`.
- ANR B20, XeSS 3.0.2, XeFG 1.3.1.78, XeLL 1.3.2.10 and MFG Unlocker 1.7.1 remain pinned.
- Preserve user NR Fast/Interleaved choices, models, INI files and Daniel configuration.
- No new unsupported backend; no physical-game, latency or universal-compatibility claim.
- No blocking native-Present serialization or additional GPU-idle wait in these fixes.
- All six PE roles and release evidence must match the clean final source commit.

## Review Focus

- Fresh HDR input after provider recreation must recover, while the incompatible old context must not consume it (Task 1).
- Explicit expired token, modern token zero, tracked late token and absent legacy token must remain distinguishable (Task 1).
- Failed disable followed by refused cleanup/reset or a paused call must remain unsafe until confirmed recovery (Task 2).
- TEST before/during/after the owner Present and an unrelated secondary window must not produce false fresh dynamic feedback (Task 2).
- A candidate.1 installation with private models/settings must update its binaries to candidate.2 without erasing user data (Task 4).

### Task 1: Shared guide identity and format transitions

**Files:** `OptiScaler/framegen/dlssg/DLSSG_Dx12.{h,cpp}`, `OptiScaler/inputs/FG/Streamline_Inputs.{h,cpp}`, directly required SL2 callers, and a focused `tests/test_fg_guide_identity_22.py` fixture.

**Interfaces:** Consume existing resource-tag collector and `DLSSG_Dx12::SetResource`. Produce instance/context-owned HUDless format state and explicit token-presence handling where required; preserve legacy call compatibility and first-writer rules for valid guides.

- [ ] Bring the existing audit production-body replay into a maintainable test; assert same-object evaluate/reactivate format recovery, refused Off, provider isolation, stale rejection, valid late tags, first/late/expired token zero, UINT32_MAX and unscoped controls. Add a controlled concurrent ring-turnover interleaving so a validated old slot cannot be retagged as current.
- [ ] Run against baseline; retain failing log and exact body hashes.
- [ ] Implement minimum lifetime-scoped format tracking and reject explicitly unknown frames before reading/tagging their GPU resource.
- [ ] Run new tests and affected Streamline/Daniel guide tests. Verify failures are behavioral, not fixture compile errors.
- [ ] Commit scoped changes; report source IDs, tested limits and any signature changes.

### Task 2: XeFG safe forwarding and status attribution

**Files:** `OptiScaler/framegen/xefg/XeFG_Dx12.{h,cpp}`, `OptiScaler/hooks/FG_Hooks.cpp`, a small observation header only if needed, and focused XeFG tests.

**Interfaces:** Consume `PresentSource`, existing FG lease, SDK SetEnabled and Present ticket. Produce a context-bound query such as `bool PresentSafe() const` and a nonblocking observation scope/receipt that the final hook can validate. `SkipPresentAdmission` must expose failed suppression to its caller, by return or safety query. Name/signature choices are local to this task and all callers must be updated.

- [ ] Promote audit failed-disable and TEST-overlap reproductions; add inactive/paused, dynamic-off, rearm, Activate/ForceXeLL enable, absent export, rejected cleanup/reset, new context, confirmed-off recovery and secondary-window controls. Assert the nonblocking lease is held through native forwarding and distinguish verified foreign owners from unsafe/unidentified ownership.
- [ ] Demonstrate baseline failures with production bodies and retain logs.
- [ ] Track SDK state certainty by context. Gate both DO_NOT_WAIT and final normal forwarding without bypassing existing marker/lease cleanup.
- [ ] Qualify the latest-status sample over the native Present-to-query interval; overlapping same-owner probes invalidate it, unrelated windows do not.
- [ ] Run relevant admission, dynamic samples, cut ownership, rollback and marker fixtures; repair stale extraction declarations rather than deleting tests.
- [ ] Commit scoped changes with exact regression results and remaining vendor/physical limits.

### Task 3: Defer optional menu rendering on DO_NOT_WAIT

**Files:** `OptiScaler/menu/menu_overlay_dx.cpp`, `tests/test_overlay_nonblocking_22.py` and relevant existing overlay test adapters only if necessary.

**Interfaces:** Existing `MenuOverlayDx::Present(..., UINT Flags, ...)` retains its signature. Its optional menu stage returns before shared overlay state/renderer work when DO_NOT_WAIT is set; preceding NR behavior remains.

- [ ] Write a production-body boundary test showing the current nonblocking call enters the optional stage and can contend on its mutex.
- [ ] Add the minimal flag gate immediately before the optional overlay stage.
- [ ] Verify DO_NOT_WAIT skips optional mutex/render/cleanup, normal calls still enter, and required preceding source work is not removed.
- [ ] Commit and state that outer legacy bridge and other CPU/GPU waits remain outside this fix.

### Task 4: Source-bound release and preservation

**Files:** `OptiScaler/resource.h`, `packaging/v22/*`, release docs, release CPU workflow, plus external frozen-build/delivery scripts under `work22-fg`.

**Interfaces:** Candidate identity constants, six build receipts, CPU result, immutable vendor setup input, installer manifests, full-source archive and offline restore receipt.

- [ ] Integrate accepted commits and independent review. Add new focused tests to the release gate.
- [ ] Set candidate.2 consistently; add an exactly pinned optional vendor setup input and truthful metadata/instructions without changing private runtime/model preservation.
- [ ] Extend installer tests to accept candidate.1 as an upgrade baseline, asserting binary/build identity changes and preserved private files.
- [ ] Write the audited API/architecture matrix and limitations in plain Turkish release notes.
- [ ] Freeze a clean commit; build six roles and run release CPU tests from that source. Assemble the package only from matching receipts.
- [ ] Run installer preservation matrices and full source archive restoration. Independent final review of integrated source and evidence; fix any important findings and refreeze/rebuild affected release outputs consistently.
- [ ] Create immutable full package, source and evidence ZIPs, checksums and readable report. Save deliverables and append accurate Notion project memory with next gates.

## Authorization and execution ruling

The user's explicit fix/package request and developer autonomy instructions authorize these reversible steps. Generic skill requests for another design/menu approval do not override that authorization. Root chooses isolated subagent implementation with independent review and completes delivery before ending the turn.

### Task 5: OpenGL child ownership after failed GPU completion

Added after the bounded actual-body audit reproduced pending-copy release, reuse after refused Off, and dependent destruction after failed SDK Destroy. Integrate before Task 4's final freeze/delivery.

**Files:** `OptiScaler/dlssnr/amd/FgChildPresenter.h`, `GLPresentExperimental.cpp`, a focused ownership helper only if needed, and `tests/test_gl_child_lifetime22.py` with necessary existing test adapters.

**Interfaces:** The child must expose whether the parent may write/recycle its shared image and whether release actually completed. Keep uncertainty until real completion or successful SDK retirement. Parent Stop, Build, generation/context replacement and destruction must honor that result; quarantine must bound ownership and prevent repeated new admissions after an unprovable failure.

Integration review adds the directly required shared-producer support in `PresentExperimental.h` (or equivalent isolated ownership) and actual XeLL destroy failure propagation in `XeLL_Proxy.*`. Retained guide textures must not be rewritten by another source on the same device. A mocked direct destroy export is not sufficient if the production wrapper suppresses failure.

- [ ] Use `work22-fg/evidence/gl-lifetime/probe.py` as the existing red proof; promote its actual production bodies and add parent shared-image-write/resize/generation/destructor cases.
- [ ] Assert retained source and destination resources, queue, list/allocator and XeLL/context after Signal/event/timeout/Off/Destroy failure; no next shared-source write while its reader is pending.
- [ ] Implement checked child retirement plus parent admission/recycling gates. Preserve successful normal child presentation and pause/resume/resize, and the game's original fallback. No new unbounded wait or per-frame idle polling loop.
- [ ] Verify healthy completion and recovery controls, repeated failures do not accumulate owners, and ambiguous Destroy cannot be retried as a healthy context. Run adjacent child/bridge fixtures and report real SDK/GPU limits.
- [ ] Commit scoped changes, integrate independently reviewed code, and replace the old open-GL-defect release note with the implemented behavior and remaining acceptance limits.
