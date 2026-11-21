# Lemmylevni 2.1 exact-source native CI inputs

Production commit: `eb013cee3ed9aafc044c56f6ae94d079b497654b`.
Production tree: `14af5e7e3b209d8a16b6ae061f963ce84d26ab6b`.
Inherited renderer/CI hosting commit: `5c387b7cf2886889283a128d6db16fbd41ff0275`, tree `f2b5e5fcf235c3c2da34ee3c77c5d0fa2e0bd983`.
The product commit and CI hosting commit are separate identities. This directory contains source inputs; no new native result exists until the workflow actually runs.

The workflow branch is `ci/lemmylevni-21-warp-20261121`. It compiles the inherited rendered-R7 fixture with freshly extracted production files, runs all 86 exact-source nonblocking synchronization cases, runs the separate native pending-GPU resource-lifetime probe, then runs the inherited rendered smoke and 300-second soak. Private host/model, physical AMD GPU, actual game and screen observation remain outside this CI.

## Reproduce the extracted renderer

From the payload root, using a restored product repository containing the exact commit:

```sh
python3 -B ci/native21/prepare_game_sources.py --repo /path/to/restored-product --revision eb013cee3ed9aafc044c56f6ae94d079b497654b --fixtures ci/game-simulation --out /new/empty/game-simulation
```

This recipe is the recovered R3 generator, with its accepted production SHA updated and an explicit fixture-directory argument added. It reads production Git blobs and recalculates all five selected byte ranges. The fixture bytes come from this sealed payload. The generated 39 files, including source-manifest.json, must match `ci/game-simulation` exactly. The source pin also includes this recipe.

## Reproduce the two new probes

```sh
python3 -B /path/to/restored-product/tests/test_nonblocking_present21.py --repo /path/to/restored-product --out /new/nonblocking --emit-only
python3 -B /path/to/restored-product/tests/native_pending_gpu21/prepare.py --repo /path/to/restored-product --revision eb013cee3ed9aafc044c56f6ae94d079b497654b --out /new/pending-gpu
```

`nonblocking/manifest.json` adds the final product revision/tree/Git-blob identities to the original exporter output. The generated C++ and its 86 cases are unchanged. `recipes/` preserves the original exporter and template bytes from the final product commit. Pending-GPU's generated manifest already pins its revision, bodies and input files. Its README explains the real-event and real-COM observers and the unexercised ResetSize boundary.

## Evidence and lineage

`lineage/r7-payload-manifest.json` and `lineage/r7-source-pin.json` are historical inputs, not current acceptance records. Current seals are `ci/game-simulation-tools/payload-manifest.json` and `ci/rendered-churn/source-pin.json`. The latter covers every payload file except itself, including the workflow, generators, probes, inherited oracles and historical manifests. Regenerate it only after all other files are final.

`run_probes.py` records every native process's exit/timeout/duration/output hashes, compiled executable hash and source manifest hash. Pending-GPU verification binds the receipt to the actual manifest. PE files remain on the Windows runner. The existing transport exports bounded JSON/JSONL/log/PPM evidence; its `R7_*` framing remains unchanged for lossless recovery. Those framing labels do not identify the current product revision.

The renderer-only HTML report links the product identity to the source manifest in the actual CI hosting commit. It does not construct a remote URL for a product commit that may exist only in the reconstructed product repository. The nonblocking and pending-GPU receipts are separate evidence and are not silently included in renderer counts.

## Preserved native attempts and separate diagnosis

Run `44907668191`, job `136856601089`, hosting `94d3725f90c130d904ae3f3b64923124d9472a2f`, used product `3b0aa2c0c55ef3cf1a80ae69f2560dc9933ea4c6` and failed in the pending-GPU MSVC build because the callback enum name was misspelled. No probes, smoke or soak executed.

Run `44908858137`, job `136860145255`, hosting `117c231b84eae636baa1130dd61399be079d4956`, used product `8aea4106ee21eb35c82c2190b39242b0308ebc7a`. Source builds and 86 nonblocking cases passed. The pending-GPU process exited 1 after 391 ms in its initial storage-filter readback guard, with an empty event trace; no GPU lifetime scenarios, smoke or soak executed.

Separate diagnostic run `44909536241`, job `136862192328`, hosting `2e864737589c15c911bf53af2421d4c328457dd2`, observed that the fresh D3D12 device had an INFO deny entry which AddStorageFilterEntries preserved. ClearStorageFilter followed by the same addition produced only the requested CORRUPTION/ERROR allow entries. That standalone observation is not a product or GPU-lifetime acceptance run.

The current final product commit adds ClearStorageFilter immediately before the probe's AddStorageFilterEntries call and preserves its strict readback guard and verifier. Both failed payloads and raw logs remain separate historical records. The next run must produce its own evidence. The inherited renderer base remains R7 `5c387b7cf2886889283a128d6db16fbd41ff0275`; the next CI commit's parent/push lease is `117c231b84eae636baa1130dd61399be079d4956`.
