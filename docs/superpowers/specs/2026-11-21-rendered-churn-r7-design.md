# R7: rendered Daniel integration across repeated chain lifetimes

## Intent and decisions

Continue Mustafa's authorized Lemmylevni 2.0 stabilization from the actual R6 checkpoint. R4 renders through pinned production Daniel provider/interoperability/Present bodies, but has only two resizes and keeps retired A's remaining resources alive until function exit. R6 repeatedly destroys native swapchains but does not render or invoke those production bodies. R7 combines those boundaries, using Windows WARP and the existing deterministic NGX backend. It must not claim real NeuralHub model execution, AMD hardware, physical scanout, game performance or a product release.

Alternatives considered: repeating R6 adds no missing production-path evidence; altering production code without a reproduced failure risks regression. Selected implementation: a separate native driver including the unchanged R4 driver, a separate semantic oracle, and a separate bounded Windows CI branch. This is an implementation choice under the user's continuing test authorization.

## Global constraints

- Production pin remains `0682aaf702b94386e37fbe94720b37cd69c7f7ad`, tree `f644d8640f68550d35feaeda20dc6502c3995261`.
- CI parent is `1d3ea49c8588c1997c3ec8bcc8fd843b7113b748`; R3/R4/R5/R6 files remain byte-identical.
- No private host/model, vendor binaries, product installer or release upload.
- Child timeout 420 seconds, smoke cap 180 seconds (outer step 5 minutes), soak at least 300 seconds between completed cycles and 300 seconds of verified group work after the first cycle, CI cap 20 minutes.
- Recreated COM addresses may be reused. Logical epoch, active queue identity and feature ownership must distinguish instances.
- End A's C++ object lifetime before continuing B, then reopen A. Both chains execute real D3D12 copies, readbacks and native Present calls.
- D3D12 debug layer, info queue and live callback are mandatory. Both API error queues must have zero loss and zero serious errors through all chain destruction, checked while Device remains alive. Inspect DXGI again after the Device scope is destroyed, but treat this as a snapshot of still-visible messages: it cannot establish preserved producer history or error-free final device destruction. Counters may decrease across that boundary, as observed in a real smoke; no cross-device monotonicity is assumed.

## New trace contract

Reuse R4 event schema and `verify.Oracle` group/probe/resize semantics. Case names are `r7-smoke` and `r7-soak`. Additional events use the same monotonic `t` milliseconds.

Initial events: `start(case,pid,displayObserved=false)`, `device`, `diagnostic_setup(d3d12Debug=true,d3d12Info=true,d3d12Callback=true,d3d12FilterApplied=true)`, `r7_begin(schema=1,mode=smoke|soak,privateHost=false,physicalGpu=false)`.

Open sequence: `incarnation(chain,epoch,lastFrame)` BEFORE the R4 `open` and `feature` events. Epoch starts at 1 independently for A and B. R4 resize generation starts at 1 for each new object. After constructing A, set its `frame` to lastFrame; this preserves increasing frame numbers across A incarnations. Follow with R4 cold TEST/busy probes. B has only one incarnation.

Each cycle starts with `cycle_begin(cycle)`, then:
1. A group multiplier `2+(cycle-1)%5`; capture on smoke cycle 1.
2. B group multiplier `2+(cycle+1)%5`; capture on smoke cycle 1.
3. On even cycles, resize A to 640x360 when cycle%4==2, else 320x180; run A group `2+(cycle+1)%5`; capture on smoke cycle 2.
4. On multiples of 3, resize B to 384x216 when cycle%6==3, else 320x180; run B group `2+(cycle+1)%5`; capture on smoke cycle 3.
5. On multiples of 4: R4 A `retire`, destroy its unique_ptr, then `destroyed(chain=A,epoch,lastFrame)`; B group 4; `survivor(chain=B,epoch=1,queue=<original B queue>,frame=<current B frame>)`; open A with next epoch and preserved lastFrame, probes, then A group 3. Capture this reopened group only on smoke cycle 4.
6. `cycle_end(cycle,beginUs,endUs,workUs)` spans every event in that cycle and encloses every group interval. Cycles cannot overlap. The interval between cycles must be at most 1 second, cumulative unexplained inter-cycle idle at most max(1 second, 5% of completed cycle span). Smoke exactly 12 cycles. Soak executes at least 12 cycles and stops only when BOTH the time from the FIRST completed cycle to the LAST and the sum of verified group work AFTER the first cycle reach 300 seconds. Lifecycle work and gaps contribute zero to that second threshold. The R7 fixture owns the group clock and repeats the R4 fixture's Image/Stage loop; all rendering and pinned production function bodies remain unchanged.

Final: retire/destroy A, then retire/destroy B, then `d3d12_audit(filterApplied=true,callback=true,stored,retrieved,allowed,denied,discarded,liveSerious)` with nonnegative integer counters; zero discarded/liveSerious/stored/retrieved, allowed>=stored. R4 `debug` event validates DXGI and D3D12 serious errors. Exit Device scope, then `post_destroy_dxgi(stored,retrieved,allowed,denied,discarded,errors)` all nonnegative integer counters, errors=discarded=stored=retrieved=0, allowed>=stored. These are independent snapshots; the latter has `postDeviceSnapshotOnly=true` scope in the oracle result and reports `counterDecreaseObserved` when allowed/denied counters decrease. Do not infer continuous history from an external observer surviving the device. Finally `r7_end(cycles,epochsA,groupsA,groupsB,groupWorkUs,privateHost=false,physicalGpu=false)` and `end`. The final groupWorkUs must equal the independent sum of every verified group interval.

Ten smoke PPM captures cover multipliers 2,4,5,6,3, source plus first synthetic image. Filenames remain unique because A's source-frame counter survives reopening. Full pixel validation is mandatory. All other groups retain the existing sample pixels, packet identities, fence completion and double-buffer rotation checks.

## Evidence interface

`verify_trace(path: Path, directory: Path, mode: str) -> dict` validates an entire trace and captures, reporting cycles, instances, groups, images, generated count, native/accepted presents, multiplier distribution, resizes, destroyed-instance continuations and diagnostics.

CLI `python -B ci/rendered-churn/verify.py --events PATH --mode smoke|soak --record PATH` writes the JSON report only on successful validation. `python -B ci/rendered-churn/test_oracle.py` runs independently constructed positive records and semantic negative controls. Synthetic unit fixtures must be labeled as such and never become native evidence.

Runner writes raw `.jsonl`, `.ppm`, `.stderr.log`, compiler command/log, source identity and process receipt (PID, exit code, timeout, elapsed milliseconds). Every exported file has byte count and SHA256. No binary is exported. Preserve failed attempts. Restore the actual Windows evidence locally and re-run the oracle before reporting success.

## Review focus

1. A logical epoch can change while COM addresses are reused; stale instance evidence must be rejected.
2. A must actually be destroyed before B's next generated group; a retirement event alone is insufficient.
3. A missing callback or lost D3D12 message cannot produce a clean pass.
4. Rehashed wrong generation, source frame, packet/queue or pixel evidence must be rejected independently.
5. A claimed 300 seconds with unexplained idle, no completed cycles, or forged durations must fail.
