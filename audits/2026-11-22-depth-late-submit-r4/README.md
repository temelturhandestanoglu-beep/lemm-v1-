# Lemmylevni candidate.4 — R4 late D3D12 queue submission evidence (2026-11-22)

**Classification: successful real Windows/WARP negative ordering witness, NOT a patched production acceptance or game success.**

## Exact provenance
- Current completed product candidate.4 source commit: `ed158614d479f67b24c8f9bcde73ad9cef3f46fd`. Source ZIP SHA-256: `edf6544b200ceb280e19e35502a6a78798743d10b31f87d47115caa0f2d54cce`.
- Production `OptiScaler/dlssnr/amd/Dx12SceneDepth.h` SHA-256: `85b174e26dda6530c8ead6a7dfa8c31c0c7bd257ea2a3993352aa884c684de2d`.
- R3 **unmerged proposal only**: `Dx12SceneDepth.patch` SHA-256 `3c3ae8bd1f429c1e340cd869fcf70992857896abd1999771328d69d0501014b1`, in separate audit parent branch.
- New independent test source: `native-late-submit-warp.cpp` SHA-256 `4ddc78e2cc5d387ec377a58df63d702b1f152ff0f04ee8d3fa108bb41aa83cb1`; strict Python oracle: `50a1ce3bf3cfd7450fbf72f2d3afb88ce826b15761626210a189ba38434c91e3`.
- Exact R4 test HEAD `5cb7f0dd0932ef9bab06b6583747b2b06f620524`; Actions PR merge SHA `f50f98ac4f9f85d58c508b9d31905225d999c218` (do not confuse).
- [Actual Windows run 45008013071 / job 137163834266](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/45008013071): **completed/success**; Windows Server 2025 WARP, Visual Studio 2026 MSVC /W4 /WX, native program exit 0, exact oracle 0, 27 deliberate invalid receipts rejected. Test binary SHA256 `816fb175d9c6f38e477ac64390b251041476346b81ae1e02823fb4c7d1d8c004`; native receipt SHA256 `6a250a016e27dc595e51101366d7459ff051b78af6844cf1382bb493f2896487`.
- Original *complete* 20,768-character Windows job output: `R4-WINDOWS-job.log`, Git blob SHA-1 `c592a9795e3d90f98e50d31ee6a030fbbb4795d2`. GitHub file bytes were re-read and compared directly with original Actions job log text: equal.
- Machine-readable pinning and acceptance limits in `R4-VALIDATION.json`.

## New negative case (not a rerun of earlier cross-queue R2)
1. A real D3D12 DIRECT queue A is signalled with retirement fence value 1.
2. AFTER that signal, a pending `A.Wait(gate,1)` is inserted, then a *previously recorded* command list is submitted; the list copies 256 bytes via real GPU `UPLOAD -> DEFAULT -> READBACK` resources. An A last-use fence value 2 follows.
3. Before the CPU opens the gate, the retirement fence value 1 has already completed, but A's GPU copy (value 2) cannot complete. B's independent queue also signals successfully.
4. Nothing is freed early; only after CPU releases the gate is the second A fence completed. The entire 256-byte readback matches, device remains healthy.
5. The fail-closed Python oracle accepts exactly the 13 expected native receipt fields and rejects 27 missing/corrupted/unexpected-field scenarios.

This demonstrates that **even the original queue's correctly placed retirement Signal does not cover future submissions on the same queue**. CPU frame-count delay is a heuristic, not a last-submission barrier. It does **not prove** that any specific game, OptiScaler hook, or NeuralHub host actually submitted a late list in operation.

## Engineering acceptance before a production merge
Instrumentation must attribute the GPU command-list work that references a depth buffer to actual `ExecuteCommandLists` submissions and queue identity. Retirement must prove a complete last-use submission boundary per resource (including possible late game submissions and handoffs), or keep the resource alive / disable the native guide; arbitrary N-frame delays or a same-queue signal alone do not close this gap. Then perform full patched PE compilation, native positive/negative tests for A-B-A/resize/device-loss and source-level independent review. Full Windows 11 RX9070XT game + unchanged private NeuralHub host/model + physically observed generated frame and performance/image quality remain **open**.

The candidate.4 release, older R1–R12 evidence, Daniel private files, installer, settings and user features were not modified. No new product ZIP, PE or stable/final release. See also [test-only draft PR #7](https://github.com/temelturhandestanoglu-beep/lemm-v1-/pull/7) (must not merge).
