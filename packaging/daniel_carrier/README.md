# Complete HF7 package with Daniel carrier isolation

This assembler changes one executable payload: `opennr/MochizukiNative.dll`.
It keeps the complete, sealed HF7 package and refreshes only current Native,
catalog, source, test and seal metadata. The release label is
`base-r5-daniel-carrier-fix`; the title is **Daniel taşıyıcı izolasyonu**.

It does not modify installer logic, layout, models, quality settings, runtime
destinations, core, host or x86 proxies. It does not claim that the PID5060 DX9
XeFG SDK Present1 incident is fixed. Physical game/GPU verification and new F5
features remain false in current release metadata. Historical evidence remains
byte-identical and keeps its original source revisions.

## Inputs

- A clean committed checkout descended from HF7
  `d38da913800c079f1072d9fb8761a101818a56cc`.
- `--native-build`: a full clean release output from
  `tools/build-mochizuki-native-cross.py`, containing `MochizukiNative.dll`,
  `build-result.json`, `source-manifest.json`, and `source-files.json`.
  Development/incremental/fixture builds are refused. The full source snapshot,
  source subset, 42 translation units, x64 architecture and pinned export ABI
  must match the current source.
- `--test-results`: the current embedded
  `tests/test_daniel_carrier_isolation.py` `results.json`, rerun after the final
  commit. Adjacent `compile.log`, all 24 case logs and `carrier-isolation.cpp`
  must still exist. The assembler validates their hashes, output, exit codes,
  exact case set and exact generated production bodies against the source.
- `--base`: optional extracted HF7 full package override. The default is the
  preserved delivery's validation package. Its two seals, 4,051 members and
  1,120,052,699 expanded bytes are pinned; all members are verified.

The current raw regression runner report is accepted directly; no hand-authored
pass wrapper is needed. Baseline RED and standalone controls can be delivered
separately; this package's current test report explicitly covers the 24 embedded
cases. It does not claim a full current CPU workflow or Windows execution.

## Assemble and verify

```sh
python3 packaging/daniel_carrier/release.py \
  --native-build /path/to/native-build \
  --revision COMMIT40 \
  --test-results /path/to/current/results.json \
  --out /path/to/new-package > /path/to/assembly-receipt.json
```

Add `--archive /path/to/new-package.zip` only when a ZIP is wanted. Without it,
the assembler writes the verified package directory and creates no archive;
the delivery process can create and verify a 7z container separately. Archive
output must be outside the package and all immutable input directories.

The same arguments with `--verify-only` perform a fresh read-only check of an
existing output. Source and build evidence must still match. Receipt output
belongs outside the sealed package, since adding it afterward would invalidate
the manifest.

On the same filesystem, protected baseline files are hardlinked into a temporary
stage. Every mutable existing file is copied before any writes; in particular,
Native, catalog/payload/current metadata and all three seal files are detached.
The base is fully verified again before publication. No output is overwritten.

## Current versus inherited provenance

`source_revision` identifies the current release source. Native receives that
new source revision. The inherited core, helper host and DXGI keep their HF7
source revision in `payload_roles`; their current-release `rebuilt` flags are
false and their original build receipts remain unchanged. The primary
`binary_source_revision` and `installer_source_revision` stay at HF7 and their
scope is explicit. `package_metadata_source_revision` identifies the updated
packaging metadata.

`evidence/daniel-carrier/hf7-preservation.json` records protected baseline bytes
and allowed changes, with original seal identities. The final manifest binds
this receipt and all new evidence. The external assembly receipt includes new
seal identities and a comparison of every baseline member, avoiding a
self-hashing evidence cycle.

The source patch reconstructs the new Git tree from the pinned HF7 source and
is paired with a full source SHA256 snapshot. It does not pretend to recreate
the original Git commit object; `SOURCE-RECOVERY.md` explains that distinction.

## Checks

```sh
python3 packaging/daniel_carrier/test_release.py
```

These tests exercise protected content/size checks, missing/extra files,
hardlink detachment, inherited revision metadata, false game-fix claims,
immutable output paths and stale/failed regression evidence rejection. Actual
candidate assembly requires the final committed Native build and current test
results. The separate `test_install.py` exercises the real PowerShell installer
against the sealed candidate; it must run before describing installation as
tested.
