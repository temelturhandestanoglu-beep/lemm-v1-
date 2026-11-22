# R6 — Candidate.4 D3D12 scene-depth submit coverage (read-only)

## Distinct purpose

R4 established on native Windows D3D12 WARP that a command list may execute after a retirement fence on the SAME queue. R5 proved a lease protocol in a TEST-ONLY instrumented fixture. Neither test established that all production game-owned command lists use that protocol.

R6 asks: Does candidate.4, in three specific source files, establish last-submit attribution for game-injected scene-depth copies? The present answer is UNVERIFIED / BLOCKED, not "crash reproduced" and not a release.

## Provenance

- Candidate.4 product commit: ed158614d479f67b24c8f9bcde73ad9cef3f46fd (private verified source ZIP). This repository's hosting checkpoint branch is NOT that product commit.
- Reconstruct ONLY OptiScaler/dlssnr/amd/Dx12SceneDepth.h from base Git blob 765e2f2fb8b34edbcf23acbfb123d87ff5b231ff and checkpoint/2026-11-22-fg-candidate4/source-changes.patch. Apply 23 unified hunks by exact context. Expected final SHA256: 85b174e26dda6530c8ead6a7dfa8c31c0c7bd257ea2a3993352aa884c684de2d (Git blob prefix 0d31df5).
- OptiScaler/hooks/D3D12_Hooks.cpp Git blob: 440123119611971fbd4d0f2c1995386e3bc3272a. OptiScaler/dlssnr/submission/SubmissionHooks.h Git blob: e4caa0a4001b19521b273e87492962f5e257e9d9. Neither appears in the candidate.4 change patch.
- Command: python3 -B audits/2026-11-22-depth-submit-coverage-r6/verify_r6.py
- Five deliberate contract mutations must be rejected. No product binary, model or vendor asset is involved.

## Findings and exact limitation

1. Tracker::OnBarrier appends a copy to the GAME command list; D3D12_Hooks invokes it at ResourceBarrier. Protecting only our own conversion command list cannot prove the game list's eventual ExecuteCommandLists completion.
2. Tracker::Retire uses a three-CPU-frame graveyard and then calls q->Signal(fence, value) on its Present queue argument. No proof in that function establishes a last-use fence after the FINAL submission of every game-owned list.
3. SubmissionHooks.h does have a hooked ExecuteCommandLists and passive before/after observers. Its IsArmed() proxy-expansion branch is distinct; a passive observer cannot be assumed to cover every proxy submission. Audit real registration sites and alternative queues before changing production.
4. The static check cannot rule out additional instrumentation in files outside its three-source scope. No actual game late-submit, GPU use-after-release, FPS gain or neural-frame display was measured.

## Production acceptance gate

Track recording lease, reset/close, game and proxy ExecuteCommandLists, queue identity, owner epoch, final-use fence, A-B-A transitions, resize and device loss. If an external game list cannot be observed reliably, quarantine the object and suppress affected guides rather than treating an old fence or three CPU frames as proof. Only after a working production patch should new Windows WARP positive/negative and physical RX 9070 XT game acceptance be performed.

Do NOT merge old R3 patch on the strength of R5. No final build, product ZIP, vendor model, private host or release in this branch. A passing R6 check proves the SOURCE COVERAGE GAP is recognized, not repaired.