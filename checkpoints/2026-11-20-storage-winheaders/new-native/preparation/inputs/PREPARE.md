# Root handoff: Windows storage helper probe

## Third-attempt inputs ready; complete native acceptance is pending

The templates are complete and bind to the production API added by the storage-root implementation owner:

- `mochi::storage::ModuleFileName(Query&&)` receives a real `GetModuleFileNameW` callback.
- `ParentDirectory(const std::wstring&)`, `Normalize(fs::path)` and the actual resolver/binding functions are compiled unchanged.
- The 20 cases are declared in `template/ci/storage-roots-native/run-native.ps1`. Cases use real Windows files and NTFS junctions, not replacement filesystem stubs.

At preparation time the active, uncommitted header SHA-256 was `9e39b4c593ccb7eb47e5dec8ae5cf2e1230d7f72d3fea0b9b244caf698609829`. This is not a final integrated source identity. Do not upload a stale header copy from a local compile directory.

## Freeze and payload generation

After the integrated production source is committed and clean, run:

```sh
python3 continuation20/storage-native-prepared/build-payload.py \
  --repo /workspace/scratch/6421d6e9d4e7/lemmylevni-storage-winheaders \
  --revision <exact-integrated-commit> \
  --tree <exact-integrated-tree> \
  --out /workspace/scratch/6421d6e9d4e7/continuation20/storage-native-prepared/frozen-upload
```

The builder refuses non-clean or mismatched revisions, validates the source header against its Git blob and refuses an existing output directory. It generates eight UTF-8 text files under `files/`, an exact structured `UPLOAD-PAYLOAD.json` and a local SHA-256/Git-blob `UPLOAD-MANIFEST.json`. No remote action is taken.

The remote parent and base tree are pinned to the root-confirmed source-only checkpoint hosting commit `c06a6877da584a1acd3f3ed93d05d58bcd2ff6c7` / tree `47878235fc3b4b1b0ead8190bbb62110027dc71e`. The current attempt's new exact branch is `ci/lemmylevni-20-storage-roots-20261120-r3`. Repository: `temelturhandestanoglu-beep/lemm-v1-`.

The only new remote paths are `.github/workflows/lemmylevni-20-storage-roots.yml` and `ci/storage-roots-native/**`. Existing workflows and `OptiScaler`, `external`, `third_party`, `tools` and `packaging` roots are untouched; those existing roots can trigger the legacy draft-release workflow, so do not relocate this probe into them.

## Evidence and interpretation

The workflow builds a harmless minimal DLL and probe EXE using MSVC on `windows-2025`. The EXE embeds `longPathAware`; the long-path cases copy only these new test binaries to a >330-character Unicode directory and require real module query growth. All test state and junction targets stay inside one new `$RUNNER_TEMP` evidence subtree. The dedicated ephemeral runner disposes of the remaining fixture tree; no recursive cleanup follows or removes an external path.

The final workflow step always writes the full JSON/JSONL/log files to job logs as one `STORAGE_NATIVE_EVIDENCE` JSON record per file, carrying the UTF-8 content, exact byte size and SHA-256. There is no artifact upload or binary publication. Root should retrieve job logs, reconstruct exact text bytes, verify the hashes, source manifest and all 20 case results, and store the native receipt with the integrated source checkpoint.

A native pass proves only the unchanged shared helper's real Windows boundary. Host/runtime ABI integration, actual Mochi/Daniel loading, private models, physical GPU, games, final stability and whole-product long paths remain outside this probe. `AmdBridge`'s existing `Util` path query is not modified or verified here.

## Preparation checks

- Python AST, PowerShell parser and application-manifest XML parsed successfully.
- Workflow YAML scope check passed: one exact retry push branch, `contents: read`, `windows-2025`, checkout credentials not persisted, four steps and no publication step. The first step disables line-ending conversion before checkout.
- The driver and harmless DLL compile against the current exact helper with the existing Windows cross-toolchain. This is a compile-only preflight, not Windows execution. An initial Linux clang-cl invocation interpreted absolute source names as flags; the corrected `/Tp` invocation passed. The initial typed export cast was removed; the reviewed driver now only checks that the harmless export exists. It does not call it, because `ModuleQuery` already compares the actual loaded file identity. See `local-cross-compile-review-fix/compile-result.json`; older compile and review records remain historical.

Root remains responsible for independent review, exact final source freeze, remote authorization/action, execution and actual evidence review. No result in this preparation directory claims that native Windows cases have passed.

## First Windows attempt and bounded retry

Run `44833412735`, job `136623770248`, hosting commit `2e93742d909687ab13d9757d6a365591660410b9`, failed at `Pinned input differs: production/MochizukiStorageRoots.h`. Source verification was false, compilation never started and the case list was empty. The first harness did not record the actual byte count/hash or Git checkout settings, so this evidence alone does not identify the remote transformation conclusively.

