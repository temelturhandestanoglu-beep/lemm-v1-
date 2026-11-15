# H024 integrated x64 packaging overlay

This source overlays a **complete** verified H019/H020 payload tree. It is not a
standalone patch package. The controller supplies the final matching H024 DLLs.
The `normal/` upstream distribution, original classic/x86 installer, proxy DLLs,
and host executable are preserved; this overlay's transactional entry is x64.

## Stage and finalize

Copy the full baseline to a private stage. Put identical final open host bytes in
`opennr/OptiScaler.dll` and `daniel09/OptiScaler.dll`, and the final Mochi runtime
in `opennr/MochizukiNrRuntime.dll`. Then:

```sh
python packaging/h024/finalize.py /absolute/private/full-stage --overlay
```

The helper rejects changes to the frozen compatibility mapping and immutable
runtime payload. Only the Mochi runtime source hash may change. It adds exactly
the pinned private public-FFX target, checks the full FFX license mapping, rejects
closed-provider/model filenames, and permits `.bin` files only by the audited
558-entry path/size/hash auxiliary table. It updates the retained legacy Daniel
helper's **open host** pin, H024 build metadata and the complete critical manifest.
It does not replace the third upstream host or x86 transport. Source-checkpoint
archive auditing and final ZIP/parts production belong to the controller.

## Install and recover

```powershell
.\installer\h024\install.ps1 -Target 'D:\Game\Game.exe' -Engine mochizuki -Models 'D:\LocalModels'
.\installer\h024\install.ps1 -Target 'D:\Game\Game.exe' -Engine daniel09 -Binding 'D:\Local\runtime-binding.json'
.\installer\h024\install.ps1 -Target 'D:\Game\Game.exe' -Action undo
.\installer\h024\install.ps1 -Target 'D:\Game\Game.exe' -Action uninstall
.\installer\h024\install.ps1 -Target 'D:\Game\Game.exe' -Action recover
```

Snapshots live in `lemmylevni-h024-history`. The generation's `before` is the
first pre-H024 state; `original` is the reconstructed pre-mod state. Each new
operation also retains a rollback snapshot, including new/changed user files.
`pending.json` is published before live root replacement; the next invocation
validates recovery data and restores the operation's prior state. A named mutex
serializes H024 operations per game. Existing historical backups are not deleted.

This is tested process-interruption recovery, not a claim of hardware/power-loss
atomicity. Corrupt recovery data causes refusal rather than blind deletion.
Legacy v2 journals have checked original inventories; v1 text journals lack
historical original hashes, so their prior authenticity cannot be established
retroactively. They undergo strict record/path validation and private replay.

Profiles use the agreed `[DlssNr]` H024ProfileVersion=1 keys: MochiEnabled,
MochiApplyAfterRR, MochiPresentWithoutUpscaler and their Daniel counterparts.
`NrBackend` and `[Inputs] ExternalNrInputs` change in the same filesystem commit.
Engine-specific model/quality fields and native FG preferences are preserved.
Complete schema1 profiles are authoritative even during a menu-pending engine
switch. Absent/explicit schema0 or incomplete active profiles migrate generic
controls only when the old backend is exactly `mochizuki` or `daniel09` (case
insensitive). Missing generic controls retain valid saved values/defaults;
explicit generic `auto` uses the host's false default. Old `daniel`, `auto`,
missing/unknown backend and the unsupported `mochi` spelling do not identify
Daniel09 or Mochi profiles. Empty/malformed/future schema markers and malformed
saved profile booleans are refused before any profile key is written.

Binding validation matches the runtime's integer schema/model length, absolute
path, directory/file kind, 64 KiB record limit, digest, and HT/CC model capability
contract. The host pin is unchanged. `binding-positive.Tests.ps1 -ProviderFile
<local-exact-pinned-host>` can use actual local provider bytes without any hash
substitution; the provider is copied only into that test's external private
fixture, never into this overlay or a distribution.
`OptiScaler/h024-assets.json` records runtime/model hashes; `available` alone is
never evidence of readiness. Installer journal `engine` is the last installer
selection; the current/pending engine is determined by the game's INI.

## Verification

Run against a disposable full package and the separately prepared fixtures:

```sh
python packaging/h024/tests/run.py \
  --pwsh /absolute/pwsh \
  --package /absolute/private/full-stage \
  --fixtures /absolute/installer-fixtures \
  --output /absolute/new-evidence-directory
```

The runner disables optional PowerShell/.NET telemetry. Production scripts have
no network calls. Transaction tests use real open host/runtime bytes, synthetic
game PE files, and a clearly labeled private substitute **only** for unavailable
closed-provider/model acquisition. Separate tests exercise the actual asset
validator's rejection and pinned model-selection policy. No positive Windows
extractor/provider/import/inference or GPU/gameplay result is claimed.

All production syntax targets Windows PowerShell 5.1; execution here used Linux
PowerShell 7.4.6. The controller runs integrated C++ regressions and final H024
binary verification separately.
