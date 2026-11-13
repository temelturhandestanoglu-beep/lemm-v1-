# Canonical H024 checkpoint source restoration

`restore-source-h024.py` is the current authenticated H024 restore helper,
recovered as tracked source and extended only to admit `.inc` C/C++ source
includes. `checkpoint-restorer-provenance.json` records exact old/new hashes.
Final checkpoint assembly copies these canonical helper bytes unchanged to
`progress/H024-Mega/restore-source-h024.py` and regenerates the checkpoint
manifest from the final tree.

The pinned H022/H023 restore scripts under `test-fixtures/checkpoint` are
byte-identical historical test inputs. Their pins in the H024 helper are
unchanged. They are not alternative final restoration entries.

Run the source-independent behavioral suite using only Python's standard library:

```sh
python3 packaging/h024/rebuild-tools/test_restore_h024.py
python3 -m unittest discover -s packaging/h024/rebuild-tools -p 'test_*.py' -v
```

The suite retains all 26 historical guards and adds a legitimate `.inc`
apply/replay case. Models and weights directories remain forbidden for `.inc`
as well as the existing file types. Declared paths, complete inventory, every
payload digest, existing target hashes, symlinks, metadata, checkpoint manifest,
environment lock, pinned history and `XeFGFlipQueue=off` checks remain enforced.

When invoking the tracked helper directly for an existing repository, pass an
explicit `--checkpoint /absolute/checkpoint --apply-only /absolute/repository`.
For full restoration pass the fresh workspace containing its checkpoint,
environment and pinned source archive. No compiler, game or GPU is executed by
the restorer or these tests.
