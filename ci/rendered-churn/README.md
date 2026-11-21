# Lemmylevni 2.1 rendered lifecycle validation

This bounded Windows D3D12/WARP run inherits rendered-R7's scenario and deterministic NGX backend. Product inputs are freshly generated from `8aea4106ee21eb35c82c2190b39242b0308ebc7a`, tree `f24d7558254d22d5cd42b5d397fbf3e179b2e543`. The inherited hosting commit is `5c387b7cf2886889283a128d6db16fbd41ff0275`. Current exact inputs are sealed by `source-pin.json`; historical R7 pins are retained under `ci/native21/lineage`.

The private Daniel host/model is not loaded. This is not a full product build, game benchmark, physical display test or release. The CI hosting repository is not the complete reconstructed product source tree.

## Rendered scenario and separate probes

`churn.cpp` includes the inherited renderer. Source images and deterministic test-generated images pass through the newly pinned production integration/Present bodies and actual D3D12 resources, GPU copy/readback and native DXGI Present. The renderer drains every image before subsequent lifecycle operations. It therefore does not establish pending-GPU retirement safety by itself.

Two independent chains run 2x–6x groups. A resizes on even cycles and B on every third cycle. Every fourth cycle A is completely destroyed, B produces another 4x group with the same queue/list/feature identities, and A is recreated with a new instance epoch. The smoke has exactly 12 cycles and ten full PPM captures. The soak requires both 300 seconds between completed cycles and 300 seconds of verified group work after the first cycle. Child caps remain 180/420 seconds.

Separate `ci/native21` executables cover 86 native synchronization cases and actual pending main/post GPU fences with real resource leases and controlled real-event early wake. Their receipts remain separate from renderer frame counts. No private vendor shutdown contract is inferred from the deterministic backend's no-op shutdown.

## Diagnostics

Both serious-error storage filters are read back. D3D12 debug layer, info queue and unfiltered live callback are mandatory. All chains are destroyed before the D3D12 audit. A separate DXGI observer outlives the device and takes another snapshot. Each observation requires zero serious errors and zero discarded messages. The D3D12 callback ends before the device's final release. Post-device DXGI records cover only messages still visible then; they do not reconstruct a destroyed producer's earlier history or prove error-free final device release. Counter decreases remain recorded and accepted only according to this limited observation scope.

## Run and recover

The workflow `.github/workflows/lemmylevni-21-warp.yml` runs only on its isolated 2.1 branch. It checks input seals/oracles, builds with MSVC, executes separate probes, smoke and soak, and always attempts evidence export. Source and binary identities, toolchain commands, raw traces, process receipts and captures are retained. PE files stay on the runner. Existing `R7_*` text-transport and trace labels are retained as a schema lineage, not as a claim that old results belong to this new commit.

```sh
python3 -B ci/rendered-churn/restore_evidence.py --log job.log --out restored
python3 -B ci/rendered-churn/verify.py --events restored/smoke/smoke.jsonl --mode smoke --record smoke-rechecked.json
python3 -B ci/rendered-churn/verify.py --events restored/soak/soak.jsonl --mode soak --record soak-rechecked.json
python3 -B ci/rendered-churn/build_report.py --evidence restored --out report.html
```

Use new/empty output paths. The HTML is a renderer-only report using actual trace counts and full buffer captures. Synthetic oracle fixtures never establish native evidence. Its product source link resolves to the exact source manifest in the actual workflow hosting commit, not to an assumed remote product commit.

See `ci/native21/README.md` for exact regeneration and probe commands.
