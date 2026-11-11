# NR transient scene-cut guard Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans for native execution.

**Goal:** Avoid whole-frame NR history resets for structurally unchanged fog/flash inputs while keeping cut safeguards.
**Architecture:** Existing histogram cut, then bounded spatial confirmation on the same GPU list; share scalar math between HLSL and CPU tests.
**Tech Stack:** C++20, D3D12, DXC cs_6_0; current cross toolchain.
**Spec:** ../specs/2026-11-09-nr-transients-design.md

## Global Constraints
- Keep preview2 D3D9 change, model/INI/UI behavior; no GPU validation claim.
- Fail conservatively when history, structure, or shader pipeline is unavailable.

## Review Focus
- Flat/opaque fog cannot establish scene correspondence: keep original decision.
- Source/size/settings discontinuity must not compare stale samples.
- Unrelated cuts with similar average brightness must remain cuts.
- Descriptor ring covers two added dispatches across all16 in-flight frames.
- Shader output matches CPU policy; no changes to legacy bytecode consumers.

## Task1 — spatial evidence policy and regression
- [ ] Record synthetic additive-fog failure under the existing histogram policy.
- [ ] Add tests/nr_transient_guard.cpp covering affine veil/exposure, hard cuts, flat/invalid/clipped inputs, incomplete spatial support.
- [ ] Implement SceneTransientPolicy.hlsli shared CPU/HLSL math and two-stage shader; build reproducible embedded bytecode.
- [ ] Run CPU tests, ASan/UBSan and DXC compile/hash checks.

## Task2 — F5 integration and delivery
- [ ] SceneCut_Dx12 adds optional pipelines, state rows and detector argument; history lifecycle tracked independently. Default remains disabled.
- [ ] OpticalFlow forwards internal flag, F5LegacyFlow enables/logs it; pipeline failure leaves old detector.
- [ ] Verify descriptor capacity/lifecycle and source routes, rebuild affected consumers, run regression groups.
- [ ] Package preview3 with preview2 d3d9.dll, source delta, hashes and honest test report; persist outputs.
