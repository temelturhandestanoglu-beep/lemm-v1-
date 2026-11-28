# HF4 task 2 — Interleaved capacity and recovery

Base e0419abf2e98fce63f99b32e9db349fe404280e2. No shader or binary payload changes in this task. All evidence below is relative to `/workspace/library-files/lemmylevni-r5-hf4-20261129/evidence/interleaved`. `task-2-inputs.json` identifies the tested source and fixtures. The shared frame-admission fixture also carries the guide integration changes.

## Result

- NetworkKey::Covers checks equality of every non-IL field and accepts off or up to the installed slot capacity for the same active preset. Exact admission and Fast/prepare-only guards use it. A larger count or another preset still goes through the previous builder, VRAM gate and retirement path. Installed key, measured bytes, allocation and owner do not shrink on a smaller active count.
- Prepared Stage image/pipeline ownership is immutable. Both presets accept smaller counts without reallocating; the packed pyramid uses the per-slot level dimensions, active push count and matching horizontal dispatch. Histories remain bounded by the installed capacity. No cache or speculative extra slots.
- On initialization, explicit reset, gap or count change the Stage clears both active increment banks with transfer-write barriers and starts at slot zero. Each consecutive valid frame initializes one new slot, with reset=true and no prior neural history or composed vectors. The composed output includes only initialized slots. Ready slots may reproject valid increments from the immediately preceding frame. After N valid frames, the usual one-slot rotation continues.
- Positive Reset Warm-up is suppressed only for IL seed callbacks. A normal reset retains configured repeats. Bypass clears observed IL flags. The counter reflects real Stage callbacks and the actual core result. No stale history is presented as newly observed guidance.

## Behavioral evidence

| Evidence | Result |
| --- | --- |
| red-admission/results.json | HF3 rejects off with IL3 already installed. |
| red-stage/results.json | HF3 executes the all-slot bootstrap on the initial/gap and capacity-transition test cases (both fail the behavioral assertions). |
| green-admission/results.json | 25/25. Includes 3/off/3/2/off with zero new builds, stable allocation owner under low budget, larger count, different preset, all non-IL contract fields, failure/recovery and Vulkan error classification. |
| green-stage/results.json | 39/39 before the Trust review fix. Real Stage recording CPU path, both presets, counts 2 through 8, smaller active pyramid, explicit resets, missing motion before/after initialization and during seeding, no work in bypass, positive two-bank clears under correct barriers, no heavy Vulkan resources created while recording tested prepared paths. GPU error rollback covered 142/152 fault sites; CPU allocation rollback covered 35 per preset. |
| positive-warmup/admission-run.log | Actual RecordNetwork repeat loop against mocked core calls. With warmup=3, IL reset submits one core call and normal reset submits four. |
| test_mochizuki_async_owner104/results.json | 14/14 builder ownership and cancellation cases. |
| test_nr_product_runtime_cleanup231/results.json | 49/49 constructor/cleanup cases. |
| test_mochi110_allocation_rollback/results.json | 16/16 allocation rollback cases. |
| test_mochi110_composition_ownership/results.json | 6/6 composition ownership cases. |
| test_nr_oom_recovery25.log | Recovery scheduling/budget tests pass. ASan leak scanning disabled under ptrace for this test. |
| frame_admission_140.log, pre_sr_admission_140.log | Production frame publication/callback/pre-SR regressions pass. |

The behavioral suite models Vulkan commands, shader bytes, and the neural core boundary. It does not run physical shader pixels, measure Windows game timing, or imply the entire neural runtime is allocation-free. Upstream neural feature-history creation on first use predates this patch. Stage-specific observations concern prepared IL resources on the directly sampled native motion path. If the direct motion view fails, the pre-existing motion-copy fallback may allocate an image during recording. On hardware, enhancement now settles over N consecutive valid frames; a new gap restarts that sequence. The parent handles frozen-source integration, Windows binaries, ABI and delivery.


## Scoped review correction — Trust input

With no active confidence test, the previous-depth check can be unavailable on the first frame that regains depth. Both shader presets write the R16F Trust image only when the step-0 confidence mask is nonzero. When fill or the red debug overlay still reads Trust, the Stage now initializes the existing image to neutral confidence 1.0 in GENERAL before dispatch. Image-specific dependencies order earlier shader reads/writes before the transfer clear and the clear before compute reads/writes. A current confidence producer or no reader skips the extra clear. No shader or shader ABI change.

Implementation changed only `third_party/mochizuki/windows/src/core/nr_renodx.cpp`. Test changes are in `tests/renodx_interleaved_hf3.cpp` and `tests/test_renodx_interleaved_hf3.py`. The mock identifies the allocated R16F image, verifies its clear value and both dependencies, and models the actual IL push flags against producer/reader predicates checked in each shipped shader source. Coverage includes six successive valid-motion frames (depth absent, present, present, absent, present, present), both presets, fill and debug together, each alone, and both disabled. A genuine same-frame depth producer prevents a redundant clear.

- `trust-red/results.json` — all four targeted reviewed-source cases failed on the expected fill/pyramid or debug read.
- `trust-green/results.json` — all 47 final Stage cases passed, including the eight new Trust cases.
- `green-admission/results.json` — all 25 cases passed again against the final source.
- `task-2-trust-review-inputs.json` — reviewed and final hashes for all three changed source/fixture files and identical shader-source hashes. No shader binary regeneration required by this correction.