The entire first payload, including the remote verification receipt, is preserved at `frozen-upload-attempt1/`. Its reviewed templates, builder and review files are preserved under `attempt1-preserved/`; `HISTORY-MANIFEST.json` binds all 24 preserved files. Root owns the unchanged `remote-run1-failed/` evidence directory.

The real Git checkout reproduction in `diagnosis/checkout-reproduction/RESULT.json` stages the exact eight original uploaded files without creating a commit. With `core.autocrlf=true`, the same header blob becomes 5,688 bytes instead of 5,543; its 145 LF line endings become CRLF and SHA-256 changes from `9e39b4c593ccb7eb47e5dec8ae5cf2e1230d7f72d3fea0b9b244caf698609829` to `316adeb09ee7f6c9b1abfd412ae0776d0c426ed6734769af765d7e3e59032c40`. The index blob remains unchanged. With `core.autocrlf=false`, all eight checked-out files match their original bytes. This demonstrates the exact failure mechanism locally; it is not a replacement for the Windows retry evidence.

The only behavior change is disabling checkout line-ending conversion on the ephemeral runner before checkout. The harness also writes separate checkout diagnostics before its unchanged strict SHA-256/length rejection. It does not normalize, rewrite, tolerate or bypass mismatched input bytes. The five named harness inputs, one exact production header, 20 cases and eight-file remote payload remain unchanged in scope. The old `PRE-RUN-REVIEW.json` approval applies to attempt 1 only; root must review the retry separately.

The exact updated PowerShell source-verification block was exercised from its source text: controlled CRLF checkout rejected with exit 17, LF byte-equal checkout accepted with exit 0, and deliberately changed LF input rejected with exit 17. Diagnostics were written before both rejections, and all six successful `verified-source-files.json` records retained exactly the keys `path`, `sha256`, `bytes`. These checks use the preserved attempt-1 header and do not execute the Windows cases.

The first verifier experiment deliberately had only a Git index and no HEAD, so it proves only the hash/byte gate and diagnostic emission. `diagnosis/verification-block-v2/RESULT.json` repeats the same three cases with a separate local fixture commit and the real `ci/storage-roots-native/**` repository topology: all committed/raw blob commands exit 0; the six LF working-tree blob identities match HEAD, while both rejected header variants differ. The first experiment is retained unchanged. No source or remote repository commit was created by this local fixture experiment.

**Final source freeze supplied by root.** The independently reviewed Windows-header macro fix is committed in `lemmylevni-storage-winheaders` as `fa558cc1ae7ff4007118d5fe14b51a8e75c8d355`, tree `97f89f9af144b39587e6c40faa4f181b43fac191`; the working tree is clean and the header SHA-256 is `cd0d7221a4ebf52908f2a7cd7b2e764be369c479bf584781d5003d93d9c719bf`. Use this identity for the retry, not the historical `6a92b2ca48c6ad5cc97d84ef79fabbbdc650e739` header. This agent has not created the new `frozen-upload/`; root will create and review the exact payload. The retry preparation changes no production source.

## Second attempt and native long-EXE launcher

Run `44835183820`, job `136629653387`, hosting commit `4f84559bbd1efadf98904b74086411961812c75f`, passed exact input verification, MSVC compilation and four native cases. PowerShell's `.NET Process.Start` then rejected the real 368-character EXE pathname before the long-EXE child ran. That result is preserved at `remote-run2-failed/`; the complete uploaded inputs/receipt are at `frozen-upload-attempt2/`, and 35 archived preparation inputs are bound by `attempt2-preserved/HISTORY-MANIFEST.json`.

The documented `CreateProcessW` MAX_PATH condition applies when `lpApplicationName` is null. The official .NET v10 source uses that null-application-name form. The third attempt therefore adds a native launcher mode to the existing probe. Only the long-EXE case uses it; the launcher supplies the actual long executable path in non-null `lpApplicationName`, quotes the command line, inherits output/error through owned handles, bounds the child wait and propagates the child exit code. The real long-path child executes the existing unchanged test body. The 20 cases, actual path length >260, callback count >=2, exact input hashes and no private host/model/GPU scope remain intact. Sources and reasoning are in `diagnosis/LONG-EXE-LAUNCH.md`.

The previous `verification-block-v2` result is historical R2 evidence. Its `source_script_sha256` identifies the R2 PowerShell script, not the full R3 script. The source-verification block and Git-diagnostic function are byte-equal between those revisions; that equality is recorded separately. New R3 PowerShell syntax and Windows-target cross-compilation are checked, but the new native process-launch path has not been executed locally or passed on Windows yet. Root must review the current input manifest and run the third attempt.
