# Daniel D6 adapter identity implementation plan

> **For agentic workers:** Execute the single production fix with the test-driven-development and verification-before-completion workflows. The user has already authorized continued integration and fixes; do not introduce an approval pause for this local reversible work.

**Goal:** Return the native DXGI adapter identity to the verified, pinned Daniel host so its AMD kernel selection can see the actual GPU.

**Architecture:** Keep the existing game/Streamline spoofing policy. Exempt only calls whose return address belongs to the verified host image, using the existing nonblocking `DanielRuntime::IsHostCaller` classifier. Preserve the complete native descriptor and HRESULT in all four GetDesc variants.

**Tech stack:** C++20, DXGI/D3D12, existing LLVM Windows cross-build, executable CPU boundary tests.

**Spec:** `docs/superpowers/specs/2026-11-16-daniel-dlss-mfg164-design.md` and the user's same-menu/no-extra-app/preserve-other-components requirements.

## Evidence and limits

- D5 source is `3fc7b0ba82d918c648f095953b40707169e1f5c6`.
- New `daniel-mfg.log`, matching PID 5716, verifies the FG weights and a D3D12 device, then sees an RTX 5090 (`10de:2b85`) on the RX 9070 XT's LUID/AMD driver. Compute rejects the unknown gfx target and CreateFeature is refused for that explicit reason.
- `Dxgi_Spoofing.cpp` logs the native descriptor before changing it. Its existing runtime exemption omits the Daniel host. The host's own `GpuSpoof=Off` does not disable Opti's independent spoofing.
- The matching Opti capture has 3,219 failures; the later Daniel log includes 3,229 for that PID. Preserve the differing capture endpoints.
- This fix targets the demonstrated identity failure. CPU tests and a Windows cross-build do not prove subsequent GPU self-tests, interpolation, or visible generated frames.

## Global constraints

- Daniel remains inside OptiScaler's existing menu; no additional user application.
- No forced AMD identity, global spoof switch, private host RVA call, binary patch, fake capability result, or silent FG fallback.
- Existing D2/D3/D4/D5 protections, NR, ANR, XeMFG, FSR inputs and runtime/model/settings files remain intact.
- No GitHub remote writes; the prior approval-review restriction has not been overridden by the user.

## Review focus

- Exact host range versus another module with the same basename.
- All GetDesc/GetDesc1/GetDesc2/GetDesc3 variants, including VRAM override.
- Real AMD/NVIDIA/Intel/Microsoft identities returned without fabrication.
- Game and Streamline queries still receive their configured spoof; runtime/Mochi exemptions remain.
- Descriptor failure/result preservation and no cross-thread/global skip state.

## Task 1 — Restore the host's real adapter view

**Files:** `OptiScaler/spoofing/Dxgi_Spoofing.cpp`; `tests/test_daniel_adapter_identity.py`.

- [x] Write a test that executes the real four hook bodies and existing host classifier with controlled COM/module boundaries. Expected descriptors are literal fixture identities, not computed by production helpers.
- [x] Run against D5 and retain RED evidence that verified host calls receive a spoofed identity while control callers behave as before.
- [x] Add the Daniel runtime include and a narrow verified-host exemption at each hook boundary before descriptor modifications. Do not change other spoofing conditions.
- [x] Re-run the same test for GREEN: 9/9 groups passed with the final fixture; D5 had 4 failed groups and 5 passing controls.
- [ ] Inspect the fresh independent review against the frozen source; packaging requires a clean review.
- [ ] Commit the source/test/plan and freeze source identity.
- [ ] Run the established 63-group suite plus the new behavior group, and clean-build the core DLL from the same commit. Native Windows/GPU/game execution remains explicitly false.
- [ ] Verify PE/export compatibility, package DLL hashes and ZIP integrity; deliver the cumulative core-only hotfix, source delta, report and evidence.

## Progress / decisions

- Root implements production; the source agent owns the new regression test. A fresh reviewer checks the final scope. Existing independent log/native analysis is reused.
- Native in-game acceptance remains open until a new user execution reaches actual Create/Evaluate/presentation. Do not convert this code fix into a universal stability claim.

- Ruling: run the independent review in parallel with build/regression work against a frozen commit, and block packaging on its result. This preserves exact review/build identity and avoids an idle build queue. Any required code change invalidates the frozen checks and is revalidated.
