# R5 stability scope

Baseline: `257ba6b7946b1d23c61d966cf9cc860a74802e07` (1.1 Base R4).

The user requested another implemented stability and bug-fix iteration. This
iteration corrects reproduced XeFG input bookkeeping defects without changing
model selection, quality, resolution, passes, Fast settings, zero Warmup, F5,
the default-disabled FrameReuse setting, or the available providers/bridges.

## Required behavior

- Native optional HUD/UI input copies must keep the same source frame and lag
  already promised by constants for depth/motion. Later captures must not
  overwrite any of those promised source slots or the copied constants payload.
- Fallback reset records belong to the full 32-bit present ID. IDs 100 and 104
  must coexist. A rejected constants call must not consume its reset record;
  a new fallback recorded during an unlocked SDK call must also survive it.
  A lag-to-zero transition must acknowledge an existing record with a real reset.
- Reset bookkeeping is bounded at 256 IDs. Saturation conservatively resets
  affected context history until explicit cancellation/context retirement;
  it must not silently evict an unconsumed reset or release GPU ownership.
- Native resource-tag bookkeeping accepts all nonnegative XeFG API results,
  retains valid UI/HUD-less inputs on warnings, and clears them on errors.
- Independently reproduced equivalent main-provider admission errors may be
  corrected with the same nonnegative-result contract. Presentation-status
  telemetry has separate semantics and is outside this change.

## Deliberate boundaries

The first optional UI tag arriving after an already accepted constants call
remains open. Solving it requires a separately validated deferred-constants
transaction at the provider Present boundary; blindly repeating the successful
SDK constants call or resetting every UI-less frame is not an accepted fix.
Accepted but never presented frame reservations retain their existing explicit
cancel/Present/context lifetime. No elapsed-time reclamation is introduced.

## Evidence and delivery

Each bug needs a failing real-code CPU regression before its correction, then
the original 56 native lifecycle cases plus new relevant cases. The release
requires fresh builds of all three Windows DLLs, the complete project CPU
workflow and existing package/installer gates at one committed source revision.
CPU doubles, software Vulkan, Windows cross-compilation and real PowerShell
transactions must remain distinct from physical GPU/game acceptance.
