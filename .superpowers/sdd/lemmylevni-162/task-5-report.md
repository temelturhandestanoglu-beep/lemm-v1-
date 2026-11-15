# Task 5 — native nrFirst XeFG guides and post-upscale lifetime

Initial implementation commit: `825013bbae002fad07a83e77c37b16b14d9e5c35`.

Implemented within the assigned production files. Native selection is opt-in and false by default at both public/internal interfaces. This task does not alter Config/menu/bridge/tagging code; controller integration is required before the option is reachable. No new texture, shader, GPU copy, HIGH_RES_MV flag, generic downsampler, ANR policy, NR resolution/setting, or HUD policy was introduced.

## Interface and behavior

- `AmdPresentExperimental::Render(..., const LayerInput* layer=nullptr, bool preferNativeXeFgGuides=false)` preserves every existing argument and default.
- `Guides.width/height` are actual guide extents. `outputWidth/outputHeight` are presentation/color extents. `nativeGuideLayout` identifies the captured effective selection. Ordinary Render/RenderResource exports populate equal output and guide extents.
- Only the existing separate-target nrFirst path can select native guides. The decision requires this Render's current submission, valid current submitted source/generation/epoch/serial/extent, matching frame provenance, owned native frame/motion/depth textures, matching 2D dimensions and valid native formats, and at least one strictly smaller dimension. Missing textures admit no post work. Unsupported candidate inputs retain the full-guide path before submission.
- The native pair is the original Context motion/depth pair. F5 vectors remain current-to-previous native pixels. Bridge integration must retain MVScale `(1,1)`, use output extents for color/camera/interpolation, and actual guide extents for resource tags.
- `LegacyFsr::Inputs.keepNativeGuides=false` skips allocation/dispatch only with a separate target. The target draw is unchanged. Both FSR success and plain Stretch fallback preserve native guides. Non-target FSR-before-NR still allocates/rescales the full pair even if a stray native request is supplied.
- Layout/guide/output dimension changes emit one discontinuity through `bridgeReset` and `reset`, without changing NR or guide producer context/epoch. The existing host history latch remains the acknowledgement owner. Both reset fields matter because non-BridgeHost D3D11 presenters consume `reset`.
- A Render whose main serial did not advance cannot run PostUpscale or export old postGuides. This also prevents CPU mutation of Stage descriptors while a skipped predecessor still uses them.

## Post-fence lifetime closure

The old main fence is earlier in queue order than post work. It is never accepted as proof of that later work.

1. `WaitForPost` rejects `UINT64_MAX`, requires actual completed-value proof after an event wake, and refuses unconfirmed submission. Timeout/wake alone does not release leases or authorize reuse.
2. Frame/target/native motion/native depth ComPtrs are captured before Execute. The unconfirmed marker is set before Execute and cleared only after successful post Signal. Execute exceptions and failed Signal retain the entire Context/Stage/list/allocator/queue/resources. No subsequent recording or resize can reuse them based on an older main signal.
3. `WaitForFrame` first proves post completion, covering same-queue Frame reuse and Follow queue migration. Resume also checks post completion. ResetSize has an independent nonblocking guard; BeforeResize reaches it through the normal combined wait. Device migration leaves the old Context process-retained.
4. Post completion releases borrowed leases only after proof. Context owns the command objects and Stage, and Stage cannot be recorded again until the combined owner proof. Unconfirmed work remains retained rather than fabricated as complete.
5. Optional queue-budget admission observes post completion independently, so a busy post submission is reported/skipped as Busy instead of misclassifying its earlier completed main fence as Ready. Removed post fences remain non-resumable.

The lifetime replay exercises actual PostUpscale, WaitForPost, WaitForFrame, Resume, ReleaseBackBuffer, TimedOut, BeforeResize and Follow bodies. ResetSize replays its actual admission prefix with the unrelated cleanup body represented by a retirement counter. These are mocked API-boundary proofs, not physical device scheduling measurements or COM/runtime execution.

## RED/GREEN evidence

Evidence directory: `/workspace/scratch/033455ad17cf/v162-research/`.

