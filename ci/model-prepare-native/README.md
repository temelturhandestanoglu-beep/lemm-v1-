# Native Windows model Prepare/refresh verification

This is a source-only private CI probe for production revision `fa558cc1ae7ff4007118d5fe14b51a8e75c8d355`, tree `97f89f9af144b39587e6c40faa4f181b43fac191`.

It loads twelve unchanged installer scripts from the already verified internal package. The complete package manifest and critical-list identities are checked during preparation; every selected file is byte/hash pinned in the transferred manifest. The existing 79 test specifications and fixture-producing Python functions come from fixed original source bytes using a narrow AST allowlist. No original module or builder import chain is executed.

The consumer runs under actual `powershell.exe` 5.1, Desktop edition, with `-STA`, matching the shipped launcher. The parent controller is PowerShell 7. Test inputs use an owned path containing Turkish characters, spaces, brackets and an apostrophe, below 260 characters. Child `LOCALAPPDATA` is removed. Only a known test-sentinel model digest can substitute for a closed model pin. An executable substitution additionally requires its complete owned path, actual binary digest and fixed extractor/converter role.

Two harmless fixture executables are built from `model-tool-fixture.cpp` by MSVC on the Windows runner. They contain no vendor source, models, runtime or GPU operations. Native argv/PID/module/role/exit/stderr events are checked along with the production Prepare/refresh outputs. Existing 79 cases retain their original ready/error, selected INI and live-game immutability assertions. Eight separately named native boundary cases cover successful stderr, nonzero extraction, wrong output, input mutation, rejected tool identity, failed optional/required INT4 cleanup and successful required INT4 receipt creation.

The test harness explicitly chooses UTF-8 console transport without altering any production script. Every child stdout/stderr byte stream is also retained as base64 in a text JSON file. Evidence export decodes raw UTF-8 bytes directly, preserving a BOM instead of silently stripping it.

## R2 child environment correction

R1 reached Windows but all 87 child processes failed to resolve `Get-FileHash` before the model consumer ran. Its source and returned evidence are retained unchanged. The original Python driver inherited the PowerShell 7 controller's `PSModulePath`. Microsoft documents that a Python intermediary bypasses PowerShell 7's direct Windows PowerShell path adjustment, allowing incompatible Utility modules to take precedence. The correction removes only `PSModulePath`, case-insensitively, from each Windows PowerShell child environment; the existing `LOCALAPPDATA` removal and all 79 + 8 model assertions are preserved.

Before any model case, the same Python launcher runs an inherited/sanitized capability pair. Both use the same known `abc` file and retain the existing `LOCALAPPDATA` isolation. The probe records actual child identity, module paths/versions, `Get-Command Get-FileHash`, and its real SHA-256 result. The sanitized child must resolve the built-in Utility module under its Windows PowerShell home and compute the known hash before the model loop may start. The inherited probe is diagnostic: it is allowed to succeed. R1 did not record its module-path value, so a later successful comparison cannot retroactively observe it.

Probe serialization uses .NET and a limited JSON encoder instead of Utility's `ConvertTo-Json`, preserving diagnostics when module autoloading itself is broken. It does not import a different module, replace `Get-FileHash`, or load a production script.

Primary references: [about_PSModulePath](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_psmodulepath?view=powershell-7.6) and [Get-FileHash in Windows PowerShell 5.1](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/get-filehash?view=powershell-5.1).

## Local preparation

```sh
python3 -B build-payload.py \
  --repo /workspace/scratch/6421d6e9d4e7/lemmylevni-storage-winheaders \
  --revision fa558cc1ae7ff4007118d5fe14b51a8e75c8d355 \
  --tree 97f89f9af144b39587e6c40faa4f181b43fac191 \
  --package /workspace/scratch/6421d6e9d4e7/storage-winheaders-validation/internal-package \
  --out /workspace/scratch/6421d6e9d4e7/continuation21/model-prepare-native/r2/frozen-upload-r2
```

An existing output directory is never overwritten. Preparation and local syntax/Windows-target compilation checks are not evidence that the native cases passed. Root independently reviews and uploads the exact payload before any remote execution.

## Explicit limits

`actual_vendor_model_tools_executed=false`, `vendor_weights=false`, `full_installer=false`, `full_product=false`, `gpu=false`, `game=false` remain mandatory. This probe does not verify the real vendor extractor/converter, private Daniel host/models, UAC/prerequisite installation, actual inference, displayed generated frames or game stability. It creates no product ZIP or GitHub release.
