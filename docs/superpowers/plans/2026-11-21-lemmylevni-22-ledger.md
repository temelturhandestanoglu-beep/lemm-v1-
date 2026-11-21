# 2.2 execution ledger

## Baseline and authorization

- 2.1 base `49b8f907420b9a9226ffa72c8ba481f60d01c7e3` clean at start. Its fresh same-source full CPU evidence is `work21/build21/cpu/results.json` (15 steps passed). Its install matrices and archive restoration passed. This baseline is reused; no source edit occurred in 2.1.
- Explicit user instruction authorizes the scoped implementation, local release and private project-memory update. No permission question is pending.
- 2.2 release worktree branch `release/2.2.0`; isolated feature worktrees use that design commit as base. Final package status is candidate.1, not hardware accepted.

## Preflight: shared contracts

| Concern | Owner / rule |
| --- | --- |
| LmxxfBackend header/cache | Task 1 owns session lifetime; task 3 adds only try-read observation. Sequential integration preserves both. |
| Config | Task 1 owns DlssNr ReleaseOnIdle plus policy publication; task 2 only reads legacy XeSS UnrealDepth. No new Unreal visible key. |
| menu_common | Task 1 publishes existing toggle; task 3 appends tab 6. Preserve indices and shortcuts. |
| Runtime ABI | Task 1 optional export/capability, unchanged old structures. Controller verifies new export allowlist and packaged DLL. |
| Status provenance | Only timestamped owner/route/job-matching observations count as current. Task 3 may omit unimplemented producer observation. |
| Project/workflow/release scripts | Controller only; agents report new files and focused commands. |
| Full builds | Controller after feature integration/freeze; agent focused host tests first, no shared output directories. |
| Parallel writes | Separate worktrees; no two agents mutate a checkout. Cherry-picks are serialized. |

## Rulings

1. Automatic UE scene-depth capture excluded: missing same-frame/view producer identity. GPU fences cannot prove that identity. Correct only resources supplied in the same Execute.
2. Do not copy upstream timer-based release or Vulkan device idle into Present. Incomplete completion evidence retains ownership.
3. UI chosen settings are not runtime success. Local FGOutput 4 is Reprojection, not F5Low.
4. User authorization supersedes any skill suggestion to ask for the already authorized design/release again. Independent review and actual tests remain required.
5. No public remote publication, hardware acceptance, VRAM/FPS claim or private Daniel runtime claim is part of this deliverable.
6. Independent builder review identified post-transfer policy races, host code lifetime and cleanup-only XeSS state. Rulings added to the design and sent to implementers: atomic release/no partial return, owner-generation reconciliation, worker module lease with no loader-lock wait, and no context resurrection after failed parameter destruction.

## Progress

- Design reconnaissance completed for all three features; reference notes in `work22/*-design.md`.
- Private Notion release/memory page created and current pointers updated. Source, artifacts and 2.1 limits recorded.
- Implementation and test evidence pending.
