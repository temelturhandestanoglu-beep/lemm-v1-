# Daniel queued NR implementation plan

Baseline: `fab212075782a749a39608a410ffc29a0f935253`.
Design: `docs/superpowers/specs/2026-11-27-daniel-queued-nr-design.md`.
Worktree: external isolated `fix/daniel-nr-queue-ahead`.

1. Preserve current log identities and baseline tests; add a production RecordOwned queue-ahead regression and record its expected failure before changing backend behavior.
2. Extend the owned carrier with exact checked source retention; exercise successful retention, next-bind lifetime, stale cookie/context/list rejection, failure disarming, and balanced release.
3. Add explicit conversion preparation and allocation-byte accounting without changing Run's pixel computation; exercise resource reuse and allocation failure at controlled device boundaries.
4. Replace the single backend workspace/receipt with a three-slot bank and one active recording. Preserve all resources on uncertain submission, fence removal, and context retirement. Keep Daniel FG admission conservative.
5. Extend production-boundary lifecycle tests for queued work, pool exhaustion, exact completion, per-slot resource retention, discard and generation transitions. Add bounded Daniel-only diagnostic reasons to existing fallback telemetry.
6. Review the complete diff independently. Resolve concrete issues, then run the required build/test gates against the frozen candidate source. Package a Daniel-only 1.04 rc2 test candidate with unchanged models/INI and installer semantics if gates pass.
7. Preserve exact source and verification evidence in the existing private project checkpoint, save the deliverable, and update the project record with the user's XeFG success and the remaining physical Daniel verification limit.

Implementation is owned by root. Independent carrier and conversion work may be delegated with disjoint files. Routine engineering choices are made under existing user authorization; no repeated permission gate is introduced.
