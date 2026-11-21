# Lemmylevni 2.2 design and release contract

## Authorization, lineage, and outcome

The user explicitly requested on 2026-11-21: “En iyi özellikleri modumuza ekle. Her şeyi hafizana kaydet. Eklentilerini kullan. 2.2 olarak çıkar”. This authorizes implementation, local release preparation, delivery of install/source ZIPs, and updates to the existing private Notion project memory. It does not establish Windows/game acceptance or authorize publishing to a remote public repository. Design decisions below are delegated implementation choices under that request; no additional approval checkpoint is required.

Base: release/2.1.0-recovery.1, commit `49b8f907420b9a9226ffa72c8ba481f60d01c7e3`, tree `f6cdb144a277cd861ac0d42e64a9ec634ada12f5`. The full original private 2.1 source was not recovered. 2.2 inherits the documented recovery lineage. The 2.1 worktree and delivered files are immutable inputs.

Reference: Janblade OptiScaler-F5-DLSSNR-Multipass v0.1.39, commit `956bb7198e819da857710f7f9ace223790a7ba55`. Port useful behavior after adapting to Mochizuki ownership and the local provider enums, rather than copying unrelated upstream implementations.

Deliver 2.2.0 candidate.1: an installable full package, complete source including offline history and verified retained shader artifacts, machine-readable and readable verification, hashes, and raw test evidence. Release metadata must not claim stable/game-tested status. Keep existing supported routes, user files, model selections, Turkish UI, ANR B20, MFGUnlocker 1.7.1, and current XeSS distribution. Private Daniel runtime/model files remain user-supplied.

## 1. Mochizuki idle release

`[DlssNr] ReleaseOnIdle=true` by default. Ten uninterrupted seconds of the user disabling NR make each existing Mochizuki session eligible for release; elapsed time is never GPU completion evidence. Re-enabling during the grace period cancels the deadline. Opt-out, unsupported older runtime, unknown queues, incomplete work or lost device keep the resources owned. No claimed VRAM saving without measurement.

Publish the effective enabled/idle preference at existing configuration and UI mutation points. A background worker receives an atomic/mutex-protected policy snapshot; it never reads mutable Config option objects directly. Repeated identical publications do not restart the timer. Pre-SR and FinalImage sessions are independent. Cold disabled NR does not create a session merely to release one.

Only the dedicated NR session is eligible. Keep F5/optical flow, FG, swapchain, shared canvases, hooks, bridge objects, model files and stored controls intact. No render/Present path gains Sleep, join, a fence wait, device-wide idle, disk IO or an unbounded new lock; preserve the 2.1 DO_NOT_WAIT contract.

Use an optional Mochizuki-only capability/export without resizing the current ABI table or Info structures. The export distinguishes Released (ownership consumed), Busy (owned, retryable), and Unproven (owned, retain for this disabled epoch). A missing capability or export means Unsupported. No changes to lmxxf/HIP ABI.

The worker has explicit lifetime ownership; no detached raw `this`. Acquire the established host locks in the existing order for the bounded transfer, then release them before GPU completion checks. Once transferred, frame calls cannot access or recreate that session until ownership is resolved. Publish cached snapshots without calling a runtime from the menu. Shutdown joins/returns ownership before host or DLL destruction, or conservatively retains a module-owned quarantine record if the existing process-exit contract cannot prove completion.

Release requires all actual D3D12 queues to have completed all session consumer/continuation submissions, all relevant Vulkan timeline/slot/fallback fences to have completed, a finished builder, and no pending recorded/replayable/untracked work. Track the real queues with strong references before partial submissions can escape. A completed Vulkan signal alone cannot cover a subsequent D3D12 consumer copy. Distinct queues require independent completion proofs. UINT64_MAX, failed Signal, removed device, timeout, orphaned/graveyard state or failed tracking never count as success. Partial cleanup must not return Released. Finished builders can be reclaimed without needing a new NR frame to call EnsureNetwork.

After actual destruction invalidate first-pass/frame/status/control-sent caches. Re-enable lazily creates a fresh session and resends unchanged current settings. Until the new work is ready, use the existing real-frame fallback. Expose route/owner, state, reason, timestamp and release count in a small host snapshot. No byte-saving estimate.

Builder-review rulings: release is all-or-nothing; Busy/Unproven never return partially cleaned resources. Only a healthy fully usable Busy session may return to the live owner. Unproven/lost/untracked cases retain or quarantine that exact owner without allocating a replacement. If enable/opt-out changes after transfer, finish the ownership decision then apply the latest policy to the same owner and session generation. A successful release becomes lazy Reloading if currently enabled; an old result cannot clear a newer generation's cache. Tests pause both transfer and result publication across off/on/off. The worker holds a reference to the host code module as well as the runtime; a failed module lease disables idle release. Loader-lock process detach only signals, never joins. Explicit unload cannot unmap running worker code; final thread/module release must be ordered safely.

