# Lemmylevni 2.3 — release scope and acceptance

Mustafa authorized completion of the unfinished work, proper stability tests and simulations, useful current upstream changes, and delivery as version 2.3. His follow-up explicitly adds review of MFG-Unlocker v1.7.2. No additional routine approval is needed. This supersedes the old 2.2-final product label; the previous work and evidence remain intact.

## Baseline and preserved behavior

- Product baseline: 2.2.0 candidate.4, `ed158614d479f67b24c8f9bcde73ad9cef3f46fd`.
- Continuation source: `212f0d0ec8ecee29857c021be91b27346e3264bf`, isolated local branch `work/lemmylevni-2.3`.
- Target: Windows 11 / RX 9070 XT. Preserve NR resolution, model and quality defaults, Fast/Interleaved defaults, FG multipliers, Turkish UI, private models, user configuration, and all existing providers and bridges.
- Completed F5 exact-output reductions, bounded actual-OOM recovery, exposure-probe registration fix, and native recording/freshness fixes are inherited, not reported as newly rediscovered.
- A final label is a source/package release identity. It does not assert physical RX acceptance, private Daniel host acceptance, universal game stability, lower latency, or measured FPS/VRAM improvement.

## Chosen approach

Finish the bounded native ownership model and tests first. Keep the customized core and its ABI. Update independently distributed dependency bytes only after provenance, ABI and package verification. Port small relevant upstream fixes with a reproduced test. Do not replace the customized OptiScaler or Mochizuki runtime wholesale.

The alternatives of importing an entire current upstream fork or enabling new provider paths by default would change unrelated behavior and invalidate the existing acceptance boundaries. They are outside this release. An optimization with unresolved cancellation/ownership semantics is excluded even when its nominal memory saving looks attractive.

## Required work

1. Source-bound Windows WARP acceptance for late submission, replay/reset, exact queue ownership, consumer overlap, Signal failures, and actual hook callbacks. Use asymmetric image readbacks and independent receipt checks; distinguish extracted-callback coverage from a complete injected product/game test.
2. Repair stale CPU fixtures while preserving observable behavioral checks. Old tests that require the removed blocking depth-ring design are explicitly retired or replaced with nonblocking snapshot/lease contracts. Never count the old 32 assertions as unchanged passes.
3. Complete the deferred model/geometry retry-countdown key-return fix without changing admission, probes, backoff or allocations. Investigate partial Vulkan allocation cleanup only with focused executable evidence.
4. Add the applicable missing Agility runtime-file guard from upstream `80a79665f07ae0f42ce2f34107f68247a835442a`, adapted to this source and nonthrowing file checks. No frame-rate claim.
5. Review MFG-Unlocker v1.7.2 (`d3cf74c23621671a1a5ca4ffbddeb8dc43d5f9f7`) versus the pinned v1.7.1. Verify official release archive/DLL checksums, exports, notices and install routing. Keep experimental standalone NVIDIA XeMFG and new host-provider paths disabled/unclaimed unless fully integrated and verified. Review relevant OptiScaler-fork crash fixes individually rather than replacing the core DLL.
6. Mochizuki lazy Look allocation is conditional: a mid-record allocation/descriptor failure must clean partial resources and preserve the required first layout transition on retry. If that transactional guarantee is not verified, retain the current allocation strategy. Broader network rotation and new preprocess fusion are excluded.
7. Freeze the integrated source. Run all actual CPU workflow steps, production shader differential/continuity tests, native Windows tests and meaningful long-session state traces. Rebuild all six owned Windows components from the frozen source; validate Match, Smooth and exposure shader identities.
8. Build complete 2.3.0 final product/source/evidence archives. Run real C4-to-2.3 install, repair, rollback and uninstall plus negative archive/manifest cases. Restore the complete source archive independently and compare identities. Preserve the optional user-supplied Daniel payload and model handling.
9. Independent final code/spec review, exact source/evidence manifest, durable GitHub checkpoint and Notion continuation record, then deliver the actual release files with factual test scope and remaining physical acceptance.

## Evidence rules

Each result records the tested file hashes or frozen revision, command, exit code, and scope. A compile is not GPU execution, a modelled fence is not native completion, an API success is not visible Present, and older evidence is historical. Native readbacks must be checked independently from the producer's success text. Platform gaps are stated rather than silently skipped.
