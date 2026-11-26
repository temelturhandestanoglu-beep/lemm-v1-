# Lemmylevni 1.04 stability design — 2026-11-26

## Intent and authority
Implement the attached deep-research-report.md against the exact 1.03 rc1 production source 82267b8a0402b99c930b62a4b70336cfeccb5040, then deliver one installable next-version ZIP with truthful evidence. The user authorized implementation and packaging, and previously asked not to be stopped for routine choices or asked to run tests.

## Scope and decisions
The next version is 1.04 rc1 (candidate until physical acceptance is measured). Use the existing C++/D3D12/Vulkan implementation and build recipes. Each fault family is fixed and tested separately. Root coordinates disjoint implementation work and one independent integration review.

Considered approaches: wholesale upstream replacement would lose custom contracts and expand regressions; disabling features or reducing quality violates requirements. Selected engineering approach: audit exact upstream changes, port bounded fixes into their existing licensed component, implement missing temporal/submission invariants locally.

## Required behavior
1. FSR4 custom AE uses physically separate exposure/history resources for independently replayable recordings. It preserves temporal history only with proven ordering; old recording references are immutable until Reset/final Release and completion. 2/3/4 active recordings must make normal progress for thousands of evaluations.
2. AE failure must not silently use stale/uninitialized exposure. The NGX integration must return a valid current real-frame fallback whenever available and report failure if no valid output can be produced.
3. Audit every Streamline/ReShade proxy-to-real ownership conversion. Borrowed pointer replacement must acquire the real reference before releasing the owned proxy. Preserve borrowed-only semantics.
4. One owner for command-list proxy/submission hooks. Reentrant forwarding must produce one physical execution and one receipt, without suppressing genuinely different nested submissions.
5. XeFG/XeLL initialization is transactional: every failure releases acquired state, never reports a nonexistent context as success, and permits a clean retry. Device identity must match the actual device, including ReShade.
6. Unsafe render pass/query/predication/bundle recording passes through without forced NR split; the next safe recording may resume.
7. Resize/teardown invalidates retired swapchain/alias generations without prematurely releasing pending GPU uses. Review DX11/DX12 shared-backbuffer handover and queue selection.
8. Mochizuki ACO validates push layout and falls back to the driver compiler on supported compile failure without changing model or quality. Measure source-side allocation/high-water and first-use boundaries where existing interfaces support it.
9. Preserve frame identity, F5 confidence association, 75 ms soft/200 ms hard controlled IPC budget, stage-specific Daniel diagnostics and existing safe asynchronous preparation.

## Constraints
No silent changes to model, quality, resolution, pass count, Reset Warm-up or Fast selection. No new FG, sharpening, BFI/interleave/foveation or model profiles. No proprietary private-RVA hooks, fake Present or reverse-engineering. No GPL code in MIT component. Retain existing user's authorized package inputs; do not add new proprietary/model payloads. Streamed/lazy weight upload is conditional on physical memory and bit-identical evidence, not mandatory without measurements.

## Verification
Use actual production functions for CPU fault/regression tests, with modeled native boundaries explicitly labeled. Run the existing full CPU workflow and all Windows cross-build roles from a clean pinned source; exercise install/upgrade/rollback and settings preservation. Audit the final ZIP and manifests against real bytes. Do not label cross-builds or software Vulkan as physical RX 9070 XT/Windows game acceptance.

Physical acceptance remains separate: Warhammer, Resynced, AC IV x86 configurations; 50 resize/alt-tab/fullscreen cycles; 60-minute soak; PresentMon/ETW/DRED/VRAM and actual generated/displayed counters; existing K01–K14 thresholds. Never fabricate those results.

## Delivery
One 1.04 NR-inclusive installer ZIP, implementation/evidence report, hashes and retained source changes/checkpoint. Existing release artifacts remain unchanged. Record each report item as implemented, already present, conditional or externally unmeasured.

