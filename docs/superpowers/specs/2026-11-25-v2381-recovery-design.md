# Lemmylevni 2.3.8.1 recovery and implementation

## Intent and authorization

Mustafa requested continuation of the frozen conversation, delivery of the complete package and preservation of progress in project memory. The approved scope includes live Off/Mochizuki/Daniel NR selection, independent profiles, preservation of Daniel MFG, and fixes for Daniel NR/MFG queue stalls and ANR option/menu churn. He has asked us to proceed without another design discussion or asking him to collect logs.

The recoverable, verified baseline is `db4365a4acaaeae8f4da425e7565c6e4b5c79420` (2.3.8), tree `77105c037b1635d4f6e1ef963a0e5aceb314b754`. The earlier conversation's 2.3.8.1 source and package were not persisted. This is a new implementation with a new source identity and new evidence. Previous claimed build/test counts are not evidence for this release.

## Constraints and decisions

- Retain existing architecture, rendering paths, x86/x64 proxies, integrated vendor binaries/models, one `KUR.bat`, backups and rollback.
- Use existing public vendor interfaces; do not patch vendor machine code, invent undocumented host controls, or repeatedly start/unload the shared Daniel host.
- Never release a resource based on a timeout alone. Unproven in-flight work remains retained/quarantined.
- Distinguish a user request, prepared capability, active per-owner backend, and submitted GPU work.
- Avoid a global FG-to-FG GPU dependency. A CPU submission order is not a safe order for mutually dependent GPU queues.
- New target preparation must not overwrite the active engine's profile or invalidate its outstanding submissions. A failed target leaves the old engine active.
- Native Windows/game/physical-GPU observations are distinct from cross-builds and controlled CPU boundary tests.

## Approaches considered

1. Relabel the recovered 2.3.8 package: rejected because it does not contain the requested fixes.
2. Change the selector dynamically and replace a backend pointer: rejected because existing typed casts, deferred callbacks, host capacity and resource lifetimes assume a fixed engine.
3. Reimplement from the verified baseline with explicit request/owner lifetime, narrow ANR option updates, and role-aware GPU submission ordering: selected as the implementation decision under the user's instruction to continue.

## Components

### Live NR selection

The selection request has a monotonic generation. Each real rendering owner retains its active backend and source generation until a prepared target can be accepted at a safe boundary. Submitted work is associated with the backend that recorded it, including late callback/reset/replay paths. Persistent facades avoid destroying a callback target during a switch. Off disables NR work while preserving shared transports needed by FG. Separate profile snapshots are changed only by an accepted transition. Daniel startup capacity must be established through evidence in the exact public pre.1 API/config contract; capacity and demand are separate.

### Daniel shared GPU work

Production tests will expose the current global queue-order cycle before changing it. NR admission must never add a wait on FG work whose progress may depend on later game/FG submissions. FG work must not be allowed to use an unproven NR dependency. Canonical device and queue identity, recording roles, fence completion, replay and failed synchronization determine admission. Unrelated application batches retain exactly-once forwarding. Terminal ordering failures close further shared SDK recording rather than pretending success.

### Swapchain resize binding

Successful homogeneous DIRECT-queue resizes bind the accepted queue once at the native boundary. Failed resizes retain the old association. Heterogeneous/opaque metadata is rejected conservatively. Outer wrappers must not cancel a binding installed by the native hook. Nested resize operations require generation checks so an old outer completion cannot overwrite the most recent inner binding.

### ANR options

Cache only successful, cache-safe options for Daniel and the identified ANR provider. Include provider identity in the receipt and validate it after callbacks. Reflex remains per-call. ANR active-count and supported dynamic-mode edits use the existing live SDK option boundary without forcing an application-side full Off/recreate. Real Off/Default, provider changes, existing teardown requests and errors retain their lifecycle behavior.

## Acceptance and delivery

Each bug is represented by a failing production-body test followed by a passing result. Existing regression groups and all seven shipped target builds are rerun on the final source. Long deterministic stress/replay covers lifetime transitions where the test harness can exercise them. Installer lifecycle, archive inventory, integrated vendor/model hashes, resource versions and exact final ZIP hashes are verified. Reports state unavailable hardware checks plainly. Source is checkpointed to the existing private repository; the final ZIP/report and accurate project-memory entry are saved durably.
