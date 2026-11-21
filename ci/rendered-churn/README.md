# R7: rendered production-path lifecycle churn

This is a bounded Windows D3D12/WARP test. It combines the pinned R4 renderer with repeated full C++ chain destruction and reopening. The production provider, interop, Present bodies, original R4 files, and R6 files are unchanged. The private Daniel host/model is not loaded. This is not a product build, game benchmark, physical display test, or release.

## Lineage

- Production: `0682aaf702b94386e37fbe94720b37cd69c7f7ad`, tree `f644d8640f68550d35feaeda20dc6502c3995261`.
- CI parent: `1d3ea49c8588c1997c3ec8bcc8fd843b7113b748` (R6).
- `source-pin.json` seals the exact input bytes used by this test. The original R4 payload and production manifests are checked separately.
- The CI repository tree is a hosting tree. It must not be described as the complete reconstructed production source tree.

## What runs

`churn.cpp` includes the unchanged R4 driver and gives it a separate entry point. Source images and deterministic NGX test images pass through the production integration bodies and actual D3D12 resources, GPU copy/readback, native DXGI Present and post-Present queue drains. The R7 group loop takes exact work intervals around the same R4 image operations.

Two independent chains run 2x–6x groups. A resizes on even cycles; B on every third cycle. On every fourth cycle A's unique_ptr is destroyed completely before B generates another 4x group; A is then recreated. B's queue, command list and feature retain their identities. Recreated COM addresses may be reused after destruction; an epoch distinguishes each A instance.

The smoke has exactly 12 cycles and ten complete PPM captures. The soak runs until it has both 300 seconds between completed cycles and 300 seconds of verified group work after the first cycle. Lifecycle costs and idle time do not contribute to the work threshold. The child limits are 180 seconds for smoke and 420 seconds for soak. The whole workflow is capped at 20 minutes.

Both serious-error storage filters are read back. D3D12 debug layer, info queue and an unfiltered live callback are mandatory. All chain objects are destroyed before the D3D12 audit. A separate DXGI observer outlives the device scope and performs a second snapshot. Zero serious errors and zero discarded messages are required in each observation. The D3D12 callback ends before the device's final release. The post-device DXGI snapshot covers only messages still visible then; it does not prove retention of a destroyed producer's history or error-free final device destruction. A real smoke showed the DXGI denied count decrease from709 to0 across that boundary, without a ClearStoredMessages call in the test. The oracle records such decreases and does not assume cross-device monotonicity. The zero-loss chain-lifetime acceptance is evaluated before releasing Device.

## Run and recover

The workflow `.github/workflows/lemmylevni-rendered-churn-r7.yml` runs only on its isolated R7 branch. Its PowerShell runner builds the fixture locally, writes process receipts and checks the raw trace with the semantic oracle. PE files stay on the runner. Source identity, compiler commands/logs, raw traces, captures and receipts are exported as bounded gzip/base64 text records with byte counts and SHA-256.

After downloading the complete decoded job log:

```bash
python3 -B ci/rendered-churn/restore_evidence.py --log job.log --out restored
python3 -B ci/rendered-churn/verify.py --events restored/smoke/smoke.jsonl --mode smoke --record smoke-rechecked.json
python3 -B ci/rendered-churn/verify.py --events restored/soak/soak.jsonl --mode soak --record soak-rechecked.json
python3 -B ci/rendered-churn/build_report.py --evidence restored --out report.html
```

Use a new or empty restore directory and new verification output paths. The HTML report is self-contained and shows actual buffer captures and trace-derived measurements. Creating a report from synthetic unit fixtures does not make them native evidence.

## Local checks

```bash
python3 -B ci/game-simulation-tools/check_payload.py --root ci/game-simulation --manifest ci/game-simulation-tools/payload-manifest.json
python3 -B ci/game-simulation/test_oracle.py
python3 -B ci/lifecycle-churn/verify.py --self-test
python3 -B ci/rendered-churn/test_oracle.py
python3 -B ci/rendered-churn/test_evidence.py
```

The R7 oracle predicts the exact schedule and checks every packet, source-frame/generation mapping, buffer rotation, Present, fence, full capture pixel, instance lifecycle, time interval and diagnostic record. Its independent fixtures and deliberate corruptions test the checker; they are never included in the native result counts.
