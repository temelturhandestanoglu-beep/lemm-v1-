# Lemmylevni 1.1.3 Implementation Plan

> **For agentic workers:** Execute the user's technical work order in B1–B7 order, with a separate commit and real baseline RED before each production change. Use superpowers:executing-plans or subagent-driven-development. A blocked acceptance is recorded, never relabelled complete.

**Goal:** Correct the seven specified timing, guide-admission and license problems without changing product defaults or removing providers.

**Architecture:** Preserve the existing ownership, source identity and resource lifetime contracts. Late measurements and late host replies must not manufacture GPU completion. Bound waits at the existing call sites.

**Tech Stack:** C++20, Win32/D3D9/11/12, Python production-section fixtures, PowerShell installer; pinned Linux→Windows toolchain.

**Spec:** User's 30 November 2026 “Lemmylevni 1.1.3 — Teknik iş emri”; later instruction to bootstrap only from packaging/toolchain/bootstrap-pinned.py.

## Terminal item decisions before D

The checklists below preserve the original planned acceptance scope. They do not
claim that every original requirement passed. The recorded terminal outcomes are:

| Item | Source decision | Acceptance |
|---|---|---|
| B1 | Applied, partial | Second attempt GREEN; no independent Legacy guide pair, so the explicit withholding exception remains. Decisions share frozen fence observations; admission/retirement/pre-wait/post-wait reads mean this is not literally one API read for an entire Present. |
| B2 | Applied | First attempt 160/160 GREEN. |
| B3 | Applied, partial | First attempt 193/193 GREEN; single-stage ACK ownership still limits cross-frame input overlap. |
| B4 | Rolled back | Two acceptance attempts failed; all production and test changes reverted. No new 100 ms NR Present cap. |
| B5 | Applied | Second attempt GREEN: 12 new cases and canonical groups 4/6/27. |
| B6 | Applied, partial | First attempt 152/152 GREEN; the actual GL input remains one shared pair and may require a native frame while its copy is pending. |
| B7 | Applied | First attempt 30/30 GREEN; original guard body unchanged. |

Each terminal decision is a separate commit, with a normal push attempt. CLI
credentials are unavailable. Under the user's later explicit fallback, ordered
format-patch files were saved through the GitHub connector and as downloadable
files; remote bytes/SHA-256 and git-am tree reconstruction were verified.

D begins after these decisions. The pinned toolchain was rebuilt from the source
recipe. A final clean source commit must pass all 53 CPU groups and final item
commands before the single clean native build starts. No native build, final
installer matrix, or package completion is claimed at this source checkpoint.

## Global Constraints

- Base commit 13618158c033429e921c77a0c854d4480dc97499, tree cf584044f5ad3ef16dec8ff52d8df3239967a99b, source ZIP SHA-256 55f5ac8e07412828261726a72ff0319c7b02ab5baf5e22f4afa3ae6e4054660c.
- Branch work/lemmylevni-1.1.3; normal git push only; no main edits, force push, bundle/base64 publication or overwriting existing branches.
- Scope B1–B7 and D delivery only. No new HostProgress::Call / GuideProgress::Call wrappers, refactor or file moves except B7.
- Preserve all providers, bridges, Turkish interface, model/resolution/quality/pass/Fast/Warmup=0 preferences, XeFGFlipQueue=off and 1.1.2 profiles (legacy=0, modern=2, auto=preserve).
- No vendor binaries added to source; no Daniel binary modification/disassembly; no requests for user tests/logs.
- Distinguish portable CPU tests, Windows-target compilation, Windows runtime, physical GPU and game execution.
- If a required acceptance cannot be met, record why and continue to the next numbered item. Never publish an unbuilt runtime package as ready.
- Latest overnight instruction: no questions; at most two complete acceptance attempts per item, then revert the failed item and continue. After each terminal item, commit and attempt normal git push; a push failure does not block local work.

## Review Focus

- Delayed F5 confidence must remain explicitly delayed, on the same source and fence timeline; no relabelling old samples as current.
- Copy completion and ACK ownership must remain linked during host stalls, teardown and source replacement.
- Wait cap must preserve indefinite-mode meaning and accumulated long-job stand-down.
- Ring slot reuse and swapchain backbuffer ownership must both remain proven after timeout.
- Installer defaults must not replace pre-existing user profile/settings values.

### Task 1: B1 F5 pipelined guide admission

Files: LegacyGuideSafety.h, F5LegacyFlow.cpp, PresentExperimental.h, necessary existing confidence/receipt consumers, Config.h/cpp, existing reason UI/log tables, tests/test_f5_pipelined_guides.py.

