# FG and depth settings: bounded performance correction

## Intent and authority

Mustafa requested the next correction round to inspect FG performance and settings such as depth that previously reduced FPS. This continues the authorized NR/FG bug-finding, package/source delivery and project-memory work. Routine reversible implementation choices are delegated by that request; this document records the implementer's choices, not a separate user approval claim.

Baseline is the immutable candidate.3 source `7b63c219e046db6ba07d78cfc6395f727526dff4`. Its 24 CPU workflow steps, six PE builds and source restore have passed; its package installer/artifact gates continue separately. This branch may implement independently while those gates finish, but candidate.4 release acceptance requires completed candidate.3 baseline delivery and all new gates. Never edit candidate.3 source, package, reports or archives.

## Evidence and scope

Five current-source defects are evidenced under `work22-perf/evidence`. Counts below are controlled API operations, not GPU time or FPS.

1. D3D11 bridge capture tests: all FG/NR/FSR consumers disabled with a retained FG object still produce 30 depth draws in 30 frames, and 30 host SRVs. Full Present reachability was independently read; no separate depth debug/screenshot consumer was found. The texture ring is reused three times, so the historical heap explosion is not reproduced.
2. Native D3D12 depth: off/on on the same queue/size and null-queue recovery leave tracking inactive; old depth may return. The tracker must restart sampling safely, not merely flip one boolean.
3. Native D3D12 depth: once the standard/reversed convention is known, histogram clears, atomic counts, readbacks and Maps continue despite having no consumer. Necessary depth conversion still runs once per accepted frame.
4. Daniel D3D12 FG: completed full Off is reissued on every unchanged disabled frame; 120 frames issue 120 DLSSG Off and 120 Reflex Off, and initial deactivation can send two pairs.
5. FSR DX12/Vulkan pacing: disabling custom tuning consumes the change flag without restoring SDK defaults. Custom 0.75 ms / 0.4 remains active after the UI is off.

Primary preparation records: `evidence/depth-audit/{AUDIT.md,HANDOFF.json}`, `evidence/depth-audit-independent/{REVIEW.md,review.json}` and `evidence/fg-perf-audit/{AUDIT.md,HANDOFF.json}` in the parent work directory. Preserve RED receipts; do not overwrite or relabel them.

## Approach and tradeoffs

Use the existing render paths and SDK contracts, with consumer-intent checks, explicit sampling lifecycle and acknowledged provider state. A broad resource-pool or scheduler rewrite would alter unrelated ownership and timing; this request and evidence support smaller corrections. This is the implementer's chosen approach. No new backend, model, quality preset or global performance mode is added.

The result must reduce only proven redundant operations and make off/on settings apply correctly. No safe fence, queue ordering, mandatory depth conversion or failure-recovery retry may be removed to improve a counter. Existing C3 native Vulkan admission, XeLL retirement and Vulkan guide/source lifetime protections remain intact.

## Depth contract

- Capture requires a current FG request, NR request or legacy FSR request. Use intent, not provider `IsActive()` alone, so initial FG startup and prewarm work. Run Deactivate/EvaluateState even when capture is skipped. Stop native tracking without destroying/recreating the ring every idle frame.
- Valid same-owner re-enable must clear stale candidates, copied-frame freshness, published depth and convention samples. `ListState` mark/draw data must not survive the pause; retain list object addresses because thread-local caches point to them. Sticky failures must stay quarantined.
- Pending histogram samples must carry the current sampling generation or be logically discarded when Select/Drop/rearm changes their meaning. Never zero allocator/slot fence or retirement values to discard a sample.
- Copy freshness must identify the buffer/sampling lifetime it populated. If a copy for source A is recorded and the same Present selects a different-format source B with a new capture buffer, that old copy cannot trigger B conversion or advance B warmup. An equivalent-format source rotation that actually reuses the same buffer keeps the existing reuse contract.
- Keep the existing 30-frame confidence threshold, ambiguous-convention fallback and equivalent-format rotating-source reuse. Owner/size/source changes still reacquire appropriately. Paused or prior-source data cannot satisfy new warmup.
- Once convention is known, issue no histogram clear, histogram atomics, readback copy or Map for new frames. Continue conversion, inversion, output ownership, state transitions, per-slot completion and retirement. Existing in-flight statistics must drain or be discarded safely.
- Review ruling D24-R1: each conversion slot owns its shader-visible descriptor range until that slot's fence completes. A newly selected capture buffer cannot rewrite descriptors consumed by an older in-flight conversion; reuse the existing heap with bounded per-slot ranges instead of adding per-frame allocation or a global frame wait.
- Review ruling D24-R2: the qualified native `FinalImageFrameGen` bypass must stop logical depth tracking when its target/queue/runtime becomes unavailable. The actual caller must reach this pause contract before returning. Foreign or excluded source calls must preserve the current owner's tracker; GPU resource retirement remains unchanged.
- If the embedded HLSL changes, compile the exact new shader with the available real SM5 compiler. CPU replay alone is insufficient shader validation. Physical shader execution remains unverified.

