# Canonical H024 build and checkpoint tools

`run-clean-build.py` is the tracked clean-build entry and invokes its sibling
`verify-h024-build.py` before and after the locked host builder. The final
controller must use this pair and include identical copies in the full source
archive. Pass the reviewed final translation-unit count explicitly; the unchanged
runner's historical default is not a current final count.

The generator `tools/write-amd-graphics-source-id.ps1` and Python verifier are
byte-identical to the R2-approved v25 pair. `source-identity-provenance.json`
retains earlier provenance and the explicit contract transition. Both use
injective repository-relative `OptiScaler/` and `third_party/` paths, raw byte
hashes, UTF-16 ordinal ordering, LF-joined UTF-8 manifest bytes, and a generator
self-hash. Recognized source includes `.cc` and `.inc`; generated/intermediate
inputs and external SDKs are outside the embedded host identity. The pre/post
snapshot separately binds physical SDK and vendored runtime/data inputs and
rejects source links/reparse points.

The six reviewed real integration tests require an explicit canonical verifier
path in this source layout:

```sh
python3 tests/test_amd_graphics_source_identity.py \
  --verifier packaging/h024/rebuild-tools/verify-h024-build.py \
  --pwsh /absolute/path/to/pwsh --out /new/external/evidence
H024_PWSH=/absolute/path/to/pwsh python3 -m unittest discover \
  -s tests -p test_h024_source_identity.py -v
```

The retained four-test suite preserves the actual compiled vendor-header
mutation and ONNX coverage, and now admits the two distinct same-suffix roots.
Their content swap must change both executed PowerShell and Python identities;
old rejection and project-relative literal expectations are explicitly replaced.

## Current cumulative checkpoint entry

Use `assemble-current-checkpoint.py` for the current continuation. The retained
`assemble-recovery-checkpoint.py` is the exact v25 I3/R3 implementation and
provides the reviewed text selector; its historical workspace layout/defaults
are not the current entrypoint. `v25-release-provenance.json` records recovery
hashes and the still-independent-review scope of the nested-VCS delta.

```sh
python3 packaging/h024/rebuild-tools/assemble-current-checkpoint.py \
  --previous /immutable/checkpoint-v25 \
  --source-repo /final/source --source-commit FINAL_40_CHARACTER_HEAD \
  --base-repo /honest/local/H023 --base-commit HONEST_LOCAL_H023_COMMIT \
  --environment /physical/environment39 --output /new/checkpoint \
  --version 26 --ledger /current/active-ledger.md \
  --evidence /explicit/evidence-selection.json \
  --phase final-source-awaiting-binary-validation \
  --task-status 'Reviewed source integrated; final gates pending' \
  --report /new/external/assembly.json
```

The evidence selection is a JSON object mapping unique one-component labels to
absolute file/directory paths. Only the retained text selector's supported
extensions are copied; `.inc` is included and nested `.git`/`__pycache__` metadata
and links are omitted. The resulting provenance enumerates every selected byte
hash. Supply an explicit text-evidence selection, not downloaded archives or
installed compiler/model/provider payloads.

The entry authenticates both historical helper pins before importing inherited
code and verifies the predecessor's complete manifest/overlay/environment lock.
It validates clean final Git blobs and the nine unchanged SDK gitlinks, fetches
the supplied honest local objects into a disposable bare repo, exports the full
H023-to-final A/M delta and validates it with the unchanged restorer policy.
Deletions, changed gitlinks, links, unsafe/colliding paths, unsupported source
payloads, wrong source HEAD and changed environment inputs are rejected. There
is no fabricated historical Git object or replacement permissive environment
lock. The predecessor, its historical ledger, old branch snapshots and prior
source/metadata records are preserved; the active ledger is copied separately.
The candidate is verified before it is renamed into the new output directory.

Assembly records pending actual restore/binary/release validation. The controller
must subsequently perform actual cumulative source replay in a new tree, compare
final source bytes and gitlink pins, then seal metadata/evidence and replay sealed
bytes if changed. Final archive initialization, real payload tests, ZIP/member
hash verification and split/join proof are separate gates. Assembly never
asserts Windows/GPU/game success.

## Download evidence

Keep `prepare-download.py`, `download_joiner_evidence.py`, both joiner test
drivers, evidence-gate regression and `Join-H024.ps1.in` together. Final splitting
requires current schema2 basic8 and edge12 reports with exact template SHA256 and
observed PowerShell host/engine/version/path identity. Pass both
`--fixture-results` and `--edge-fixture-results`. The final exact ZIP must already
have whole-CRC/member-hash proof; the preparer then actually joins and repeats.
Historical fixture success is not a final distribution result.
