# Lemmylevni R12 — Two-source temporal GPU WARP evidence (test-only)
 
21 Kasım 2026. This is a strictly isolated native Windows Server 2025 / D3D12 WARP test of a **synthetic** temporal midpoint between two independent RGBA8 GPU SRV input textures, rendered by a compute shader into a real DXGI current swapchain backbuffer and checked pixel-for-pixel **before** native Present. It is **not** real NeuralHub/Daniel MFG or neural interpolation, not physical-screen proof, not an AMD RX 9070 XT test, and not a game benchmark.

## What changed after R11

The R11 procedural compute shader generated single frames. R12 uploads separate prior (tick-1) and future (tick+1) synthetic frame data into two DEFAULT GPU textures, exposes them as t0 and t1 SRVs, and uses D3D12 compute to produce their half-blend. Pixel inputs are masked even to avoid rounding ambiguity. The independent CPU oracle compares the full RGBA backbuffer with the exact midpoint; separate true native negative tests deliberately feed a stale second source and corrupt one pixel.

## Native Windows proof

- Test-only head: `69e117d22310dce6ff3b77c713a675626f3ef449`; CI PR merge source identity: `fca36adb4b167c5b7d20d93bff59baca19ae8a1c`
- [Windows run 44952052226, job 136991919511](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44952052226): `completed/success`; native test smoke, 300 second soak and evidence exporter completed. Optional Actions artifact upload failed due quota; no ZIP artifact is claimed.
- Native C++ source SHA-256: `8ff7fd56fc493304d52669c88c342f62728d449e7a0fdf01732be227cfa6ab55`
- MSVC native EXE SHA-256: `8f0f57f132647e07540c333b926d9d2e2f7a01206781eb19109d6d7f7a1a0b4b`
- Smoke: 460ms, 30 GPU dispatch and native Presents, 2,054,592 pixels, 16 resizes, 3 B continuations, 320 events, exit 0.
- Soak: 300.015 seconds, 11,424 cycles, 28,560 source-pair compute/Present/full-backbuffer checks, 1,955,971,584 RGBA pixels, 15,232 resizes, 2,856 B-after-A retire continuations, 298,934 genuine JSONL events, exit 0.
- Stale second source and corrupted output each yielded the expected native exit 17 and `TEMPORAL_FRAME_MISMATCH`.
- Stored/live/discarded serious DXGI/D3D12 counts all 0 in the WARP fixture; hardware FPS/latency cannot be inferred.

## Lossless audit and replay

This checkpoint extends the frozen R11 checkpoint without modifying earlier evidence.

- Exact `sources/` snapshot: 11 original Git blob-identical native/CI/oracle dependencies, hashes in `VALIDATION.json`.
- Original GitHub Windows job.log is split on intact lines in `job-log/part-001.txt` through `part-014.txt` (not retyped or filtered): **2,736,773 UTF-8 bytes**, SHA-256 `3fa9d06d6800659874aab06172e5d9fc963821c4c7bffc43cc30de036138fef1`.
- The exporter embedded 17 genuine native files / **43,945,766 uncompressed bytes** with original SHA256, gzip SHA256, byte counts and Base64 chunks into this same log. The optional artifact ZIP was unavailable due quota. No source secret, model file, private host or PE binary is archived.
- Full strict offline recheck: `python3 -B checkpoints/2026-11-21-temporal-r12/replay_ci_log.py`. This command verifies frozen Git blob identity, every log part, whole SHA256, original compression/chunk receipts, source-pinned Python oracle and genuine events, the two native exit 17 tests and Windows `build.json` CI identities. It does **not** rerun Windows.

Independent [Ubuntu replay run 44952918825](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44952918825), job `136994585235`, **completed/success**: reconstructed all 2,736,773 log bytes, 17 files / 43,945,766 bytes, 320 smoke and 298,934 soak original events, passed full inherited and R12 temporal source-pair oracle, rejected 12/12 new mutations, and checked every original Windows SHA / exit receipt. This is independent *offline replay*, not a second Windows/GPU test.

## Acceptance boundary

Production `0682aaf702b94386e37fbe94720b37cd69c7f7ad`, the separate 2.2.0 candidate.1 product, NR/ANR B20/XeMFG/FG/F5, installer and private unchanged NeuralHub 0.10 model assets were not modified. Real Windows 11 / RX 9070 XT + original Daniel host/model Evaluate + physical display of generated frames + actual games + FPS/latency/ghosting still require device tests. No final or product ZIP/release.
