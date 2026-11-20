# Native DXGI private-data retirement validation

## Scope and authorization

Continue the approved private Windows CI work for Lemmylevni 2.0. The previous
production revision `864f540bde1d5ad234c5300afc23c4ef194bf07f` remains immutable in
its original worktree. This isolated worktree is for a narrowly demonstrated
native defect and its regression tests. Do not change or distribute private
Daniel host/model binaries, publish a release, or claim physical-GPU/game/MFG
acceptance from the WARP harness.

## Evidence before changes

Windows run 44776863639 passed six of eight cases, but artifacts could not upload
because the repository account's Actions artifact quota was full. Run 44777977183
added complete, hash-verifiable text evidence to its job log without modifying
production or case assertions. All 27 text files were reconstructed with matching
byte counts and SHA-256 hashes. The two failing cases were `resize-explicit` and
`manual-unbind`: native clear returned S_OK, subsequent native GetPrivateData
returned S_OK, and the harness rejected the returned association as malformed.
The exact returned size/null tuple still needs direct instrumentation.

The native binding case called its first Present(0,0), received S_OK, retained the
exact queue and association, and executed a copy/readback/fence on WARP. Both DXGI
and D3D12 debug queues were available. This is a native boundary result with a
fixture caller DLL, not execution of the private vendor host or the full product.

## Work sequence

1. Add native observation of HRESULT, byte count and null pointer for private
   interface storage/clear and compare zero-size SetPrivateData removal. Keep
   the production subset pinned to 864f540 for the initial regression run.
2. Distinguish the harness's optional-empty representation from production safety.
   Required associations and malformed sizes remain strict. Add two real-chain
   regressions: successful native resize followed by the wrapper's CancelPending
   boundary, and repeated native explicit resize. A separate bound chain must
   retain its queue and execute copy/fence work; a fresh chain must still bind.
3. Add CPU retained-reader regressions for transient S_OK/null metadata, with a
   one-shot barrier. Preserve conservative shutdown when a live record cannot be
   read. Do not classify arbitrary null metadata as proven absence.
4. Implement only the smallest change justified by the observed native tuple and
   failing production regressions. Prefer retiring the storage correctly over
   weakening the unreadable-record safety checks. Verify failed clear, retained
   readers, failed resize and pending binding behavior.
5. Independently review the production/test diff; run the affected behavioral
   groups and native RED-to-GREEN evidence. Freeze a new source commit if changed,
   rerun all required CPU gates and the complete Windows-target core build, then
   refresh the source snapshots/manifest and execute final native CI on that exact
   commit. Distinguish source commit and CI commit in all records.

## Acceptance and remaining boundary

All native cases must have readable, byte/hash-verified evidence. A case failure
must fail CI. The text evidence step must fail on missing/oversized evidence;
optional duplicate artifact upload may fail independently on account quota.
No stable package follows until the private vendor host, target physical GPU and
real game behavior are actually validated. Passing these tests must not be
described as evidence for those unexecuted paths.

## Observed regression and implemented correction

Native run 44779813063, CI commit `ea0df10b5ea97ff00822ce12e55fe03fce381e77`,
executed the unchanged 864f540 production subset with the expanded eleven-case
harness. All 33 text evidence files were reconstructed and SHA-256 verified.
The native probe observed Interface(null) followed by GetPrivateData returning
S_OK, eight bytes and a null pointer. Zero-size SetPrivateData removal instead
returned DXGI_ERROR_NOT_FOUND, zero bytes and null on the subsequent read.

Nine cases passed. Both new isolation cases failed in production: B resolved its
correct queue before A's follow-up operation, then returned E_NOINTERFACE after
CancelPending(A) or A's second explicit resize. In the repeated-resize case a new
C binding was also rejected. The CPU model was corrected to the observed native
storage behavior; its two new availability regressions failed for the same reason.

The production change replaces exactly two Interface(null) calls with zero-size
SetPrivateData removal. It does not change ReadBinding's strict handling of null,
wrong-size or unreadable live records. Known records are still invalidated before
the clear attempt; metadata errors with potentially retained readers still close
lookup even when the clear itself succeeds.

Affected-group verification passed 34 binding-retry, 41 interop and 24 native
factory cases (99 distinct cases). Six focused cases also passed separately.
Four retained-reader safety guards stayed green; a generated-TU-only experiment
that incorrectly normalized null metadata to absence made the two new null
guards fail on the stale-reader assertion. No such normalization was committed.
ASan/UBSan were active; LeakSanitizer remained disabled for the ptrace environment.

The final clean-commit CPU workflow, full core cross-build and native Windows
rerun are the next verification gates. Their evidence must record the new source
commit separately from the private CI commit. No product package is published.
