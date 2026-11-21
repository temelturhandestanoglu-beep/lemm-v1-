# Native idle-release regression probe

A pending secondary queue must prevent deletion until the real 2000 ms bound
expires and the host quarantines the lease. Dropping the submit-time queue
registration or bypassing the secondary queue proof must produce the observed
delete decision while the native completion fence still reads zero. Both use
the same named assertion, pending_q2_deleted. A fixture guard owns all native
resources until the gate opens and queued copies finish.

A completed queue permits one deletion. A throwing deferred consumer must
quarantine without calling the export. A busy builder must restore the session
and host queue leases until a later idle tick can release them.

## Build, run and replay

Use x64 PowerShell 7.2 or later, Python 3, Visual Studio C++ x64 tools and the
Windows SDK. The Windows system needs a WARP adapter, the D3D12 debug layer
and ID3D12InfoQueue1. The dedicated workflow runs on `windows-2025`.

Set `core.autocrlf=false` before checking out the test commit so that snapshot
and source byte hashes remain valid. Run these commands from the checkout root.

```powershell
if (!$env:RUNNER_TEMP) { $env:RUNNER_TEMP = [IO.Path]::GetTempPath() }
$head = git rev-parse HEAD
$out = Join-Path $env:RUNNER_TEMP 'native-idle-w1'
./ci/nr-idle-22-w1/run-ci.ps1 -EvidenceRoot $out -CiHead $head
```

Use a fresh output directory directly below `RUNNER_TEMP`. The runner finds the
installed x64 MSVC tools via `vswhere`, keeps compiler intermediates in a
sibling work directory, and starts a fresh process for every case. The process
deadline is 45 seconds. A timeout, missing receipt, invalid result or build
failure fails verification. The runner keeps raw stdout and stderr for the
compiler and native processes, exact arguments and exits, the Windows and
toolchain identities, the generated units and provenance, and the x64 PE
executables and hashes.

The runner composes each of `good`, `omit-host-queue` and
`skip-secondary-proof` with `python -B ci/nr-idle-22-w1/compose.py --out OUT --variant VARIANT`.
Composition emits `native.cpp`, three transitive ABI/policy includes and
`provenance.json`. Source byte ranges use zero-based offsets with an exclusive
end. The extracted hash and emitted hash must coincide for every good body.
Exactly one body changes for each mutant. The four positive cases use the
`good` executable. Each mutant runs only `--case blocked_host_queue`.

The last workflow step emits a bounded gzip/Base64 archive in the job log,
including each file's original byte length and SHA-256. It runs after both
success and failure so that partial runs can be diagnosed. Save the complete
job log and replay from the matching test checkout.

```sh
python -B ci/nr-idle-22-w1/evidence.py restore JOB.log RESTORED
python -B ci/nr-idle-22-w1/check_results.py RESTORED --ci-head FULL_CI_COMMIT --replay
```

Use the full CI commit reported by GitHub and a new restore destination.
Restoration verifies the archive before writing files. Replay independently
reconstructs generated units from the pinned snapshots, verifies the build and
case inventory, and checks all six results against literal expectations.
`python -B ci/nr-idle-22-w1/test_oracle.py` runs the synthetic acceptance and
corruption tests without Windows.

## JSONL result contract

Standard output contains exactly two JSON objects, case first and summary
second. Diagnostics go to standard error. All field names are case sensitive.
A normal run exits 0. An observed failed behavior assertion exits 17. The only
accepted negative is `pending_q2_deleted` after native completion and debug
audit. Setup, platform, diagnostic and cleanup failures use other exits.

Both rows contain `type` (case or summary), `case`, `variant`, `source`
(the 40-digit source commit), and `failure` (empty for success). The case has
these additional fields.