- `native162-red`: baseline production methods compiled and failed removed-sentinel, false-event-wake, failed Signal, Execute exception, main-fence-covering-post, Resume-busy and native-on/odd/anisotropic/stretch expectations. Busy and completed controls passed.
- `native162-lifetime-green`: those lifetime failures passed after focused post proof/leases; native cases still failed until implemented.
- `native162-stage-red`: actual Stage allocation/target draw/non-target tail slices failed native skip-allocation/dispatch while full and non-target controls passed. `native162-stage-green` passed after the two Stage gates.
- `native162-admission-red`: missing textures still submitted and post-busy admission incorrectly returned main Ready. Both passed after fail-closed resources and post-specific admission. An initially overstrict fixture expected exactly one reset, but existing BeforeResize→Resume can reset twice; the corrected assertion checks no retirement while busy and retirement after proof.
- `native162-nonhost-reset-red`: layout transition was present only in bridgeReset; nonhost reset assertion failed. `native162-export-final` passed after both reset fields carry layout discontinuity.

## Final checks and limitations

| Check | Result | Evidence/scope |
|---|---|---|
| `test_native_guides162.py` | 31 cases pass | `native162-final-verification` (fresh final run), also `native162-replay-final`; extracted production methods/Stage slices and real Render post branch, modeled GPU/SDK boundaries |
| `test_present_guide_safety.py` | 27 cases pass | `native162-export-final`; actual export branches, exact native/full pointers, separate odd guide/display dimensions, layout reset, existing source/guide safety tests |
| `test_present_submission_lifetime.py` | 7 cases pass | `native162-lifetime-final-verification` (fresh final run); original main-fence behavior plus actual post wait |
| `test_native_guides162_mutations.py` | 11 negative mutations rejected | `native162-mutations-complete`; removed sentinel, event-only proof, lost poison, old-main proof, skipped-frame post, stale source, skipped non-target rescale, wrong output/guide extent, wrong native pointer, omitted layout reset |
| Exact F5GuideCopy + full-guide HLSL, software Vulkan | 21 scenes pass; 145,075,035 numeric checks | `native162-vulkan-format`; actual RG16F storage, output RG16F/R32F, native/readback/full comparison |
| Software-Vulkan native vector ×2 negative control | Rejected at first vector: 8 vs expected 4 | `native162-vulkan-negative-scale`; production files untouched |
| Existing F5 guide safety | Pass | `native162-regressions/test_f5_guide_safety` |
| Existing guide surface CPU math | 271 checks pass | `native162-regressions/test_fg_surface_resample_157` |
| Existing history delivery/hook/core suites | Pass | corresponding `native162-regressions` subdirectories |
| Existing F5 soft-warning continuity | 136 checks / 132 scenarios pass | `native162-continuity-final` |
| HUD evidence/alpha/lifetime, XeFG guide replay, layers linking, NR live diagnostics | All pass | corresponding logs under `native162-regressions` |
| Path-scoped `git diff --check` | Pass | no whitespace errors |

Software Vulkan scenes cover 640×360→1920×1080, anisotropic 960×600→1920×1080, odd 639×359→1919×1079; signed translation, affine/curved motion, discontinuities, a one-pixel crosshair, reversed depth, and neutral 0.5 depth. Native vectors are checked against independently rounded input fields; full motion is checked against an independently computed bilinear normalized-displacement oracle. Worst normalized error was `7.24331e-06`, below `1.5e-05`, including half-float storage. Depth checks exclude exact integer sampling boundaries where float32 UV arithmetic may legitimately pick either adjacent texel; all other texels must match the independent nearest-surface oracle exactly. This is not an interpolation-quality or HUD-composition claim.

The first software-Vulkan fixture failed because DXC inferred a storage image format incompatible with the bound production RG16F texture. Using `-fspv-use-unknown-image-format` fixed the Vulkan resource binding adaptation; the production HLSL is extracted unchanged. Initial failing harness artifacts remain in `native162-vulkan` and `native162-vulkan-debug`. There was no production shader fix.

The broad focused run initially exposed a compilation failure in the older F5 continuity fixture: it extracted only the bridgeReset assignment, omitting its new `layoutChanged` declaration. The test now extracts the actual complete export tail and actual ObserveGuideLayout method, preserving all original expected reset counts. Its clean rerun is recorded separately above. Other focused checks passed on that run. No unified repository-wide test command was established here; controller owns the whole-branch suite/build/package checks.

