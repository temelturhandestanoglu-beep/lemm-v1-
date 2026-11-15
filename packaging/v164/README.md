# 1.6.4 R1 full release assembly

Assemble after all changes are committed and the source tree is clean. The builder consumes six fresh builds from the same final commit, original current regression logs, the immutable delivered 1.6.3 R3 directory, and the unchanged official ANR B18 addon. It creates no placeholder release binaries or vendor downloads. Historical packaging code is unchanged.

```bash
python3 -B packaging/v164/test_builder.py
python3 -B tests/test_release_source164.py
python3 -B tests/test_nr_build_contract164.py
python3 -B packaging/v164/build.py \
  --base /workspace/scratch/ae8cdd7acb1d/diagnostic-build/delivery/Lemmylevni-1.6.3 \
  --core /path/to/final-core-build \
  --host-build /path/to/final-host-build \
  --dxgi-proxy-build /path/to/final-dxgi-build \
  --d3d9-proxy-build /path/to/final-d3d9-build \
  --opengl32-proxy-build /path/to/final-opengl32-build \
  --nr-runtime-build /path/to/final-nr-runtime-build \
  --addon /path/to/anr-fg-V.B18-addon.zip \
  --tests /path/to/final-regression/results.json \
  --out /path/to/new/Lemmylevni-1.6.4
python3 -B packaging/v164/test_install.py \
  --package /path/to/new/Lemmylevni-1.6.4 \
  --base /workspace/scratch/ae8cdd7acb1d/diagnostic-build/delivery/Lemmylevni-1.6.3 \
  --r4-core /path/to/actual/R4/OptiScaler.dll \
  --pwsh /path/to/pwsh \
  --out /path/to/new/installer-evidence
python3 -B packaging/v164/build.py source \
  --repo /workspace/scratch/ae8cdd7acb1d/work-diagnostic \
  --revision FINAL_40_CHARACTER_COMMIT \
  --out /path/to/new/Lemmylevni-1.6.4-Kaynak.zip
```

Baseline source: `184a076798dc398ac64a2497c640d6a561e6d72b`, release `R3`. ZIP SHA-256: `6d76dc45c1bd7ba4cb40330c0377c9ecfb3e3dc025034782becd8df2e11e2209`; release-manifest SHA-256: `6be532e3ccf511c88146bb5a2549c4eabc59e3f60d1350d15cdfd2536f9e8036`; critical-inventory SHA-256: `3656bc8a70d63aa0140e3a15e92120953a5aac3c292868f5fc914ecaec8bf787`. The complete baseline inventory and bytes are checked before copying. R3 metadata/documents are preserved under `Tarihsel/1.6.3`; existing older history stays intact. R3's 1.6.2 restoration story is not relabelled as this release's source identity.

Each build directory contains its binary and `build-result.json`. Core and NR runtime also require `source-manifest.json`, matching the full clean committed tree. NR is built by `packaging/h025/rebuild/build-mochizuki-cross.py`, compiles exactly six translation units, and identifies both the cross-builder and `tools/build-mochizuki-runtime.cmd` recipe hashes. It must explicitly identify its source commit, full clean build, unchanged source, equal canonical before/after snapshot hashes and full file count. Old reports, missing or incomplete snapshots, stale recipes and changed bytes are rejected. PE architecture and baseline export ABI remain enforced for all six roles. NR catalog, payload and runtime identities describe the rebuilt DLL.

The NR report distinguishes six regenerated layout-probe headers from missing-source `stage_stats` and `seq_scrub`, which use the existing hash-verified retained-header path. It records actual compiler versions/hashes. Preserve original build directories, logs, toolchain report and sidecars in delivery evidence. The package includes all six reports plus full core/NR snapshots. Model, ACO, RenoDX and shader payload assets remain unchanged. Core still requires the existing Microsoft D3DCompile SM5 compiler/runner inputs and verified Smooth bytecode in the DLL.

`REQUIRED_REGRESSIONS` preserves every v163 mandatory gate, then requires R4 report/Vulkan recovery, full-package-164-builder, source164, Turkish UI, presentation observer, model identity, NR producer identity, NR build contract, fast status, native Vulkan positive/negative-scale wrapper and SM5 Copy compilation. Required gates need exit zero, the final source revision and original hash-verified logs. The negative-scale wrapper returns zero only after verifying the expected internal rejection. Mandatory positive tests cannot be relabelled as expected failures; separate additional negative controls can retain their own expected nonzero status.

The installer matrix has 36 cases: eight fresh/upgrade routes, 18 missing/corrupt payload controls, six mixed rebuilt-binary controls and four manual R4-over-R3 routes. R4 routes install R3, replace only core with real R4 while retaining old receipts, upgrade, then require rollback to restore R4 SHA-256 `74c548f60170a9a5987f15384177aa82b73c3f42d6d83568526fbdff40a4fc14`. Repeat, rollback after repeat, reupgrade, missing-runtime repair, uninstall, INI/ANR INI and user files are also checked. The production installer and its initial-install snapshot policy are unchanged. Defaults include all four R4 cases, so `--r4-core` is required; use `--cases` for explicit subsets.

Identical rebuilt bytes yield `applicable=false`, `byte_identical_to_baseline=true`; they are not claimed as a rejection or transaction. Both packages retain all 21 B18 files, checked against the unchanged lock. Package/base/R4 bytes are compared for immutability after testing. Archive the sealed package without edits. Installer success remains separate evidence, produced after assembly. Cross-builds and software tests do not establish physical Radeon game performance.