## Daniel full-Off contract

- Optimize only the implicit idle call site in `EvaluateStateUnderLock`; explicit `DisableInterpolation` requests keep their semantics.
- A completed full Off must be proven for the same context, viewport, setter identity, owner and option generation. `_isActive == false` or a retained-Off acknowledgement alone is insufficient.
- Rejected/busy Off, inactive-but-SDK-On startup, retained-to-full shutdown, external options mutation and a reentrant stronger release request must still request/retry full Off.
- Unchanged disabled frames after acknowledgement issue zero further DLSSG/Reflex Off calls. A normal active-to-disabled transition sends one successful pair. Healthy active Reflex behavior is unchanged.
- Use existing option admission/epoch mechanisms; any internal helper needed to read acknowledgement must preserve concurrency and reentrancy contracts. No new public API is required.
- Review ruling DANIEL-1: the actual DX11 host, native D3D12 and D3D9-to-D3D12 callers must not pre-call `Deactivate` before the guaranteed disabled Daniel `EvaluateState` call. The exemption requires both raw FGEnabled and effective IsFGEnabled to be false. Enabled/effective-On missing guides, ANR/XeFG, retained guide holds and pending format recovery keep their existing behavior. Explicit lifecycle Deactivate remains forceful.
- Integrated ruling FG24-INT-1: deferred disabled evaluation must preserve checked cleanup even when terminal Daniel worker health or unavailable runtime/local swapchain prevents normal evaluation. Retained guides still follow retained Off, queue retirement, full Off and SDK free; pending format clears only after accepted Off. Failed retirement remains retryable. Healthy idle acknowledgements and effective-On behavior remain unchanged.
- Ruling on Reflex ownership: eligibility to skip implicit idle work requires successful DLSSG full Off and successful Reflex Off from that transaction. A missing/rejected Reflex setter leaves this optimization ineligible and retryable; it does not change the existing public Off return/resource-release contract, which may accept DLSSG Off alone. After both were acknowledged and FG remains disabled, a game-only Reflex change belongs to the game and must not be overwritten by idle polling. Explicit later Off calls retain their current force/retry behavior. A changed Reflex setter identity invalidates the idle receipt. No global Reflex hook or ownership policy is added.

## FSR pacing contract

- Scope is FSR swapchain tuning; it is not an ANR, Daniel or XeFG knob.
- Track custom-applied and pending restoration for each swapchain context lifetime. An initially disabled new context uses its own defaults without a redundant SDK call.
- Disabling a previously customized supported context applies pinned AMD defaults: `safetyMarginInMs=0.1`, `varianceFactor=0.1`; DX12 also `allowHybridSpin=false`, `hybridSpinTime=2`, `allowWaitForSingleObjectOnFence=false`. Vulkan uses the first two fields.
- Do not change saved custom configuration. Re-enabling applies those saved values again. Clear pending/applied state only after the corresponding SDK success; failures remain retryable.
- New/replaced contexts, absent contexts, unsupported versions and repeated unchanged frames need explicit behavior. Existing support floors remain DX12 FSR 3.1.3 and Vulkan SDK 1.1.3. Do not repeatedly call an unsupported API.
- Review ruling: publish an immutable settings snapshot and monotonic command generation when the UI submits Enable Tuning or Apply Timing Changes. Each context independently acknowledges that generation; one context cannot consume another's command. A failed retry uses the submitted values, not later unapplied slider edits. A newer explicit command supersedes an older pending one. Never hold the shared command lock across an SDK callback.
- Before any published command, a new context may bootstrap from stored Config; after a command exists, new contexts use the last submitted snapshot. Recreated owners, including a reused context address, cannot acknowledge a previous lifetime's in-flight operation. No settings/quality default or Config value schema changes are required.

## Non-goals and reporting limits

Do not change NR models, visual-quality defaults, `NrSourceDetail` default-off, anti-cheat behavior, unrelated ABI exports or installer transaction logic. Do not optimize by globally disabling depth or lowering a multiplier. ExtraPacing high-count behavior is an unconfirmed separate lead, not an accepted defect in this round.

The old BO2 Test5 report (15 FPS, approximately 55 ms bridge wait, heap growth before depth) is historical. These fixes do not establish that its original cause is reproduced or solved. No physical Windows game/GPU, private vendor host/model, FPS, input latency, 1% low, ghosting or HDR validation is available here.

## Delivery and acceptance

Produce `2.2.0 candidate.4` only after the scoped fixes, independent code review, fresh final CPU workflow, six Windows PE builds, actual candidate.3-to-candidate.4 installer matrix and independent artifact review pass. Run new workflow step bodies before freezing to catch CLI integration mistakes. Keep current source and binary identities exact; archive full current source with standalone history and offline restore proof. Save package, source and evidence ZIPs, human/machine reports and checksums; persist a private GitHub checkpoint and update the three existing Notion project-memory pages. Preserve candidate.3 as the prior verified delivery. Release remains a candidate and carries the physical-test limits.
