# Private recovery build controls

These are the private recovery workflow controls and its local receiving client.
Each immutable source specification and run receipt identifies its own attempt;
the final delivery receipt records whether a complete package was produced.

## Reviewed boundaries

- Repository: `temelturhandestanoglu-beep/lemm-v1-`; the push event must identify it as private.
- Input branch: `work/v2381-recovery-20261125`; job: `product-build`.
- Runner: Ubuntu 24.04. The only job needs `contents: write` for the existing private Git chunk transfer pattern. Checkout does not persist credentials. Build, tests and download subprocesses receive no credential environment variables. `GITHUB_TOKEN` is passed only to the private output transfer step.
- The deployed control tree contains one explicitly scoped workflow and `development/recovery-v2381/**`. Do not inherit historical workflows into its tree.
- Outputs create fresh run-specific branches. They never update, delete, force-push or publish a release.

## Source restoration

The known successful FPS workflow (run 45158762972) restores the authentic shallow 2.3.1 baseline and its exact FPS delta. This control reuses its pinned inputs and adds the existing source checkpoints:

| Input | Carrier commit | Product commit |
| --- | --- | --- |
| Original source checkpoint | `a79971b5e654a4d610a8d8d543d9df48003cfd86` | authentic 2.3.1 baseline `53b9e562554b82da8e551e7a71b0ae05b99b976a` |
| FPS restore inputs | `d1e92e277a69722e67c3a6d6f1be4d0256078ce6` | `bdcdbb83815aac0e4651bdc50376f8bd8c9b1306` |
| 2.3.7 checkpoint | included under `68cb4fdde722944b765e97f220c0ce773e754125` | `b5159982b03b3ae060efac51284dace26d69400f` |
| 2.3.7 settings checkpoint | same pinned carrier | `fabf2633a28f2a3a88f929a0bf61e06428fe5a73` |
| 2.3.8 integrated checkpoint | same pinned carrier | `db4365a4acaaeae8f4da425e7565c6e4b5c79420` |
| New integrated product | root-provided small bundle | frozen clean 2.3.8.1 commit, recorded in `source.json` |

Every transition checks the immutable manifest Git blob, each encoded/decoded fragment, full bundle, source tree, all tracked file bytes and executable modes. The sole permitted shallow boundary is the authentic 2.3.1 baseline. This does not claim complete CI history; the root's local product repository retains full history.

`local-chain-verification/receipt.json` records a real local FPS→2.3.7→settings→2.3.8 replay. It ended at the exact 9,015-file tree `77105c037b1635d4f6e1ef963a0e5aceb314b754`, 491,025,760 content bytes, canonical manifest `ef3273b587d2314af21d0119411055e45477979df43282bf8d7573bc3e5d8081`.

## Toolchain and checks

The product's frozen `packaging/toolchain/locks` pins LLVM/Clang/LLD 20.1.2, DXC 1.9.2609, xwin 0.10.0, PowerShell 7.4.6 and the Microsoft 17.14.44 package manifest. `bootstrap-sm5.py` retains the proven Wibo 1.2.0 and Microsoft SM5 compiler pins. `bootstrap_tools.py` adds the existing official glslang 16.5.0 archive and executable hashes. PyYAML 6.0.2 comes from its immutable official source commit `41309b0bcb4559edb1d691d47199035ef539d785`; it uses the pure-Python implementation and needs no pip download.

Failed Git commands preserve their complete diagnostic output in the phase log after credential/URL redaction. Immediately before the unchanged strict full-object integrity gate, the restore phase records Git version, source identity, shallow boundary, object counts and local refs. The first CI attempt failed at that gate; both an independent shallow clone and a manual loose-object baseline replay subsequently passed the exact chain locally. The first attempt therefore remains a failed restore, with its verified diagnostic archive retained; no source or integrity check was bypassed.

The frozen product script builds core, NR, DX9 host, three x86 proxies and the Daniel carrier, while executing every current CPU workflow run group. Control validation requires all seven receipts to identify the same frozen source, the exact PE architectures, clean core/NR/carrier builds, three core shader gates and the complete CPU workflow hash/count. Actual installer source scripts are also parsed by PowerShell.

The final installer matrix is a later operation against the assembled package. Physical GPU execution and game performance are not claimed by this workflow. Failed stages retain complete text logs, elapsed time and source identity. A controlled timeout terminates the entire subprocess group.

## Freeze and stage, locally

After root has integrated and committed the final clean source:

```bash
python -B /workspace/scratch/adbe52c8912d/recovery/build-control/prepare.py \
  --source-repo /workspace/scratch/adbe52c8912d/work-v2381 \
  --out /workspace/scratch/adbe52c8912d/recovery/build-control/stage-final \
  --build-script packaging/v2381/build-product.sh
```

Review `prepare-receipt.json`, the staged workflow, helpers, `source.json`, and exact explicit file inventory. `target-after-v238.bundle` at the staging root is a local convenience and is deliberately excluded from upload; its verified base64 fragments are the deployed input.

## Isolated trigger procedure

Only after root's review, use the connected GitHub tools to create a tree containing exactly the staged inventory. Create its commit with the existing carrier `68cb4fdde722944b765e97f220c0ce773e754125` as parent, then create the new isolated input branch at that commit. The committed workflow is scoped to push on that exact branch. Verify the resulting Actions run's head SHA and job before using any result. Do not move a default branch or reuse a mutable source ref.

## Recovering output

The transfer follows the successful private chunk probe run 45172248283 and avoids Actions artifact storage quota.

