# Incremental correction build

The builder only accepts the SHA-pinned published 1.5.5 ZIP, a clean checkout at the requested full revision, explicitly passing same-revision build reports for core/runtime/helper/replay, and successful same-revision tests. All PE identities (hash, length, architecture, exports) are read from the actual input files. Fixture build reports are rejected. The official Streamline SR carrier is verified against the tracked vendor lock.

```sh
python -B packaging/v155patch/build.py \
  --base-zip /work/base/Lemmylevni-1.5.5.zip \
  --core-dir /work/core --runtime-dir /work/runtime \
  --host-dir /work/host --replay-dir /work/replay \
  --vendor-root /work/vendor --revision FULL_COMMIT \
  --test-report /work/tests/results.json \
  --out /work/Lemmylevni-1.5.5-Duzeltme1

python -B packaging/v155patch/test-installer.py \
  --patch /work/Lemmylevni-1.5.5-Duzeltme1 \
  --base /work/base-extracted/Lemmylevni-1.5.5 \
  --pwsh /path/to/pwsh --out /work/patch-installer-results
```

The published source base defaults to `47c5fa5c2c49b669b8dafd3d29d364e1dbabcd32`. An offline checkout that lacks that Git object can explicitly identify an independently verified equivalent source base with `--source-base FULL_COMMIT`; the resulting manifest records both identities.

The transaction changes only the core, Mochizuki runtime, x86 helper and new Streamline SR path. `Olcum-Araclari` tools are portable package tools, as in the original release; they are not registered game files and are never introduced as new game transaction roots.

The launcher pins the complete patch integrity document before loading the inherited H024 engine. The patch also regenerates `critical-files.txt` from actual contents, so `H024-VerifyPackage` can verify it. Full-package install.ps1 is deliberately absent. Only the dedicated patch validator accepts the single new SR path and changed core exports. Generic `L11-ValidateUpdate` remains byte-for-byte the published baseline.

Installed target identity, layout, closed-game/helper check, per-game mutex, state and rollback journal validation are reused from H024. `L11-CommitPlan` provides staging, conflict detection, durable rollback and recovery. A scoped observer additionally protects the newly introduced SR file against an insertion during staging. The patch rollback wrapper only accepts the last transaction bearing this patch's marker; it cannot fall through to a full uninstall.

Fast producer checks:

```sh
python -B packaging/v155patch/tests/test_builder.py
```

Private parser-only replacement fixtures can exercise the real PowerShell installer before fresh binaries are available:

```sh
python -B packaging/v155patch/tests/make-fixture.py --base-zip BASE_ZIP --out NEW_PRIVATE_DIRECTORY
```

Its output is named `PRIVATE-INSTALLER-FIXTURE`, carries `fixture:true`, contains nonexecuted synthetic replacement PEs and must never be delivered. The production builder does not accept these fixtures. Installer test results distinguish fixture payloads, actual Windows execution, GPU execution and game execution. Use the actual produced patch for release acceptance; run the same installer CLI on Windows as well.
