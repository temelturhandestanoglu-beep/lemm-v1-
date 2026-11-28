# HF4 Guide Completion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Follow test-first steps and retain actual red/green evidence.

**Goal:** Remove demonstrated NR/guide scheduling and Interleaved churn while making the remaining host interval precisely observable.

**Architecture:** Separate completed FG export snapshots from the longer NR frame lifetime, without weakening consumer ownership. Reuse an installed Stage's bounded capacity and spread cold history seeding over valid frames. Keep the progress wire contract unchanged and attach stable detail IDs.

**Tech Stack:** C++20, D3D12, Vulkan, Windows x64 core/runtime, x86 bridge compatibility, portable C++/Python regression fixtures, software Vulkan, LLVM cross toolchain.

**Spec:** docs/superpowers/specs/2026-11-29-hf4-guide-completion.md

## Global Constraints

- Base source e0419abf2e98fce63f99b32e9db349fe404280e2; existing isolated worktree, new HF4 branch.
- Preserve 75/200 ms IPC budgets, quarantine policy, model/quality/INI meanings, source identity and actual GPU completion evidence.
- Do not relax MotionEvidence::Validate globally or present COMMON before its real transition.
- Preserve the 320-byte shared progress journal and protocol version; no host/proxy replacement solely for diagnostics.
- Keep full-frame lifetime and SDK leases independent from early guide completion; no shared mutable owner across async builders.
- No overprovisioned IL cache, no GPU object creation in prepared Stage Record, no stale history after motion gaps.
- Parent integrates shared files, version/provenance/workflow edits and commits; implementers edit only their assigned files.

## Review Focus

- Guide signal succeeds while NR enqueue fails: valid export cannot imply full-frame retirement.
- Fence completes between scene-cut inspection and export: do not upgrade an uninspected frame.
- SDK holds a snapshot lease while next frame/resize/shutdown arrives: do not overwrite or free it.
- IL capacity is larger than active count: pyramid packing, inactive increments and memory estimates remain correct.
- Scope exits after a new session/generation/frame or nested failure: never restore stale diagnostic identity.

## Task 1: Independent guide completion

**Files:** Modify OptiScaler/dlssnr/amd/PresentExperimental.h; OptiScaler/dlssnr/backend/LmxxfBackend.h/.cpp; narrow guide-evidence helpers as needed; tests/test_hf4_guide_completion.py and relevant production fixtures.

**Interfaces:** Append an optional internal producer-signal descriptor (fence/value) to LmxxfBackend::SubmitOwnLists, preserving existing callers; OwnSubmission records whether the actual signal succeeded. Context owns separate export textures/fence and one identity-bound completion observation. No runtime DLL ABI change. Task 3's instrumentation enters PresentExperimental only after this task releases the file.

- [ ] Write and run real-source tests showing completed producer snapshots are blocked by pending NR on baseline, and showing that pending/failed/wrong-identity guides remain rejected.
- [ ] Add current-frame motion/depth snapshot copies and COMMON transitions to the producer, plus actual early queue Signal before NR enqueue. Do not mark original NR textures as early COMMON.
- [ ] Use one observed guide completion for both current scene-cut/confidence and export. Keep whole-frame waits for resource reuse; preserve unsplit/native/postscaled and error/lease paths.
- [ ] Verify failure injection, signal ordering, pending NR, current-cut rejection, queue/generation mismatch and shutdown/reuse behavior, plus affected existing guide/submission tests. Expected: all accepted exports have completed current producer proof; no fake completion or resource release while in use.
- [ ] Write the task report with exact commands, exits, file hashes and unresolved limitations for parent review.

## Task 2: Bounded IL capacity and single-slot recovery

**Files:** Modify OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp; MochizukiComposition110.hpp if needed; third_party/mochizuki/windows/src/core/nr_renodx.cpp/.hpp; tests/test_renodx_interleaved_hf3.py and renodx_interleaved_hf3.cpp; new tests/test_hf4_interleaved_recovery.py or existing runtime harness extensions.

**Interfaces:** Installed NetworkKey IL count denotes actual capacity; a separate compatibility predicate permits requested off or 2..capacity with the prepared preset and all other required key fields matching. Stage's public preparation signature remains compatible. Per-frame effective count is separate from allocated capacity and from seeded history.

- [ ] Run failing behavioral tests for 3/off/3/2/off reuse with zero extra builds and one applied network callback per valid recovery frame.
- [ ] Implement bounded capacity admission at every relevant reuse guard, preserving existing async rebuild above capacity/different preset and actual allocation accounting.
- [ ] Keep prepared resources across off/count changes. Invalidate logical histories on gaps/count changes, clear unreadable increment banks with real transfer barriers, and seed only one uninitialized slot per valid frame. Require reset=true for each new slot and no stale motion/history reads.
- [ ] Verify presets 1/2, counts 2..8, capacity greater than active count, first/gap/resume/change frames, truthful telemetry, failure poisoning and destructor ownership; no vkCreateImage/vkAllocateMemory/pipeline creation in prepared Record. Run affected admission/constructor/async-owner/OOM tests.
- [ ] Write the task report and exact evidence for independent review.

## Task 3: Precise CoreGuides details

**Files:** Modify OptiScaler/diagnostics/HostProgress.h; add OptiScaler/diagnostics/CoreGuideDetails.h if useful; add tests/test_host_progress_hf4.py and a production journal fixture. Prepare PresentExperimental.h instrumentation separately for parent integration after Task 1.

**Interfaces:** Existing Scope/Call remain source compatible; optional detail IDs occupy existing Shared.detail. Use a reserved stable 0x470000xx namespace. Save parent phase/detail/original enteredAt and validate full mapping/session/generation/frame/render/present/thread identity before restoring. Return values, exceptions and LastError are unchanged.

- [ ] Write failing real-journal tests with an independent reader observing a blocked callback before unwind, nested restoration, new generation/same frame, exception, wrong thread and LastError preservation.
- [ ] Implement compatible detail scopes and cover Render setup/retirement, resource/list preparation, guide recording, queue submission, post waits/export and finalization. Keep publication allocation-free and avoid duplicating per-frame log streams.
- [ ] Check any suspected blocking lock/lifetime defect with a minimal reproduction before fixing it; do not attribute the physical 187 ms stall to an unproven API.
- [ ] Verify old journal behavior/layout and new substage behavior, then supply integration hunks and the test report.

## Task 4: Integration, review and minimal release

**Files:** Task 1 instrumentation merge; workflow regression registrations; OptiScaler/resource.h; runtime/lemmy_settings.hpp; provenance/mochi110-upstream.json; external release scripts/evidence under /workspace/library-files/lemmylevni-r5-hf4-20261129.

- [ ] Review each task's diff/evidence independently; resolve shared interfaces and any important findings with behavioral regressions.
- [ ] Update only changed vendor adaptation hashes and runtime/core version labels to base-r5-hf4. Freeze a clean commit.
- [ ] Run all committed workflow groups on that commit; clean-build core/runtime Windows binaries. Do not reuse a passing result from a different revision.
- [ ] Verify existing export names/ordinals/import modules, build identity and ZIP members. Expected payload is OptiScaler64/OptiScaler.dll and OptiScaler64/MochizukiNrRuntime.dll; add another file only if an actual changed ABI requires it.
- [ ] Save the minimal ZIP, private source checkpoint and project memory, then provide the file and concise installation/result limitations. Physical game acceptance remains unverified here.
