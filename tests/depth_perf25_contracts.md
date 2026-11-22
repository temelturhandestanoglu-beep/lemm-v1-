# Native depth performance fixture migration

The native implementation now uses capture sidecars, physically submitted snapshots,
independent conversion proofs and output leases. The previous `Tracker::Retire` and
shared conversion ring no longer exist. The old fixture is retained in
`depth_perf24_native.cpp.in` for historical source replay, including the C4 negative
control in `test_depth_submission25.py`.

`test_depth_perf24.py` still runs its 11 bridge cases. For current production it
runs the 35 cases from `test_depth_perf25.py`; for historical source containing
`Tracker::Retire` it still runs the original 32 native cases. The current result
must not be described as “the old 32 tests passed unchanged.”

## Accounting

- **27 retained observable scenarios:** same scenario names and externally relevant
  safety/performance expectations, using actual physical submissions and leases.
- **5 replacement scenarios:** obsolete ring-specific cases now test their current
  ownership/recovery contracts, with different names listed below.
- **0 old scenarios omitted without a mapping.**
- **6 obsolete internal assertion groups** are explicitly retired below. These are
  assertion groups within the scenarios, not an additional set of six old cases.
- **3 added scenarios:** unsubmitted recordings, held output leases, and idle cleanup.
- Current execution: **35 native cases plus 11 retained bridge cases**.

## All 32 historical scenarios

| Historical scenario | Status | Current scenario / oracle |
| --- | --- | --- |
| `continuous` | Retained | Fresh submitted frames keep depth active; stable warm operation allocates no additional GPU resources. |
| `off-on` | Retained | Off clears admission and learning; re-enable requires fresh submitted samples before exposing depth. |
| `null-queue` | Retained | Missing queue clears admission; queue return cannot expose stale learned output. |
| `new-queue` | Retained | A new owner starts without selected source, convention or accepted fresh samples. |
| `new-size` | Retained | A changed extent starts without selected source, convention or accepted fresh samples. |
| `sticky-failure` | Replaced | `signal-recovery`: failed conversion Signal retains pending ownership; successful later owner proof permits recovery without a permanent global disable. |
| `still-disabled` | Retained | Repeated disabled calls issue no work, waits or allocations. |
| `stale-list` | Retained | Recycled list scores and old-session marks cannot select a source or admit freshness. |
| `dirty-frame-rearm` | Retained | Candidates and recorded but unsubmitted captures from the paused session cannot publish depth. |
| `paused-barrier` | Retained | Session change during resource qualification prevents the interrupted barrier from appending a capture. |
| `late-sample` | Retained | A completed histogram from a disabled/re-enabled session does not contribute to the new convention. |
| `drop-sample` | Retained | A completed histogram after prolonged source loss does not revive discarded selection statistics. |
| `replace-buffer` | Replaced | `capture-sidecar-format`: different source/format gets its own attached capture plane; old pending input remains owned and old statistics cannot carry over. |
| `reuse-buffer` | Replaced | `capture-sidecar-same-format`: even matching formats use separate source sidecars; compatible conversion resources may be reused only after completion. |
| `threshold` | Retained | At least 30 collected fresh samples and an accepted convention are required; the pending 30th sample does not count early. |
| `ambiguous` | Retained | Alternating standard/reversed samples never manufacture a 3:1 convention. |
| `warm-standard` | Retained | Correct standard-to-reversed conversion continues without histogram clears, atomics, readbacks or maps. |
| `warm-reversed` | Retained | Correct reversed conversion continues without histogram clears, atomics, readbacks or maps. |
| `slot-busy` | Replaced | `busy-slots-nonblocking`: all bounded slots busy means skip optional work, with zero waits and zero allocator reset or allocation growth. |
| `after-discovery` | Retained | Learning work stops after discovery while conversions continue. Snapshot copies remain necessary and are counted separately from histogram readbacks. |
| `descriptor-rearm` | Retained | A new session cannot overwrite descriptors or input of pending work; completed compatible slots are reusable. Private descriptor heaps replace offsets in one shared heap. |
| `late-slot-notification` | Replaced | `unrelated-fence-no-reuse`: completion of one conversion/input cannot authorize another slot's allocator or descriptor reuse. |
| `caller-off` | Retained | Qualified disabled FG clears tracking; return requires new learning. |
| `caller-null` | Retained | Qualified owner with no queue clears tracking; return requires new learning. |
| `caller-target` | Retained | Qualified non-target owner clears tracking; return requires new learning. |
| `caller-feature` | Retained | Qualified incompatible feature clears tracking; return requires new learning. |
| `caller-runtime` | Retained | Qualified unsupported runtime clears tracking; return requires new learning. |
| `caller-no-provider` | Retained | Qualified missing provider clears tracking; return requires new learning. |
| `caller-foreign` | Retained | Foreign source does not change the real owner's active tracking or stale output. |
| `caller-interop` | Retained | Interop-only call does not change native owner tracking. |
| `caller-no-owner` | Retained | Unqualified call does not change the existing owner's tracking. |
| `caller-alias` | Retained | Same COM identity alias accesses the same qualified owner without new conversion. |

