# Native Windows model Prepare/refresh verification

This is a source-only private CI probe for production revision `fa558cc1ae7ff4007118d5fe14b51a8e75c8d355`, tree `97f89f9af144b39587e6c40faa4f181b43fac191`.

It loads thirteen unchanged installer files from the already verified internal package, including the configuration retirement policy used by shipped profiles. The complete package manifest and critical-list identities are checked during preparation; every selected file is byte/hash pinned in the transferred manifest. The existing 79 test specifications and fixture-producing Python functions come from fixed original source bytes using a narrow AST allowlist. No original module or builder import chain is executed.

The consumer runs under actual `powershell.exe` 5.1, Desktop edition, with `-STA`, matching the shipped launcher. The parent controller is PowerShell 7. Test inputs use an owned path containing Turkish characters, spaces, brackets and an apostrophe, below 260 characters. Child `LOCALAPPDATA` is removed. Only a known test-sentinel model digest can substitute for a closed model pin. An executable substitution additionally requires its complete owned path, actual binary digest and fixed extractor/converter role.

Two harmless fixture executables are built from `model-tool-fixture.cpp` by MSVC on the Windows runner. They contain no vendor source, models, runtime or GPU operations. Native argv/PID/module/role/exit/stderr events are checked along with the production Prepare/refresh outputs. Existing 79 cases retain their original ready/error, selected INI and live-game immutability assertions. Eight separately named native boundary cases cover successful stderr, nonzero extraction, wrong output, input mutation, rejected tool identity, failed optional/required INT4 cleanup and successful required INT4 receipt creation.

The test harness explicitly chooses UTF-8 console transport without altering any production script. Every child stdout/stderr byte stream is also retained as base64 in a text JSON file. Evidence export decodes raw UTF-8 bytes directly, preserving a BOM instead of silently stripping it.

## Local preparation

```sh
python3 -B build-payload.py \
  --repo /workspace/scratch/6421d6e9d4e7/lemmylevni-storage-winheaders \
  --revision fa558cc1ae7ff4007118d5fe14b51a8e75c8d355 \
  --tree 97f89f9af144b39587e6c40faa4f181b43fac191 \
  --package /workspace/scratch/6421d6e9d4e7/storage-winheaders-validation/internal-package \
  --out /workspace/scratch/3c3b899aa66a/native-model-r3/frozen-upload
```

An existing output directory is never overwritten. Preparation and local syntax/Windows-target compilation checks are not evidence that the native cases passed. Root independently reviews and uploads the exact payload before any remote execution.

## Explicit limits

`actual_vendor_model_tools_executed=false`, `vendor_weights=false`, `full_installer=false`, `full_product=false`, `gpu=false`, `game=false` remain mandatory. This probe does not verify the real vendor extractor/converter, private Daniel host/models, UAC/prerequisite installation, actual inference, displayed generated frames or game stability. It creates no product ZIP or GitHub release.

## Second native attempt

R1 stopped before all 87 product-function cases because Windows PowerShell could not auto-load Get-FileHash. The second attempt introduced a same-run inherited-versus-normalized PSModulePath probe. The Python intermediate process removes inherited PSModulePath only from each Windows PowerShell 5.1 child; LOCALAPPDATA remains absent. Every case verifies that Get-FileHash came from the Windows PowerShell system module directory. The 79 legacy and eight native boundaries, package source bytes, sentinel pins and failure requirements remain unchanged.

## Third native attempt

R2 passed 85 of 87 cases. The two shipped-profile cases stopped before model preparation because the transferred fixture lacked the static installer/retired-config.json policy read by H024-Profile. R3 includes the original 642-byte package policy, validated against both its release manifest and its critical-file list.
