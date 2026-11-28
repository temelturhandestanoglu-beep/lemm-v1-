# 1.1 Base R3 NR continuity repair

## Request and evidence

Mustafa reports that NR repeatedly drops out. He manually closed the game; the supplied R2 session is not a crash reproduction. The task is to repair the interruption with small changes, preserve Mochi 0.1.0 and existing functionality, test the result, and deliver a corrected 1.1 package.

The R2 log contains repeated queue-budget skips, guide resets, and same-model session rebuilds after menu edits. XeFG initially generates frames; its final reporting windows mostly lack ready guides. These observations do not identify every late guide rejection because the old diagnostic omits the producer rejection reason.

## Required behavior

- A same-source, completed FFX guide-history reset must use the SDK reset flag and retain a healthy context and its allocations. Keep the SDK's six invalid warm-up dispatches and never export stale motion.
- Source/generation/size/device changes and failed or unsubmitted recordings must retain destructive reset and ownership protection.
- A proven live compatibility control change must reach the existing runtime without tearing down the route. Structural, native-route, unknown or invalid changes must retain the existing drain and generation protocol.
- Live control changes must update settings identity when their behavior changes. Atomic INI writes, R2 migration and revision safety remain intact.
- Bounded diagnostics must distinguish pending producer work from invalid guide metadata. They must not alter admission or create per-frame log traffic.
- Keep model selection, resolution, official optimized INT4, F5, and all unrelated features. No larger wait budget, stale-guide fallback, arbitrary quality downgrade or unbounded wait.

## Acceptance and limits

Add regressions that fail against R2 production bodies, then pass with the repair. Run the committed CPU workflow and relevant additional ownership/route tests, build from one frozen source revision, validate the actual release package and installer, and retain source-bound results. CPU, software Vulkan and Windows cross-compilation do not demonstrate physical RX 9070 XT gameplay or guarantee its performance. State those limits in the delivered report.
