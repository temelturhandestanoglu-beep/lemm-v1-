# Exact FPS-fix build verification

This control payload builds the full OptiScaler Windows target from product commit
`bdcdbb83815aac0e4651bdc50376f8bd8c9b1306`. It creates no release, tag, installer,
installation, or new product package. The uploaded artifact contains JSON and
logs only; the DLL stays on the disposable runner and is represented by its
build report and hash. No Windows-native product execution, GPU/game execution,
image-quality result, or FPS gain is claimed.

## Branch isolation

The root agent must create the isolated branch
`work/fps-priority-20261123-verify` from checkpoint
`a79971b5e654a4d610a8d8d543d9df48003cfd86` with **only
`.github/workflows/fps-verify-20261123.yml` in that branch's workflow directory**.
The checkpoint/default/original branches remain unchanged. The final source
restored inside the runner still contains its authentic historical workflows.
This isolation prevents the old release-producing push workflows from running,
including ambiguity in GitHub's first-new-branch path comparison. No old workflow
is copied into this payload. Root inspected the default branch: it has no
`workflow_run`, create-event, or release-event listener.

The sole workflow has one push branch and two own-path filters, no manual or
workflow-run trigger, `contents: read`, pinned checkout/upload actions, and no
release/installer/publishing command. The known old OptiScaler workflow both
uses outdated build arguments and creates a draft release on success; it is not
used or called.

## Source reconstruction

1. Checkout the immutable remote checkpoint separately.
2. Reuse only 7,057 files whose remote Git blob IDs and executable modes exactly
   equal the 2.3.1 baseline. Verify their byte lengths, SHA-256 and Git blob IDs.
3. Supply the other 1,719 baseline files in `baseline-overlay.tar.gz` (6,492,721
   bytes, 29,302,444 bytes before compression). Reject links, unexpected/missing
   members, traversal, duplicate members, wrong sizes or executable modes.
4. Stage the entire 8,776-file baseline and require tree
   `c26ee73dcf67b2d20de9356eb320fff51bc490fc`. Import the authentic 257-byte
   baseline commit object, require commit `53b9e562554b82da8e551e7a71b0ae05b99b976a`,
   and explicitly mark that commit as a shallow boundary. No ancestor history is
   invented, and no synthetic source revision is used.
5. Verify and fetch the 36,859-byte three-commit product bundle. Require final
   tree `f8c333f1101d288612ab820e1f849300873e4004`, exact product HEAD, all 8,789
   final file identities, clean status, and `git fsck --full --strict`.

`manifest.json` pins every binary/manifest input. The full baseline is reconstructed,
including unchanged vendor inputs; this does not guess a subset of transitive
build dependencies. Nothing is extracted over the historical checkpoint or the
verification controls.

## Build and tool dependencies

The current, unchanged `packaging/h025/rebuild/build-optiscaler-cross.py` runs a
clean complete `Release|x64` compile and link on Ubuntu 24.04 using pinned
LLVM20/clang-cl/lld and xwin Microsoft CRT/SDK input manifests from the exact source.
Two compile workers bound memory use. The workflow requires 8 GiB available space
after checkout; this is a conservative admission limit, not a measured peak.
The reconstructed source has roughly 489 MB of file content, plus Git objects;
the separate historical checkpoint, compiler downloads/extractions and object
files require additional space. No package/model/runtime/host/proxy build is run.

The older workflow omitted two now-required inputs; this payload preserves them:

- Wibo 1.2.0 x86_64: official decompals GitHub release, exact SHA-256
  `13f86a2d618f0dbe67179d349625345eabf9b46450295cb4c904e49f6aff85af`.
- Microsoft official NuGet `Microsoft.WindowsDesktop.App.Runtime.win-x86` 8.0.29:
  34,142,615-byte archive SHA-256
  `3c1fa1984c0e8f3f8fb89f71d3008b12695cb7900566c632278aff9ef1cb32b8`.
  Only `runtimes/win-x86/native/D3DCompiler_47_cor3.dll` is read. Its 4,147,544 bytes
  have SHA-256 `0ae6e52072857c3acfde53b98f56c3c6d9bd0e7b09f247ae7f40bfd451593c4c`,
  identical to both committed production shader manifests. The actual official
  package and member were downloaded and checked locally during CI preparation.
  The .NET runtime is neither installed nor executed.
- Build the existing x86 no-CRT compiler host from the exact source and pinned
  toolchain; require its production SHA-256
  `a38afd5c812ed28c40e177e3855fc7f925ad88a97c166792213cf0722167094e`.
  Both Smooth and Match source/bytecode/compiler checks remain mandatory in the
  full build, including verified embedded bytes in the linked DLL.

Official public version URLs are recorded, never authenticated redirect URLs.
The evidence collector removes `resolved_url` fields from tool-bootstrap receipts
and uploads no binary, source archive, installer or secret. There are no giant
192 MB history or 476 MB source ZIP inputs in this payload. The largest new
repository blob is the 6.49 MB overlay; structured GitHub upload may read it in
bounded base64 chunks without printing the bytes.

## Local preparation evidence and remaining gate

The real local reconstruction passed all baseline/final byte, Git tree, commit,
mode, clean-status and shallow-history checks. Its reused-file input was the
local exact baseline, whose selected files were independently matched to the
immutable remote Git blob inventory. Six targeted restore boundary tests reject
traversal, links, extra members, mode changes, corrupt reused bytes and symlinks.
This local reconstruction did not claim to have fetched the checkpoint's Git
objects or run a Windows-target build.

The pending CI run must still demonstrate successful toolchain restoration,
exact compiler-host reproduction, all existing shader checks, the clean full
compile/link, and an unchanged source after build. If a pin fails, stop and
inspect its receipt; do not substitute a compiler, disable a check, or infer FPS
improvement. Root owns payload review, isolated branch creation and any eventual
workflow trigger. No trigger was performed by the preparer.