Controller-owned remaining integration checks: default-off Config/menu, captured active-XeFG/BridgeHost gate, ANR opt-out, unchanged neural on/off argument forwarding, actual SDK-resource admission/rect/camera dimensions and MVScale, plus existing `test_fg_inputs_157.py` independent output/guide assertions. The test harnesses here do not execute the complete Frame neural engine, FSR SDK, XeFG SDK, or real D3D12 driver. Whole Windows production cross-build/rebuilt binaries and packaging are controller-owned. No Windows WARP/physical Windows/game/RX 9070 XT execution, FPS gain, or visual equivalence certification is claimed.

## HUD evaluation

The earlier design investigation found no valid-input HUD/crosshair defect. Existing HUD evidence, alpha and lifetime suites remain meaningful and pass. This task ships no HUD behavior change and must be described as evaluation/no change, not a new HUD fix.

## Independent review correction, round 1 — I1 and M1

The independent review in `/workspace/scratch/033455ad17cf/v162-research/NATIVE-GUIDES-REVIEW.md` found an Important external-owner gap in the initial commit. Its finding is valid: the preceding Context-only proof did **not** close the entire canvas lifetime. Bridge copy/Ensure/Record ran before Render, and its copy fence did not cover the prior FG-queue reader. The initial end-to-end safety conclusion is superseded by the correction and caller-boundary evidence below. The native layout/vector/export implementation was not rewritten.

### I1: external canvas writer and descriptor lifetime

Changes are limited to `PresentExperimental.h` and the bridge caller/release method:

- `CaptureBorrowedCanvas` captures the actual texture read by Frame before command submission, for both full-layout canvas input copy and nrFirst processing. The capture is independent of the neural model request. A failed main Signal therefore still has an identifiable retained external input, including pipelined frames.
- A capture-time `canvasOwners` registry includes every actual borrower, including Bridge11 Contexts allocated outside the existing `contexts` device-selection vector. Registration is once per process-retained Context; provider/context selection is unchanged. The external gate scans exact resource identities in that registry, not merely the current global Context.
- `CanvasReadyForWrite` takes the graphics mutex without blocking. It polls actual main/post proof, rejects unconfirmed work and removed sentinels, and may spend **one** grant from the caller's remaining shared Present wait budget. Post and main cannot each spend it, and a second owner cannot reuse it. Ready resources proceed without a wait. Ready-soon resources proceed after a covering fence completes within the remaining grant. No unconditional 4-second wait, NR reset, option disablement, or resolution change was added.
- `_CopyDx11SharedToDx12FGBackBuffer` invokes that gate before the first possible `Blit::Ensure`/`Record` mutation. It additionally proves the latest copy submission complete before rebuilding shared canvas/pipeline/descriptor objects. All grants are charged to the existing `_copyWaitRemaining` and bounded by `BridgeCopy::RemainingBudget`. The existing independent source/allocator slot tracking and original total budget remain intact.
- Busy/unconfirmed admission closes the unsubmitted copy list and returns without changing the upscale option or layout. The old successful main/copy fence does not authorize a later pending/failed post reader.
- `ResetSize` now requires combined main/post proof before releasing the borrowed canvas. Context retention protects actual borrowed texture lifetime across old queues/devices, even when its bridge owner leaves.
- On `_ReleaseInteropObjects`' existing unproven-copy retirement path, the Blit object itself is retained for process lifetime. The quarantined copy list may reference its canvas, heaps, root and pipeline; those were not COM-owned by the generic batch. Ordinary proven releases remain unchanged. This deliberately favors retention on the rare unproved teardown path and is not a general recovery rewrite.

### New production-boundary evidence

`tests/test_canvas_lifetime162.py` replays the actual bridge copy method, actual Frame canvas-selection statement, actual capture method, actual Context main/post waits and budget gate, actual external admission method, actual Blit Ensure CPU selection/replacement prefix, and actual Blit Record/barriers. Only D3D allocation/shader creation boundaries and device/queue/COM/event calls are modeled. Ensure's remaining D3D creation body is represented by counted resource replacement after its unchanged production prefix. The fixture does not run the neural engine or SDK; neural on/off labels verify the shared canvas-source contract for the corresponding layouts, while root's bridge replay verifies the real neural argument forwarding.

The first run (`canvas162-caller-red`) rejected the old implementation for missing capture and unsafe caller writes/rebuilds. A second RED run (`canvas162-allowners-red`) showed why merely scanning `contexts` was insufficient: an actual borrower outside that vector was missed. Capture-time registration corrected that specific failure.

Fresh command/result evidence:

| Command | Observed result | Evidence directory |
|---|---|---|
| `python tests/test_canvas_lifetime162.py --mutations --out …/canvas162-closure-final` | 25 cases pass; 5 independent unsafe mutations rejected | `canvas162-closure-final` |
| `python tests/test_bridge_final_release_157.py --out …/canvas162-finalrelease-final` | 17 cases pass, including actual `_ReleaseInteropObjects` quarantine and subsequent member destruction | `canvas162-finalrelease-final` |
| Generated actual final-release unit, omit only Blit retention, run `interop-quarantines-blit` | Build succeeds; exit 1 with the expected Blit lifetime failure | `canvas162-release-negative` |
| `python tests/test_native_guides162.py --out …/canvas162-regressions/test_native_guides162` | 31 cases pass | `canvas162-regressions` |
| `python tests/test_present_submission_lifetime.py --out …/canvas162-regressions/test_present_submission_lifetime` | 7 cases pass | same |
| `python tests/test_present_guide_safety.py --out …/canvas162-regressions/test_present_guide_safety` | 27 cases pass | same |
| `python tests/test_f5_continuity.py --out …/canvas162-regressions/test_f5_continuity` | 136 checks / 132 scenarios pass | same |
| `python tests/test_bridge_copy_162.py --out …/canvas162-regressions/test_bridge_copy_162` | Original source/allocator rotation, shared budget and poison assertions pass | same |

All `…/` paths in this table mean `/workspace/scratch/033455ad17cf/v162-research/`.

The 25 caller cases cover native/full resource capture, neural-request variants, main/post busy and ready-soon completion, distinct main/post Signal failures, main/post removal, false event wake, old main proof, non-current and outside-device-vector owners, unrelated contexts, exhausted/partial budget, two owners sharing one grant, copy-busy descriptor rebuild, owner-busy rebuild, and busy/safe layout changes. No blocked case may write/release the canvas, rebuild descriptors, submit work, or disable upscale. Requested event wait grants total at most 5 ms; a supplied 2 ms remainder grants only 2 ms. This bounds requested waits, not arbitrary driver/OS wall-clock overhead.

The five generated-unit mutations independently remove the external-reader gate, restrict scanning to current Context, omit latest-copy proof, reuse the grant across owners, or omit main-fence proof. Each compiles, executes, and fails an expected behavior assertion. The actual final-release negative additionally detects omission of Blit retention. Existing copy-only/final-release fixtures gained only the new interface boundaries and the new lifetime scenario; their old behavioral expectations were preserved.

### M1: classify the negative shader result

The original `--negative-scale` accepted any nonzero dispatch process exit. That could incorrectly count Vulkan initialization failure as numerical evidence. The changed harness emits a dedicated `NativeMismatch` exit code `3`; the runner accepts a negative only with that code **and** the expected first-vector diagnostic `native mismatch i=0 actual=8 expected=4` plus the vector-failure message. Infrastructure errors remain failures. The report also separates dispatch attempt from actual shader execution.

- RED: `python tests/test_native_guides162_vulkan_evidence.py` on the old acceptance expression failed because `Vulkan error -3` was accepted.
- GREEN: the same test passes seven classifications, including initialization error, signal termination, wrong diagnostic, wrong exit code and actual expected numerical rejection. It takes no `--out` argument.
- `python tests/test_native_guides162_vulkan.py --negative-scale --out …/native162-vulkan-negative-classified`: shader build succeeds, dispatch exit **3**, expected `8` versus `4` diagnostic, runner succeeds.
- Intentional infrastructure fault: `VK_ICD_FILENAMES=/nonexistent/native162-fault-icd.json python tests/test_native_guides162_vulkan.py --negative-scale --out …/native162-vulkan-infrastructure-rejected`: dispatch exits **1**, `Vulkan -9`; runner exits **1**, JSON `passed=false`, `dispatch_attempted=true`, `software_vulkan=false`. This is the expected rejection, not an unresolved test failure.
- Positive rerun with the verified toolchain/SwiftShader environment: `python tests/test_native_guides162_vulkan.py --out …/native162-vulkan-round1-positive`: all 21 scenes and 145,075,035 checks pass; worst normalized error remains `7.24331e-06`.

The round-1 source/fixture checks are green. Scoped independent re-review and the controller's whole production build/package gates remain required. None of this upgrades software/API-boundary evidence into physical Windows/Radeon/XeFG SDK or FPS certification.
