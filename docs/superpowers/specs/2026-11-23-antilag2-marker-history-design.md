# AntiLag2 marker history ownership

## Problem and evidence

`AntiLag2::set_async_marker` initializes a function-static previous ID from
the first incoming marker. The first untyped present therefore compares equal
to a fictitious predecessor and is reported as generated. The same static
also lets separate AntiLag2 instances replace each other's history.

The source-extracted CPU probe at
`v236-work/fg-investigation/antilag-history-red` compiled successfully and
failed seven of nine scenarios: first nonzero/zero/max IDs, reused IDs in a
fresh context, interleaved contexts, the first same-context marker, and an
unrelated marker before the first present. Explicit types and the existing
stalled-marker guard passed.

## Approved behavior

- Store the previous asynchronous present ID as `std::optional<uint64_t>` in
  the AntiLag2 instance. ID zero and UINT64_MAX remain ordinary valid IDs.
- With no previous observation, the existing repeated-ID fallback is false.
  A later matching ID in the same instance retains the current inference.
- An explicit `MarkerParams::interpolated` value remains authoritative.
- Preserve the stalled game-marker fallback and its threshold of 3.
- Clear previous-ID history and the last game-present marker count at a new
  initialization attempt with no live API context, and during deinitialization.
  A rejected duplicate init of a live context must preserve its history.
- Protect history comparison, update, and clearing with an instance mutex.
  Release this mutex before any Windows/SDK/driver callback.

## Concurrency and lifecycle boundary

`WrappedIDXGISwapChain4::_localMutex` serializes one wrapper only. The general
async-marker dispatcher does not hold a universal presentation lock. Therefore
moving the static into a plain unsynchronized instance field is insufficient.
The new history mutex protects only the optional's storage and operations.

Normal output retirement removes the active shared pointer, waits for its
users, and then calls deinit. This change relies on that existing SDK lifecycle
ownership; it does not support tearing down a driver context while a caller is
using it. `State::frameCount` remains an existing plain global count; this patch
does not claim complete thread safety for the stalled-marker path or associate
multiple output streams with actual displayed pixels.

## Scope

Product files: `OptiScaler/low_latency/low_latency_tech/ll_antilag2.h` and `.cpp`.
Add one source-extracted marker-history test. Adapt the three existing CPU
fixtures that extract affected methods so they contain the required fields.
No SDK/model/MFG-quality change, AntiLag2 disable, global real-only fallback,
DLSSG modulo replacement, or claimed physical FPS improvement.

## Acceptance

The test must compile the real class and real init/deinit/marker methods,
replacing only Windows and driver boundaries. It must first fail on the current
source, then pass for first IDs, explicit authority, independent instances,
same-context repeats, unrelated markers, stall behavior, same-object lifecycle,
failed init, and rejected duplicate init. Concurrent same-instance calls must
not introduce an unprotected history variable; driver callbacks must execute
without the history lock held. Existing XeFG batch, DLSSG forwarding, and
upstream lifetime fixtures must still pass after their field-only adaptations.

The repeat-ID heuristic is still not proof of proprietary real/generated
output order. Full DLSSG/XeFG output-type correctness and the FPS incident remain
open.
