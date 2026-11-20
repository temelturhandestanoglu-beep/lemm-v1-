# Native checkout verification failure and bounded retry

## Observed failure

The first native Windows workflow, run `44833412735` / job `136623770248`, checked out hosting commit `2e93742d909687ab13d9757d6a365591660410b9` and rejected `production/MochizukiStorageRoots.h` before compilation. `source_hashes_verified=false`, `compile_pass=false`, and no case ran. Root independently verified the uploaded eight Git blobs and workflow bytes before the run. The old harness did not print the rejected file's actual size/hash or Git checkout settings; that prevents a conclusive remote byte-transformation diagnosis from attempt 1 alone.

The preserved payload is `frozen-upload-attempt1/`; its remote receipt is unchanged. `attempt1-preserved/HISTORY-MANIFEST.json` binds 24 archived input/review/receipt files. Root owns and retains the failed remote logs/results in `remote-run1-failed/`. No failed evidence was edited or substituted.

## Concrete reproduction

`checkout-reproduction/RESULT.json` records an actual Git index/checkout experiment using all eight exact attempt-1 files, without creating a commit. The production header's index blob remains `0c817e9c0ef3e732f2b4cc3d20c3aa867f973f10` in both cases.

| Checkout policy | Header bytes | Header SHA-256 | Exact input accepted |
|---|---:|---|---|
| `core.autocrlf=true` | 5688 | `316adeb09ee7f6c9b1abfd412ae0776d0c426ed6734769af765d7e3e59032c40` | No |
| `core.autocrlf=false` | 5543 | `9e39b4c593ccb7eb47e5dec8ae5cf2e1230d7f72d3fea0b9b244caf698609829` | Yes |

The 145-byte difference is exactly the 145 LF sequences being changed to CRLF. Disabling conversion preserves every byte of all eight original files. This is the demonstrated mechanism behind the retry's prevention, not a claim that attempt 1 recorded the same actual transformed hash.

## Change

The new retry branch is exactly `ci/lemmylevni-20-storage-roots-20261120-r2`. Its workflow sets and checks `core.autocrlf=false` in the ephemeral Windows runner's Git configuration **before** checkout. The checkout still disables persisted credentials; permissions remain `contents: read`. The eight-file source-only payload, five named harness inputs, one production header, 20 native cases and no-publication scope are unchanged.

The verifier retains its strict expected SHA-256 and byte-length condition. It neither rewrites nor normalizes source files. Before testing that unchanged condition it writes `checkout-source-diagnostics.json`, containing expected/actual hash and size, LF/CRLF counts, the committed Git blob identity, raw working-tree blob identity, applicable path attributes and effective checkout settings. Diagnostics are separate from the unchanged `{path, sha256, bytes}` successful-input schema.

## Verification of the verification path

`reproduce-verification.py` extracts the actual revised PowerShell verifier block and Git diagnostic function into `verification-block/exercise-verification.ps1`; it does not replace the hash logic. The test uses the preserved attempt-1 header and revised harness bytes in an isolated Git index.

| Controlled case | Actual exit | Diagnostic rows before exit | Result |
|---|---:|---:|---|
| CRLF checkout | 17 | 1 | Header rejected with actual/expected hash and length |
| LF checkout | 0 | 6 | All six source/harness hashes match; successful schema unchanged |
| LF checkout plus deliberate appended bytes | 17 | 1 | Changed header still rejected |

The local reproduction has an index but deliberately creates no commit, so its `HEAD:` diagnostic reports the absent HEAD. The raw working-tree hash, index EOL state, attributes and config diagnostics still execute. The real CI checkout has a hosting HEAD and will record the committed blob normally. This local exercise proves that diagnostics run before strict rejection and that the gate was not weakened. It is not a native Windows execution result.

Root requested a second experiment with the exact checkout topology. `reproduce-verification-v2.py` creates a **separate local fixture commit** in `verification-block-v2/repo`, containing the same `ci/storage-roots-native/**` paths. It changes no production or remote repository. The repeated CRLF / LF / deliberate-change cases again return **17 / 0 / 17**. Every committed-blob and raw-working-tree hash command now returns **0**; all six accepted LF inputs have equal HEAD/working-tree blob identities, and each rejected header has different identities. `verification-block-v2/RESULT.json`, per-case checkout diagnostics and `COMMANDS.json` retain that evidence. The older no-HEAD experiment remains historical and is not used to claim successful Git blob lookup.

Python AST, PowerShell parse and the four-step workflow's exact retry branch/permission/order checks pass. The C++ fixture and driver bytes are unchanged by this retry, so their prior compile-only evidence remains historical; no new Windows compilation or test pass is claimed.

## Final identity boundary

The full product build found an independent Windows-header macro interaction after the first probe upload. Root committed the independently reviewed fix in `lemmylevni-storage-winheaders` as `fa558cc1ae7ff4007118d5fe14b51a8e75c8d355`, tree `97f89f9af144b39587e6c40faa4f181b43fac191`; its header SHA-256 is `cd0d7221a4ebf52908f2a7cd7b2e764be369c479bf584781d5003d93d9c719bf`. This agent did not modify that source or its gates. No retry `frozen-upload/` was created. Root will generate it from this new clean source identity and review the exact final payload before uploading or running the retry.
