# B2 — DX9 late answers retain shared-input ownership

## Result

Acceptance attempt **1 of at most 2 passed: 160/160 cases in seven groups**.
Attempt 2 was not used. These are Linux CPU fixtures with Win32/D3D boundaries;
no Windows product build, Windows execution, GPU execution or game benchmark was
performed for this item.

The production changes are confined to `tools/dx9-x86/bridge.h`,
`tools/dx9-x86/dx9_exchange.h` and `tools/dx9-x86/dx9_wire.h`.

## Behavior and ownership

- An attempted request that misses its answer deadline enters `Late` only while
  the duplicated helper process handle reports `WAIT_TIMEOUT` and a
  non-consuming pipe health check succeeds. Real transport, process and ACK
  identity failures remain faults.
- The original request stays outstanding. Native game presentation continues,
  and the bridge collects its ACK before another shared-stage capture or request.
- A late ACK still validates session, render, present, generation, viewport,
  stage generation, frame ID and completion timestamp. It retires the original
  shared input; a result past the soft deadline is not substituted for the
  current game presentation.
- Retirement occurs at the original answer deadline plus 5000 ms. The worker
  also enforces this when the game stops polling. No poll renews the deadline.
- More than ten distinct late requests in the latest 600 actual game Presents
  faults. Repeated polls of one request count once. Existing fault strikes and
  process-exit requirements for releasing quarantined inputs remain in place.
- The host exposes no warmup API. Frame requests in the first 120 actual game
  Presents after host readiness use a 2000 ms answer deadline and 75 ms soft
  deadline. The window is restarted when a replacement host becomes ready.
  Initial Build/Depth controls retain the existing 30-second startup budget;
  the fallback only extends lifecycle frame answers.
- A worker that has not attempted its first `WriteFile` still cannot begin
  posting after the original answer deadline. The additional retirement period
  applies to ownership that may already have reached the helper, preserving the
  existing `NotIssued` contract.

## RED evidence

The final 18-case fixture compiled with AddressSanitizer and UndefinedBehaviorSanitizer
against the exact original base `13618158c033429e921c77a0c854d4480dc97499`.
It produced **14 behavioral failures and four pre-existing safety passes**.
There were no compiler or fixture-setup failures used as RED evidence.

The four base passes are dead peer, broken pipe, failed peer wait, and a 6-second
initial Build ACK preserving its 30-second control budget. The failing cases
cover 250 ms recovery, the grace period before final retirement, immutable stage
ownership, rolling late counts, startup/restart deadlines, and actual validation
of a received late ACK. `red-results.json` records each result and the base
source hashes.

The fixture includes the real `Exchange` and transport code, extracts the full
production `Bridge`, and calls actual `Present`, `Answer`, `Receipt`, `Fault`,
`Started` and `DrainControl`. Replaced methods are limited to host launch,
surface/setup external boundaries and diagnostic output; the full list is in
the result JSON. It also invokes the actual DX9 `HookPresent` for native fallback.

## Acceptance command and groups

```sh
python tests/test_dx9_late_113_acceptance.py --out <new-output-directory> --attempt 1
```

| Group | Cases | Result |
| --- | ---: | --- |
| New actual Exchange/Bridge late cases | 18 | Pass |
| HF2 transport and identity safety | 50 | Pass |
| Existing host deadline 102 | 43 | Pass |
| Existing host deadline 103 | 33 | Pass |
| Bridge zero-wire NotIssued | 5 | Pass |
| Bridge deferred ACK contract | 1 | Pass |
| DX9 adapter selection | 10 | Pass |
| Total | 160 | Pass |

`acceptance-1-results.json` records the commands, exit codes and hashes of all
three production files. `green-late-results.json` records all new cases. The
adjacent group logs retain the complete reported fixture output.

The existing 201 ms ACK case now expects successful retirement, and existing
hard-stall cases explicitly check `Late` at the old deadline and fault at final
retirement. The invalid host completion-time case now uses a timestamp beyond
final retirement. Existing security, identity, partial I/O, cancellation,
quarantine and zero-wire tests were retained.

## Remaining validation

These fixtures verify control flow and ownership with deterministic API
boundaries. They do not measure real named-pipe scheduling, driver behavior or
GPU timing. The requested final all-role product build is deferred until B7.