| Fields | Values |
| --- | --- |
| warp, debugLayer, unfilteredCallback | true |
| adapterVendor, adapterDevice | DXGI adapter identifiers (unsigned integers) |
| q1, q2 | distinct nonzero native queue addresses |
| runtimeKnownQueues | 1, Q1 only |
| trackedQueues, trackedQ2 | 2 and true, except omit-host-queue has 1 and false |
| gateInitial, completionInitial | both 0, sampled after the native covering signal is queued |
| gateDecision, completionBefore, completionDecision | completed_host_queue has 1,2,2. Other cases have 0,0,0 |
| gateFinal, completionFinal | 1,2 after the native cleanup signal |
| producerExecuted, consumerExecuted | true,true except the throwing case has true,false |
| enqueueAccepted, enqueueCalls, retireCalls | false,1,1 (modeled SDK rejected) |
| consumerThrew, idleUntracked | true,true in the throwing case, false,false otherwise |
| mutexAccessibleAtExportBoundary | true in all three blocked runs, false for cases without a lock observation |
| elapsedMs | Windows ticks around the exact release export in blocked runs and during the first idle decision in the other cases. Good blocked case requires at least 2000 |
| earlyDelete | true only in the two deliberate negative runs |
| readbackHex | 1122334455667788 except producer_escape_throw with 11223344a5a5a5a5 |
| first, final | host observations below, before test-owned cleanup |
| cleanupScope | fixture_guard_after_native_completion |

Each host snapshot has integer fields `state`, `reason`, `hostQueues`,
`retainedQueues`, `releases`, `deletes`, `exports`, and booleans
`liveSession`, `retainedSession`, `retainedModule`, `quarantined`,
`cacheCleared`. The table gives the literal expected snapshot types. The
first and final observations are identical except in builder_busy_retry.

| Snapshot | state, reason | hostQueues, retainedQueues | liveSession, retainedSession, retainedModule, quarantined, cacheCleared | releases, deletes, exports |
| --- | --- | --- | --- | --- |
| Good blocked | 6,3 | 0,2 | false,true,true,true,true | 0,0,1 |
| Completed and either deliberate mutant | 4,0 | 0,0 | false,false,false,false,true | 1,1,1 |
| Throwing consumer | 6,6 | 0,2 | false,true,true,true,true | 0,0,0 |
| Busy builder first | 3,2 | 2,0 | true,false,false,false,false | 0,0,1 |
| Busy builder final | 4,0 | 0,0 | false,false,false,false,true | 1,1,2 |

The summary adds `passed` (boolean), `afterCleanup` (true),
`seriousStored`, `discarded`, `callbackSerious`, and `deviceRemovedReason`
(all zero). Case and summary failures must agree.

## Scope of observations

Source snapshots preserve full product backend, runtime, idle policy and ABI
headers. Extraction selects the production host submission, idle decision,
queue registration, retention, status and snapshot methods, runtime release
export and drain constant. The host and session containers expose just the
members used by those bodies. The real export is wrapped to count calls.
The destructor counts verified delete decisions. Vulkan calls and private
completion return success. The rejecting neural enqueue and successful retire
implement the product ABI. Guides and capture are inactive. The module lease
is a unique fixture token. All queue waits, signals, resources, producer and
consumer copies, fence observations, host locks and clock calls are native.
In the blocked cases, a bounded handshake pauses the fixture release wrapper
after the host detaches the lease and releases its locks. The caller takes
both host locks and confirms the pending native fence at that boundary. The
wrapper then enters the unmodified production export with its real 2000 ms
drain bound.

The fixture seeds all eight readback bytes with `a5` before the gated copies.
The throwing-consumer result captures the producer bytes and the untouched
consumer region. After these observations, a deliberate consumer submission
writes the remaining bytes under a separate covering fence and must produce
the full-copy literal.

The extra fixture guard keeps native objects alive even if a mutant selects
early deletion. After measurements the fixture drains real work and explicitly
cleans up its modeled retained ownership. Physical hardware, game integration,
DLL unloading, private Vulkan completion and neural output require separate
evidence.
