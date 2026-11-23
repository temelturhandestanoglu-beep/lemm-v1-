# Daniel NR first-present queue discovery implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let the verified Daniel host resolve the actual swapchain creation queue when Daniel supplies NR and another provider supplies FG.

**Architecture:** Reuse the existing per-swapchain queue association and host-only GetDevice fallback. Admit this compatibility endpoint for the launch-frozen Daniel NR selection as well as active Daniel FG. Do not guess a global queue or change vendor code, model admission, FG selection, or GPU ownership.

**Tech Stack:** C++20, D3D12/DXGI, existing native vtable adapter, Python CPU regression runner, Windows WARP and the exact NeuralHub v0.10.0-pre.1 host.

**Spec:** The current user failure evidence is `OptiScaler.previous(7).log` (e529249, Daniel NR + XeFG, no admitted NR output) and the existing `DanielSwapchainInterop.h` ownership contract. Exact host inspection establishes its first-present dependency on a device-matched creation queue; the latest log alone does not reveal its private refusal reason.

## Global constraints

- Preserve e529249's owned-list/native submission and e472's private carrier loader fixes.
- Keep native results unchanged for callers outside the verified host image.
- Use the launch-frozen NR kind, not a pending menu preference or host-start timing.
- Only bind a DIRECT queue whose canonical device matches the swapchain.
- Preserve retry, resize invalidation, COM lifetime, and original return values.
- WARP lifecycle evidence is not vendor-model inference or RX 9070 XT game acceptance.

## Review focus

- Daniel NR with XeFG, ANR or FG off must not require Daniel FG selection.
- Pending menu changes must not alter launch-time NR ownership.
- Early swapchain creation before asynchronous host start must remain bindable.
- Foreign callers, wrong devices and non-DIRECT queues must keep the existing rejection behavior.
- Pending binding, interface aliases and explicit-queue resize must preserve their lifetime guarantees.

## Task 1: Reproduce and correct admission

**Files:** `DanielSwapchainInterop.cpp/.h`, `DxgiFactory_Hooks.cpp`, existing `test_daniel_swapchain_interop.py` and its fixtures.

**Interface:** Add `DanielSwapchainInterop::Wanted()` as the shared active-FG/launch-NR admission predicate. Existing Bind/TryBind/RetryPending signatures stay unchanged.

- [x] Extend the actual-production CPU fixture with NR-only bind, actual native factory helper, pending-retry and foreign-caller controls; preserve a red e529249 receipt.
- [x] Replace only the three FG-only admission checks with the shared predicate.
- [x] Run the full existing interop fixture with the added cases under ASan/UBSan; review the diff independently.

## Task 2: Verify the native host boundary

**Files:** `tests/nr_present236/`, `.github/workflows/v236-nr-present.yml`.

- [ ] Create a real WARP D3D12 swapchain before HostStart so its creation is absent from the host map. Run the full product association and public host bootstrap/present path.
- [ ] Use identical baseline/fixed probe sources; require a baseline queue-discovery failure and fixed actual-host lookup, with real native external callers retaining E_NOINTERFACE.
- [ ] Keep model absence and unsupported WARP inference explicit; use public APIs only. Preserve logs, hashes, source bindings and bounded process outcomes.

## Task 3: Build and deliver the confirmed change

- [ ] Run the project's CPU workflow and relevant native regressions on frozen source.
- [ ] Build and compose the complete package using the existing source-bound release recipe; run its required installer gates.
- [ ] Verify final binary/source identities and archive, preserve evidence, replace the four existing deliverables, and state the tested boundary precisely.

Execution is already authorized by the ongoing repair-and-deliver request. Root implements production; independent workers prepare tests and review evidence.

## Execution ledger

- Task 1 regression: the same actual-production fixture compiled on e529249, with eight NR admission failures and 45 passing controls. The three-guard correction passes all 53 cases under ASan/UBSan. Required sibling factory/retry fixtures were adapted to the new shared dependency/API and pass 24/24 and 34/34 cases; their prior compile failures were retained.
- Review: the XeFG native HWND factory path is reached before the Intel outer swapchain and DX11/DX12 bridge are returned. The real-FG proxy exclusions are preserved.
- Ruling: preserve the existing composition-swapchain route in this repair. Its missing association predates this change and is outside the observed DX9/XeFG HWND failure. A forwarding proxy there also requires separate retained-native retry ownership; adding only a bind would leave an incomplete route. Cost: this release does not claim to fix Daniel queue discovery for composition-window games. Follow-up must test retained proxies and pending installation together.
- Packaging: migration now starts from the exact delivered e529 package; the e0bb installer origin and its two patched file hashes remain unchanged. The real previous-package verifier accepted e529 and rejected the obsolete delivery and altered expected pins without changing package bytes.