## 2. XeSS lifetime and supplied-input correction

Retain live D3D12 context, feature, initialization, signature and settings when NGX ReleaseFeature fails during Init, Destroy or recreation. Unknown/null contexts do not insert map entries. Create publishes a context only after successful non-null capability parameters. A valid created-but-uninitialized context is destroyable; GetInitParams/Execute report uninitialized correctly. DestroyParameters failure is retryable without releasing the same feature twice. API ownership, not numeric handle ranges, determines which implementation handles a context. Protect same-context entry and map mutation across contexts without rewriting DX11/Vulkan behavior.

After successful feature release followed by failed parameter destruction, mark the context closing/cleanup-only. Init, Execute and common mutating setters reject it; only cleanup retry is allowed. No lazy resurrection from preserved init data. Test concurrent Init/Execute between failed Destroy and its successful retry.

The optional correction is strictly for an Unreal context whose same Execute call supplies usable native depth and velocity. Require initialized upscaled output, recognized exact render-sized 2D single-slice single-sample two-component motion texture with zero base, valid color/depth/output regions, and the same COM device identity for context/list/resources. Use 64-bit arithmetic for rectangle bounds. Render==output, padded/atlas MV, absent depth, unknown formats, mismatched devices or ambiguity preserve the old behavior. Pixel-space scales and original public init flags remain intact. The effective low-resolution-MV decision drives both NGX feature flags and NDC scale. Preserve the game's depth direction; never infer reversed Z from engine name.

No new visible setting. For compatibility only, an existing explicit `[XeSS] UnrealDepth=false` may disable the new correction; do not add this key to shipped templates or advertise automatic depth. A changed effective feature signature is committed only after successful release/recreation. Failed recreation remains retryable from the original game initialization.

Automatic scene-depth capture from v0.1.39 is excluded: its global last RDG/RHI pointer and present counter cannot establish the same Execute frame/view. The available local depth selector and Streamline token cannot repair this missing producer identity. No unused UE decoder, new memory scanner, depth copy shader, or global capture hook is added.

## 3. Turkish status page

Append “Durum” at tab index 6; preserve six existing IDs, ordering, themes and shortcuts. Use label/value rows with wrapped explanations. Display selections separately from actual fresh observations. Include game/presentation/bridge API, NR route and engine, selected and observed model/precision, Fast/Interleaved request and submission evidence, scoped motion/depth availability, FG provider and requested/SDK-accepted multiplier, and NR idle state when a reliable snapshot exists.

Use a small platform-independent view-model evaluator with real production consumers. No SDK calls, DLL loads, disk access, GPU queries, waits or raw currentFG dereferences in this page. Add try-lock reads of host caches if existing readers block. Publish control preferences at existing successful read/write points; partial writes do not invent values for other fields. Snapshot read time cannot refresh observation time.

Freshness requires nonzero, nonfuture observation time within 1500 ms, matching route/session/model and a real frame/job identity where relevant. Selected NR off invalidates old positive runtime evidence. Existing Vulkan lifetime counters are not a current route proof. Known absent input, unobserved input and stale input are different. Submitted means queued, not completed or physically displayed. Runtime FP16 compute must not be labelled FP8 just because a model filename says FP8. Local FGOutput value 4 means Reprojection, never upstream F5Low. XeFG multiplier telemetry cannot survive a switch to another provider/context as current evidence. Unmeasured display multiplier is unknown.

## Tests and limits

Use meaningful RED/GREEN tests against production state transitions/API bodies, including delayed and failed completion, ownership/destructor counts, settings preservation, retry state, both queues, two contexts and stale observations. Fake APIs model external failure; assertions must not merely repeat a standalone copy of the implementation. Use sanitizer/concurrency checks where the host harness supports them. Preserve current nonblocking Present and NGX retirement regressions.

All six shipped Windows PE roles are rebuilt from the same clean frozen 2.2 source using the existing pinned toolchain. Run the complete CPU workflow once against that frozen source, installer lifecycle matrices including actual 2.1 upgrade input and older supported input, source archive restoration and package-manifest/hash/provenance validation. Preserve explicit incomplete shader-source recovery documentation and pinned retained SPIR-V headers.

CPU tests and successful cross-compilation do not prove RX 9070 XT gameplay, real Windows ImGui rendering, VRAM savings, ghosting improvements, FPS gains or private Daniel host behavior. Report those as untested, and do not replace them with simulation results. No carryTrust shader, blanket ProtectMemory, native NVIDIA F5Low or unrelated Vulkan FSR provider change enters this release.

## Memory and delivery

Update the existing private Notion page `41fce7dd-a3a8-81ec-a7c1-e7a22c3d7e99` with scope rulings, actual commits, tests, known limits and final file hashes/links. Keep older release evidence intact and mark 2.2 candidate status explicitly. Persist final requested archives and reports, then provide their actual downloadable links.
