# INT4 recovery during an existing FP8 installation

## Failure and scope

An existing valid `dlssnr-small.bin` satisfies the selected FP8 network. Before
this fix, that also prevented model extraction when `dlssnr.bin` was missing or
failed its pin, even if an existing validated Daniel binding pointed to a local
model with `has_classic=true`. Optional INT4 conversion then had no accepted
classic input and was skipped. The installation could report both engines
available while the INT4 menu entry still lacked its weights.

This is a reproducible conditional installer failure. It does not establish
which model bytes are present on any user's machine. Runtime DLLs, menu gates,
model pins and GPU behavior are outside this change.

## Recovery contract

- Binding capabilities are retained only after the existing provider, model,
  type and path validation succeeds. `has_classic` describes that binding's
  `model_file`, never a different explicit `-ModelDll`.
- When Mochi is requested and no pinned classic model was discovered, that
  verified classic-capable source is extracted even if FP8 is already usable.
  Classic and derived INT4 outputs must pass the unchanged SHA-256 pins and are
  copied and recorded through the normal asset path.
- A valid cached classic/INT4 pair needs neither extraction nor conversion.
  A source without classic weights, or without a verified classic capability,
  does not create a new classic requirement for an otherwise usable FP8 model.
- Once eligible recovery starts, a failed tool identity, process or output
  aborts before the live game transaction. An extractor that returns success
  without the promised classic output is also an error. No partial upgrade is
  committed and incorrect output is never accepted as a valid model.
- Existing FP8/Fast settings are retained. Preparing files does not select INT4,
  enable ACO, remove the hardware restriction or prove inference execution.

## Receipt and user status

`OptiScaler/h024-assets.json` keeps `schema=1` and the existing `available` engine
semantics. The additive top-level `int4` object reports:

| Field | Meaning |
| --- | --- |
| `files_ready` | Pinned classic and INT4 models, settings and menu-required asset paths are present in the prepared runtime. |
| `reason`, `message` | Explicit ready/not-ready explanation; the same message is displayed after a successful commit. |
| `classic_model_verified`, `int4_model_verified` | The respective model was accepted by its existing pin. |
| `classic_source_eligible` | The selected source is the same verified bound model and declares classic support. |
| `classic_recovery_requested` | Missing/unaccepted classic weights caused the new recovery path to run. |
| `missing_files` | Required relative model/asset paths that were not ready. |
| `hardware_verified` | Always `false`: installation is not a GPU compatibility or execution test. |

Reasons are `files_ready`, `mochi_not_requested`, `source_has_no_classic`,
`classic_source_not_verified`, `classic_source_missing`, and
`required_files_missing`. The success text states that ACO and compatible
hardware are still required to select INT4 Mixed.

## Focused public-entry regression test

Run from the source root with a complete package directory and PowerShell:

```bash
python3 packaging/h024/tests/int4-recovery.py \
  --package /absolute/path/to/Lemmylevni-1.0 \
  --pwsh /absolute/path/to/pwsh \
  --output /absolute/path/to/fresh-test-output
```

The default reads the package as delivered, without applying a source overlay.
It requires the package's production installer files to match the source root
(`--source` can select that root). During development only, add
`--source-overlay` to copy the two changed installer files into the private
fixture package. The receipt records which mode was used and the production
input hashes. `--cases` selects individual named cases.

The ten cases cover missing and nonpinned classic weights in x64 and x86 host
layouts, cached models, a small-only source, a different explicit source, a bad
extracted classic model, missing promised classic output, and a bad derived
INT4 model. All call the public `install.ps1` with no `-Models` or `-Binding`;
existing game-local models and binding must be discovered normally. Successful
cases verify the new public receipt, displayed status, installed files and
exact restoration through public undo. Failure cases verify that live game
files and install history were not changed.

The test uses exact synthetic closed model/provider identities and replaces
the two Windows native model tools only in its owned private package. Provider
discovery code and production recovery logic are not replaced. It records
these boundaries explicitly and leaves the input package and source unchanged.
Linux PowerShell results are installer/control-flow evidence; they do not
execute the actual Windows converter, Windows PowerShell 5.1, GUI, GPU or game.

The existing `packaging/int4-addon/tests/installer-int4-availability.py` suite
adds converter identity/process failures and selected-INT4/ACO-off regressions;
`packaging/h024/tests/binding-positive.Tests.ps1` checks the existing binding
validation contract.
