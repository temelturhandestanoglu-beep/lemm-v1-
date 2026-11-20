# Root handoff: Windows storage helper probe

## Local draft ready; not executed on Windows

The templates are complete and bind to the production API added by the storage-root implementation owner:

- `mochi::storage::ModuleFileName(Query&&)` receives a real `GetModuleFileNameW` callback.
- `ParentDirectory(const std::wstring&)`, `Normalize(fs::path)` and the actual resolver/binding functions are compiled unchanged.
- The 20 cases are declared in `template/ci/storage-roots-native/run-native.ps1`. Cases use real Windows files and NTFS junctions, not replacement filesystem stubs.

At preparation time the active, uncommitted header SHA-256 was `9e39b4c593ccb7eb47e5dec8ae5cf2e1230d7f72d3fea0b9b244caf698609829`. This is not a final integrated source identity. Do not upload a stale header copy from a local compile directory.

## Freeze and payload generation

After the integrated production source is committed and clean, run:

```sh
python3 continuation20/storage-native-prepared/build-payload.py \
  --repo /workspace/scratch/6421d6e9d4e7/lemmylevni-storage-roots \
  --revision <exact-integrated-commit> \
  --tree <exact-integrated-tree> \
  --out /workspace/scratch/6421d6e9d4e7/continuation20/storage-native-prepared/frozen-upload
```

The builder refuses non-clean or mismatched revisions, validates the source header against its Git blob and refuses an existing output directory. It generates eight UTF-8 text files under `files/`, an exact structured `UPLOAD-PAYLOAD.json` and a local SHA-256/Git-blob `UPLOAD-MANIFEST.json`. No remote action is taken.

The remote parent and base tree are pinned to the root-confirmed source-only checkpoint hosting commit `c06a6877da584a1acd3f3ed93d05d58bcd2ff6c7` / tree `47878235fc3b4b1b0ead8190bbb62110027dc71e`. The new exact branch is `ci/lemmylevni-20-storage-roots-20261120`. Repository: `temelturhandestanoglu-beep/lemm-v1-`.

The only new remote paths are `.github/workflows/lemmylevni-20-storage-roots.yml` and `ci/storage-roots-native/**`. Existing workflows and `OptiScaler`, `external`, `third_party`, `tools` and `packaging` roots are untouched; those existing roots can trigger the legacy draft-release workflow, so do not relocate this probe into them.

## Evidence and interpretation

The workflow builds a harmless minimal DLL and probe EXE using MSVC on `windows-2025`. The EXE embeds `longPathAware`; the long-path cases copy only these new test binaries to a >330-character Unicode directory and require real module query growth. All test state and junction targets stay inside one new `$RUNNER_TEMP` evidence subtree. The dedicated ephemeral runner disposes of the remaining fixture tree; no recursive cleanup follows or removes an external path.

The final workflow step always writes the full JSON/JSONL/log files to job logs as one `STORAGE_NATIVE_EVIDENCE` JSON record per file, carrying the UTF-8 content, exact byte size and SHA-256. There is no artifact upload or binary publication. Root should retrieve job logs, reconstruct exact text bytes, verify the hashes, source manifest and all 20 case results, and store the native receipt with the integrated source checkpoint.

A native pass proves only the unchanged shared helper's real Windows boundary. Host/runtime ABI integration, actual Mochi/Daniel loading, private models, physical GPU, games, final stability and whole-product long paths remain outside this probe. `AmdBridge`'s existing `Util` path query is not modified or verified here.

## Preparation checks

- Python AST, PowerShell parser and application-manifest XML parsed successfully.
- Workflow YAML scope check passed: one exact push branch, `contents: read`, `windows-2025`, checkout credentials not persisted, three steps and no publication step.
- The driver and harmless DLL compile against the current exact helper with the existing Windows cross-toolchain. This is a compile-only preflight, not Windows execution. An initial Linux clang-cl invocation interpreted absolute source names as flags; the corrected `/Tp` invocation passed. The initial typed export cast was removed; the reviewed driver now only checks that the harmless export exists. It does not call it, because `ModuleQuery` already compares the actual loaded file identity. See `local-cross-compile-review-fix/compile-result.json`; older compile and review records remain historical.

Root remains responsible for independent review, exact final source freeze, remote authorization/action, execution and actual evidence review. No result in this preparation directory claims that native Windows cases have passed.