1. A tiny `summary.json` is created first under `build/v2381-recovery-status-RUN-ATTEMPT`. It remains accessible if binary transfer later fails.
2. `build/v2381-recovery-RUN-ATTEMPT` contains the output manifest, summary and 192 KiB raw chunks. The reconstructed `build-output.tar.gz` is bounded to 64 MiB. It contains only the seven exact receipt-bound native outputs, full collected text logs/receipts, source specification and an evidence inventory. Unrelated binaries and source fixtures are excluded.
3. Run `45616615155`, attempt `1`, returned the pinned PowerShell archive through `build/v2381-pwsh-0-RUN-ATTEMPT` and `build/v2381-pwsh-1-RUN-ATTEMPT`. The two original slices were received against their independent job receipts, concatenated in order and verified at **71,645,796 bytes**, SHA-256 **`6f6015203c47806c5cc444c19d8ed019695e610fbd948154264bf9ca8e157561`**. Subsequent control runs omit this duplicate tool transfer and reuse that exact pinned runtime locally; their build outputs still require their own source/run receipts. Tool bootstrap and installer-source parsing continue in every CI run. `tools_transport.py` is retained for recovery when the already-received bytes are unavailable.

Read `manifest.json` and every `payload/NNNN.bin` through the connected private GitHub file tool (`encoding: base64` for chunks). `transfer.recover` checks repository, branch, control/source SHA, run/attempt/job, every chunk's position/size/SHA-256/Git blob and the independent archive hash before writing any recovered bytes. Archive expectations and output commits are printed as `LEMMYLEVNI_PRIVATE_BUILD` / `LEMMYLEVNI_PRIVATE_PWSH` receipts in the job log. Never accept a partial transfer as a completed build.

All GitHub writes are serial and start at least one second apart. A rate-limit response honors both `Retry-After` and a primary `X-RateLimit-Reset` when present, using the longer delay. Without headers, secondary-limit retries wait 60, 120 and 240 seconds. A requested wait beyond 600 seconds stops the transfer. Ref creation is never retried after any error; an ambiguous result cannot move or overwrite an existing ref.

### Local receiving client

`mcp_fetch_outputs.js`, `materialize_outputs.py` and `local-tests/` are **local only**. They are deliberately outside `prepare.py`'s deployed helper inventory and `tests/` directory. The deployed controls have 19 passing unit tests; the local receiver has separate tests for byte preservation, incorrect scope/blob/hash rejection, archive traversal/link rejection, PowerShell slice ordering and full-size PTY delivery.

After independently identifying the completed run, execute this through `functions.exec`, substituting only root's observed run and commit identities:

```javascript
store("lemmylevni_output_fetch", {
  run_id: "RUN_ID", run_attempt: "1", job_id: JOB_ID,
  revision: "CONTROL_COMMIT_SHA", product_revision: "PRODUCT_COMMIT_SHA"
});
const script = await tools.exec_command({
  cmd: "cat /workspace/scratch/adbe52c8912d/recovery/build-control/mcp_fetch_outputs.js",
  max_output_tokens: 12000
});
await eval(script.output);
```

The client reads job metadata/log receipts and the frozen source specification independently, then reads every output at its immutable commit. It does not follow output branch tips. Up to three independent file reads run in parallel, while local receiver writes stay serial. Existing exact chunks can be reused after interruption. Only selected job metadata/receipts are saved; raw job logs, credentials and redirect URLs are not written.

After reception completes:

```bash
python -B /workspace/scratch/adbe52c8912d/recovery/build-control/materialize_outputs.py materialize \
  --root /workspace/scratch/adbe52c8912d/recovery/build-control/recovered-runs/run-RUN_ID-1 \
  --source-repo /workspace/scratch/adbe52c8912d/work-v2381

python -B /workspace/scratch/adbe52c8912d/recovery/build-control/materialize_outputs.py extract-pwsh \
  --root /workspace/scratch/adbe52c8912d/recovery/build-control/recovered-runs/run-RUN_ID-1
```

`materialization-receipt.json` states `build_ready` and `powershell_ready` separately. A failed build still retains its validated archive and full collected evidence; it does not produce an accepted package build tree. A passed build maps `evidence/build/*` and `binaries/*` into the original `build/` layout byte-for-byte, then reapplies the existing seven-role/CPU gates. The local source must exactly match the frozen source identity. Receipt JSON is never reserialized in this mapping.

The verified PowerShell archive is joined in original slice order and checked against its independent fixed pin before extraction with Python's data filter. The original tar stores `pwsh` with mode 0664; the extractor gives only that verified local executable mode 0755 while preserving its bytes. The retained executable is at `recovered-runs/run-45616615155-1/pwsh/pwsh`, SHA-256 `827b5d8ed210a85bf06214e500a955f5ad72bd0afd90127de727eb7d5d70187e`; it reports `PowerShell 7.4.6`. Use this cached runtime and the later accepted run's `build/` directory as separate inputs to the committed `packaging/v2381/package-product.sh`. A later run's `powershell_ready: false` means that run did not transfer the tool again; it does not invalidate this earlier independently pinned tool. Installer matrix/lifecycle execution remains a separate package step.

## Host inspection input

`host-extraction/neuralhub_host.dll` was recovered locally without running the Windows installer or host. Its 15,724,544 bytes match SHA-256 `2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89`. The exact manager and upstream wimlib source/inspection adapter are retained alongside its receipt. These local vendor inspection files are not in the deployed control inventory.
