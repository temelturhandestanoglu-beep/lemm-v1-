# S11 Daniel flow implementation plan

Spec: `docs/superpowers/specs/2026-11-20-s11-daniel-flow-design.md`.
Baseline: `c6f254edc4bef8463abd5645ff9686f2149911d9`.

## Global constraints

Work in `stabilization/s11-daniel-flow`; retain the clean S10 worktree. Product changes are limited to demonstrated boundaries. Root implements; agents independently reproduce, audit the host contract, restore pinned tools, and prepare a separate native Windows harness. Final review uses a fresh agent. No merge or default-branch changes.

## Task 1: option acknowledgement

Promote the failing production-body Dispatch reproduction to a repeatable repository test. Cover initial enable, 2x-6x, multiplier rejection, Reflex rejection, busy setter, guide recovery and retry. Update expected behavior for the existing pause/off path and assert accepted count and absence of constants on rejected normal dispatch.
Run against baseline: expected behavioral failures. Apply checked Dispatch and atomic transaction-local count publication. Run the focused group plus existing Common/present/guide groups: expected all green. Commit source and regression tests.

## Task 2: nonblocking internal admission

Promote the real wrapper/OwnedMutex/FG lock reproduction. Include foreign operation 2, busy 555, free, blocking and TEST cases for Present and Present1. Acquire the Daniel/DLSSG FG lease before bookkeeping; nonblocking failures return early. Preserve source lifetime and exact ownership release. Expected baseline failure then green after the minimal fix. Commit source and tests.

## Task 3: checked resource retirement

Promote the production Common/D3D12 lifecycle reproduction. Cover normal shutdown and release refusal, native failure, guide failure, retry, direct release and destructor retention. Factor a checked local release operation, keep the void base override as a guarded adapter, and propagate false from checked callers. Expected baseline failures then green with existing ANR lifecycle tests. Commit source and tests.

## Task 4: integrated verification and delivery

Add the three groups to the existing CPU workflow and run that actual workflow on the final committed source. Run only additional tests needed for uncovered contracts. Build the six Windows targets with pinned provenance. Review the whole source range independently; fix material findings with failing tests. Record native Windows/WARP evidence separately from CPU and vendor-GPU scope. Save source, evidence, reproducibility and Windows candidate; update the existing Notion project records.

## Review focus

Inspect reentrant or concurrent option mutations; count publication after setter callbacks; DO_NOT_WAIT admission before all bookkeeping and foreign owner label 2; false success after void retirement adapters; direct DestroyFGContext calls; destructor helper and COM lifetime; lack of physical GPU and first-Present/first-Evaluate proof. Do not equate a modeled SDK with the real Daniel host.