## Retired internal assertions and their replacements

| Retired expectation | Why it is obsolete in production | Replacement coverage |
| --- | --- | --- |
| Busy optional work calls `WaitForSingleObject`. | `Tracker::Convert` and `SubmissionBook::Execute` skip busy slots. Optional depth may not stall the game's queue. | `busy-slots-nonblocking`; all 35 cases report zero waits; the D3D queue `Wait` boundary throws if invoked. |
| One process-wide sticky failure permanently disables the tracker. | `Proof::Poll` can recover a failed Signal only by signaling that same queue; pending resources remain held meanwhile. | `signal-recovery`, `busy-slots-nonblocking`. |
| Different same-format sources reuse one shared capture buffer. | `Capture::Acquire` attaches a separately owned capture plane to each source; recorded lists can outlive selection changes. | Both `capture-sidecar-*` cases, `unsubmitted-list`. |
| Slots share one monotonically increasing fence and one auto-reset event. | Each `Conversion` owns its own `Proof`; a fence value belongs to its owner and epoch. No wait/event path remains. | `unrelated-fence-no-reuse`, `descriptor-rearm`. |
| Descriptor slots are fixed offsets in one global heap. | `Conversion::Setup` creates three private descriptors per conversion; pending output/input excludes reuse. | `descriptor-rearm`, `held-guide-no-overwrite`. |
| Off/on retains the original conversion allocation forever, so setup count must stay one. | `Tracker::Trim` and `SubmissionBook::Service(true)` release completed idle resources. Warm steady state still reuses compatible allocations. | `idle-cleanup`, `continuous`, `off-on`, `null-queue` and caller recovery cases. |

## Added cases and scope

`unsubmitted-list` records qualifying game work and presents repeatedly without
executing it: no snapshot, conversion or fresh admission is permitted. Executing
the actual physical batch then permits exactly one snapshot and conversion.

`held-guide-no-overwrite` holds the actual `GuideLease`, records its use, and checks
the old output bytes remain unchanged both before release and until the supplied
frame fence reaches its exact covering value. A lower completed value is
insufficient. Completion permits bounded warm reuse.

`idle-cleanup` checks that disabling depth releases completed conversion and
snapshot planes. The capture sidecar intentionally follows its source object's
lifetime. Reset while inactive removes the old recording cookie, after which
repeated idle calls perform no private-data reads, GPU work or allocations.

The test includes actual `Plane`, `Capture`, `NativeRecord`, `Proof`, `Snapshot`,
`SubmissionBook`, `PhysicalExecute`, `NewRecording`, `GuideLease`, `Conversion`,
`Tracker`, caller guards and shader arithmetic. D3D/COM APIs and native
implementation qualification are controlled boundaries. Commands execute only
when the raw physical queue is invoked; fence completion can be withheld
independently. Shader execution covers one sample per dispatch, not GPU scheduling
or the complete pixel grid. Native WARP and shader compilation gates remain separate.

Five generated-source broken controls verify that removing busy-slot protection,
removing output-lease protection, retaining warm histogram sampling, accepting
unsubmitted freshness, or collecting old-session samples causes runtime failures.
They never change production files.
