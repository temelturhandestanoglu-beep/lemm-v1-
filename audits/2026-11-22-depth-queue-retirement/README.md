# Candidate.4 DX12 scene-depth cross-queue retirement: controlled negative audit

**Date:** 2026-11-22. **Status: OPEN / not fixed.** This isolated checkpoint contains a reproduction of a source-level synchronization precondition gap, **not** proof of a real-game crash or a Windows 11/RX 9070 XT regression. The audited product files, NeuralHub host/model, private assets and installer are unchanged.

**Production source:** candidate.4 commit `ed158614d479f67b24c8f9bcde73ad9cef3f46fd`, tree `d454aec155ef1e200e99d6bb75afc8e90ce25bb0`, restored from the independently archived 476,096,529-byte full source ZIP and verified with `git fsck --full --strict` (exit 0). Source `OptiScaler/dlssnr/amd/Dx12SceneDepth.h` SHA256 `85b174e26dda6530c8ead6a7dfa8c31c0c7bd257ea2a3993352aa884c684de2d`; extracted byte-for-byte `Tracker::Retire` method SHA256 `3e2b3dad35159d339865ab969657dc32f180d3759a39db07faea3bd1f8a34275`. Test fixture `queue-switch-retirement-repro.cpp` SHA256 `836799fd85aecd570cda4ce1a9909a06c39b81b946da511edb079faa1c1b2b04`.

## Source finding (conditional)

1. `Tracker::graveyard` stores a **frame number and IUnknown pointer**; after three frames `Retire(q, ...) ` signals `q->Signal(fence.Get(), ++fenceValue)` on the queue supplied **at retirement**, not necessarily the queue where the resource was used.
2. `PresentLocked` detects `q != queue`, drops old resource references and calls `Retire(q, drop)` with the **new** queue. `Setup(q)` returns early on the same D3D12 device.
3. `GpuRetirement::Batch::Schedule` releases an object on completion of that provided fence. A finished queue B does **not** guarantee prior GPU reads on an independent queue A have completed **unless an explicit inter-queue synchronization dependency exists**. Holding three CPU frames is not a GPU completion proof.

See official Microsoft D3D12 queue synchronization guidance: https://learn.microsoft.com/en-us/windows/win32/direct3d12/user-mode-heap-synchronization and https://learn.microsoft.com/en-us/windows/win32/api/d3d12/nf-d3d12-id3d12commandqueue-wait .

## Independent controlled proof (Linux only)

The C++ file includes the **literal, unchanged production `Retire` body** and small fakes for command queues/fences/COM objects. Its immediate-release fake batch deliberately models the eventual deferred release once that fence completes, **not** the production scheduler.

Compile and run:

```sh
clang++ -std=c++20 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-omit-frame-pointer queue-switch-retirement-repro.cpp -o retirement-test
ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 ./retirement-test
```

Both commands returned exit **0**, no ASan/UBSan error. Exact runtime output:

```json
{"same_queue_incomplete_control_passed":true,"old_work_complete":false,"old_resource_released":true,"released_before_switch":false,"old_queue_signal_count":0,"new_queue_signal_count":1}
```

This shows an **ordering defect** under a specific artificial schedule: A remains pending, B finishes, retirement on B triggers release of A's object. Here, exit 0 means the **negative case was reproduced**, *not* that the original product passed a GPU/game acceptance test.

The previous candidate.4 27/27 CPU and installer cases still apply only to their stated scope. Its `tests/test_depth_perf24.py` native source fixture replaces production `Retire` with an empty method; therefore those passed tests do **not** cover this exact resource release ordering.

## Engineering acceptance still needed

Retain which command queue originally used each resource and retire it only after a fence **queued on that same queue after final use**, or establish an explicit cross-queue `Wait` on the original fence before releasing. If waiting/signaling fails, leak/retain rather than release without proof. Prove a native Windows D3D12 negative with queue A outstanding / B finished and a positive A-finished counterpart, plus fence failure and shutdown. Check real Windows 11 / RX 9070 XT / unmodified private Daniel host+model / real game / displayed synthetic frames as **separate**, still-open physical acceptance gates.

**Isolation:** The private audit branch starts from the candidate.4 checkpoint hosting `a1440db1ab7f416e7e198011ce59dd2eaba37d3d`. No merge, changes to the release branches, private host/model or new product ZIP/release.