- [ ] Confirm exact source locations with git grep; write production-code fixture for 600 delayed frames, scene cut at 300, stale age=2, source/resize, three poor-confidence frames, unchanged Legacy output/reset events.
- [ ] Execute against exact base, save numeric RED evidence; compile failures are not behavioral RED.
- [ ] Append Pending enum; missing current measurement must not reset. Accept one-frame evidence only with verified source/fence continuity and prior usable decision; never enable local confidence on delayed evidence.
- [ ] Verify whether actual Legacy guides coexist with F5 in the same frame. If not, retain safe withheld-export behavior and record the explicit spec exception and unmet T5 acceptance.
- [ ] User B1 clarification: prove each XeFG/ANR/Daniel MFG consumer queue; same-queue D3D12 FG export alone uses requireCompleted=false. A different consumer queue must successfully Wait on the exact producer fence/value before acceptance. GL/Vulkan bridges, copy-back and CPU reads retain requireCompleted=true. Test same-queue pending ProducerPending→None, different-queue GPU Wait and CPU-read preservation. No separate Legacy texture means preserve refusal by explicit user direction.
- [ ] Config defaults 15/10 percent and 3/3 frames unchanged. Count Pending/delayed/fallback once per frame, log first event then every 600 frames.
- [ ] Early cut proof: existing luma/cut algorithm and readback in prefix list, Execute then cutFence Signal; flow/confidence in the second list on the same queue. Poll first; wait only the remaining shared frame budget. No export when cut proof is late. Cut frame300 must have reset=true and zero reset=false exports; record controlled600-frame readiness counts and additional Execute CPU boundary cost without claiming game/GPU timing. Keep completion relaxation exclusive to proved XeFG; ANR/Daniel stay strict.
- [ ] Run new cases and relevant existing CPU groups; inspect actual final export receipt, not just ApplyF5Confidence; commit B1 alone.

### Task 2: B2 DX9 late replies

Files: tools/dx9-x86/bridge.h, dx9_wire.h and production Exchange/Session fixtures.

- [ ] RED: 250 ms ACK quarantines base; cover 6000 ms no ACK, stage write exclusion, 11 Late in rolling 600 frames and first120-frame 1500 ms dispatch.
- [ ] Separate Late from Fault. Retain input until validated ACK; native frame while pending. Escalate after 5000 ms overdue, >10 Late/600 frames, broken pipe/dead process/identity mismatch; preserve strikes>3.
- [ ] Use existing warmup only if supported, otherwise first120 frames hard deadline2000 ms and log.
- [ ] GREEN required cases and existing exchange suite; commit B2 alone.

### Task 3: B3 DX9 host GPU copy wait

Files: tools/dx9-x86/host.cpp and host production fixture.

- [ ] RED numeric wait and pending-copy ownership on actual host code.
- [ ] Use D3D11 fence/event when supported, query+Sleep(0) fallback. Wait at most150 ms; preserve shared-input ownership and report Late while incomplete. Do not ACK consumption before GPU completion.
- [ ] If current one-ACK/single-stage protocol prevents requested cross-frame overlap, document it explicitly instead of unsafe early ACK.
- [ ] GREEN safe reuse and timeout behavior, quantify CPU wait; commit B3 alone.

### Task 4: B4 NR Present wait cap

Files: Config.h/cpp, telemetry/FramePacing.h, PresentExperimental.h and real wait fixture.

- [ ] RED 300 ms NR pending blocks base300 ms.
- [ ] NrPresentWaitCapMs default100 range16–4000; cap aggregate Present wait while preserving NrQueueBudgetMs=-1 and accumulated stand-down.
- [ ] GREEN ≤100 ms return and later resume, no stand-down for300 ms;5 s retains stand-down. Commit B4 alone.

### Task 5: B5 pacing option and inventory

Files: proxies/XeFGPacing.h, Config.h/cpp and existing session initialization; production fixture.

- [ ] RED off request still reaches WaitUntil on base.
- [ ] LemmylevniXeFgPacing auto|on|off defaultauto preserves existing behavior; off no pacing wait. Log session inventory for XeFG/MFG latencyPacing/XeLL/AntiLag2/Reflex/FrameLimit/TvCadence.
- [ ] GREEN off wait count0, auto baseline parity; commit B5 alone.

### Task 6: B6 OpenGL child presenter ring

Files: dlssnr/amd/FgChildPresenter.h and fixture.

- [ ] RED base waits after every copy.
- [ ] Two independently owned slot textures/allocators and fence values; no wait until slot reuse, cap100 ms, drop only this FG attempt on timeout.
- [ ] GREEN first two submissions no CPU wait, third checks same slot, no4000 ms wait. Commit B6 alone.

### Task 7: B7 embedded MIT header placement

Files: move MochizukiNativeFfxScope.h to third_party/mochizuki/windows/src/pe/nr_embedded_ffx_scope.h; update includes/license/provenance tests only.

- [ ] RED license/include boundary test on base.
- [ ] Move without behavior change, preserve authorship and add MIT notice matching owned header.
- [ ] GREEN test_daniel_carrier_isolation and relevant provenance tests. Commit B7 alone.

### Task 8: D build, installer and delivery

- [ ] Rebuild pinned toolchain in /workspace/lemmylevni-tools; retain exact URL/hash errors if downloads blocked.
- [ ] Set consistent1.1.3 identity; build all base native roles from clean commit with no cached objects.
- [ ] Run all53 existing workflow CPU groups plus B1–B7; report each unavailable/failing group.
- [ ] Derive full ZIP only from sealed1.1.2 package and allowed changed files; list every unchanged SHA-256.
- [ ] Real PowerShell x86/x64 fresh/upgrade112/rollback/uninstall and profile/default preservation.
- [ ] Deliver runtime/source ZIPs+SHA256+Turkish OKU if acceptance permits; otherwise deliver source/report and clearly withhold ready-runtime claim.
- [ ] Normal authorized push/release upload; record auth/network failures without alternate bundle transport. Update Notion with identities and truthful results.
