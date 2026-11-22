# D3D12 SceneDepth cross-queue retirement: R3 unmerged patch proposal

Date: 2026-11-22. **Status: proposal only / not integrated.** No game or Windows build of this patched header has run; not a product release. Parent checkpoint: native R2 audit `513773e58059cc326e0bfbdcf481afd111b22c05` (its actual Windows workflow source commit: `4d1fbaf608a1f219f4dbc03f5db2e675c7d497a8`). Production remains candidate.4 `ed158614d479f67b24c8f9bcde73ad9cef3f46fd`.

## Source identity

Full source ZIP 476096529 bytes, SHA256 `edf6544b200ceb280e19e35502a6a78798743d10b31f87d47115caa0f2d54cce`. Exact original `OptiScaler/dlssnr/amd/Dx12SceneDepth.h` SHA256 `85b174e26dda6530c8ead6a7dfa8c31c0c7bd257ea2a3993352aa884c684de2d`. Proposed patched header SHA256 `dcaab2fc1856b577423ce771623c583c64d3ac88f119797d223c633e75131919`. Patch SHA256 `3c3ae8bd1f429c1e340cd869fcf70992857896abd1999771328d69d0501014b1`; remote Git blob `b8a93c2b6faf46487e8df640d2724630a5cafa20`.

Patch location: [Dx12SceneDepth.patch](Dx12SceneDepth.patch). Apply only against the exact archived source, **not** the checkpoint repository root; that repository contains audit/checkpoint files rather than complete production source.

## Design in the proposal

* Active D3D12 queue becomes a strong COM reference. Each retired object retains the queue that performed its last known GPU work via its retirement lane. Each lane has a dedicated fence, rather than using the shared conversion fence.
* Retirement still defers for three CPU frames; after that its original queue enqueues its fence signal. A signal failure leaves objects in the graveyard. The scheduled release batch keeps its queue alive until fence completion.
* Same-device queue handoff explicitly issues an A fence signal followed by B GPU-side Wait before B may advance the shared conversion fence; unsupported device switch throws and the current caller can fall back. This does not introduce a CPU busy-wait.
* No Daniel, NeuralHub, F5, ANR or XeMFG source changes. Existing features and settings deliberately remain unchanged.

## Local evidence (not native Windows)

A clean temporary Git worktree with the original header passed `git apply --check`, `git apply`, `git diff --check`, each exit 0 and patched SHA match. A Linux Clang C++20 `-fsanitize=address,undefined -Wall -Wextra -Werror` mock fixture automatically extracted and compiled literal proposed `NewLane/Handoff/Retire` method bodies: compiler exit 0, deterministic mock exit 0. Five scenario assertions passed: original queue ownership, A→B Wait, signal failure retention, cross-device rejection and same-owner no-op. Four intentional broken variants were each rejected with exit 250 (assertion fail). See [TEST-EVIDENCE.json](TEST-EVIDENCE.json). These checks are not real D3D12 GPU execution.

**Open technical risks:** Full Windows compiler has not accepted this patched header. Game may enqueue late A work after its retirement signal, beyond current tracked proof. GPU device removal and shutdown semantics, rapid A-B-A resize/retire, conversion descriptor/slot lifetime, async host/model and physical display remain unverified. The source-level proposal requires independent review, actual Windows D3D12 negative/positive cases, real RX9070XT/Windows11 game/unchanged private NeuralHub host+model acceptance before merge or any stable/final claim. Never use historical WARP timing as actual game FPS or NeuralHub quality.

No product ZIP/PE, vendor host/model distribution, new release, or merge in this R3 audit.