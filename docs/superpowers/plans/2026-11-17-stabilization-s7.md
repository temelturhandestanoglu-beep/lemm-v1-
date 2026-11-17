# S7 — Daniel success-qualified DLSSG options cache

Continuation of the approved D6/S1-S6 stabilization sequence. Base S6: 5effe82ee4fab7edea138a181b1a1568a56433e7, tree 9756064d5db0bfb79d438d4d62ea4b0c3704a0f4.

## Contract
Only a prior successful, unchanged, known-version DLSSG eOn/eDynamic request in the same viewport, setter and observable context epoch may omit a redundant setter. SDK failure, Reflex failure/missing entry, any pending disable, health fault, context reset, another writer or setter/viewport change must invalidate reuse. Never suppress eOff/retain/release, feature evaluation, resource tags, constants, physical Presents or Reflex calls. Preserve native/ANR/non-DLSSG paths, options values, models, SDK versions, settings defaults and Turkish UI.

## Execution
1. Restore exact S6, verify archive hashes/CRC/git tree; run the full local workflow unchanged.
2. Compile actual Common declaration/methods in a CPU harness; observe redundant-call regression on S6, plus no-cache controls and reset/failure/concurrency scenarios.
3. Add the smallest cache and observable mutation/context invalidation boundaries. Keep Reflex uncached: it is global and has writers outside this feature.
4. Re-run old lifecycle/failure/guide-hold/telemetry groups; extend fixtures ONLY for actual new declarations, not to weaken assertions. Verify SDK fields, structure version and chained-structure refusal.
5. Run entire local workflow plus targeted Common/host groups, review actual diff, create a new commit and cumulative D6 bundle. Save Library, read back, restore in independent repo, re-run targeted tests. Record final commit and precise limits in Notion guide/log.

## Rulings
- Use this freshly restored private clone on stabilization/s7 as the isolated workspace; no shared branch or game files are touched.
- S7 omits redundant DLSSG setters only. It intentionally does NOT cache Reflex. Cost: fewer calls saved, but game/global Reflex changes cannot be hidden.
- SDK/OS boundaries are test doubles. This is not a native Windows DLL, real SDK or RX9070XT game acceptance. FPS/ghosting improvement remains unmeasured.
- Epoch tracking covers mod-observable context and setter boundaries, not arbitrary unhooked third-party DLL internals. In doubt resend. It is a cache invalidation tool, not a new cross-provider locking system.

- Review ruling: ambiguous epoch during an ACTUAL successful SDK call only prevents cache admission; preserve the existing success result. Ambiguity during a cache hit rejects that hit. Never suppress VRAM-estimate requests. Capture the submitted viewport before callbacks.
