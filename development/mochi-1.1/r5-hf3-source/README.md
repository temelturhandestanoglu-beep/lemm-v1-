# R5 HF3 source checkpoint

Original source commit: `e0419abf2e98fce63f99b32e9db349fe404280e2`.
Base source commit: `43546e726a21f476821dba3357043e17deb9cd22` (HF2).
Expected resulting tree: `adc43deaf3cb1f40571b24468509d99993b78f66`.

This is a reproducible source delta. The GitHub publication commit is a separate archive commit. Apply `r5-hf2-to-r5-hf3.patch` to the exact HF2 source. The raw original commit object, changed-file hashes and isolated index/object-store reconstruction record are included. The recorded reconstruction reproduces both the exact tree and original commit identity without modifying the working tree.

## Problem and correction

The two returned HF2 game sessions hit the original 200 ms IPC hard deadline during `NrEnqueue`, after WriteFile had already been attempted. The bridge deliberately terminates the host in that case; the menu and Insert handling live in that host. Both final runtime messages precede first Interleaved pipeline/image preparation; the subsequent depth-mode message is absent. This identifies the preparation interval, but does not measure which individual driver call consumed the time.

The real Stage regression reproduces eight pipeline creations and 29 image/memory allocations during the first three-slot/preset-1 recording. HF3 prepares the selected Interleaved Stage pipelines, grade variant and images in the existing background ProductRuntime builder. The immutable resource key includes slot count and effective preset before admission. An incompatible runtime cannot accept the new job. Image layout transitions remain in the first real command recording; preparation submits no GPU commands or fabricated completion.

Prepared resources survive temporary missing motion while their temporal history is invalidated. Memory admission for an Interleaved contract change returns through the existing refusal/retry path without a synchronous drain. Existing last-use fences, retirement ownership and the 75/200 ms gameplay IPC policy remain authoritative.

Two associated defects are also corrected: the Stage destructor releases its borrowed depth image view, and Stage errors include the `VkResult=` marker used by the existing OOM/device-loss classifier. The external game's image and memory are never released by the view cleanup.

## Regression compatibility and evidence

The first full workflow run exposed older CPU fixtures that did not include HF2's real portable HostProgress header or its added caller boundaries. Twenty-one existing test files were updated. Production blocks and assertions were retained; the expanded boundary definitions fail when an unrelated graphics path is unexpectedly reached. Independent reviews and RED/GREEN receipts are published with the final evidence.

The final release gates require all 47 committed workflow groups, a clean seven-translation-unit Windows-target runtime build, source-byte identity before and after, unchanged nine-export ABI/import-module sets, and exact ZIP payload verification. Build/CPU/ABI/delivery reports accompany this source checkpoint.

## Scope and installation

The runtime patch contains exactly `OptiScaler64/MochizukiNrRuntime.dll`. Extract into the Black Ops II game directory over HF2 while the game is closed, preserving the subdirectory. Restore the backed-up DLL to roll back.

Native core per-feature temporal history and descriptor allocation remains lazy after the Stage preparation interval. A completed stale build can still be installed by the existing lifecycle, but cannot serve a mismatching Interleaved request. No Windows game process, physical GPU or actual driver timing was tested. Successful automatic checks do not establish that every timeout or the user's observed game failure has been eliminated; the next user game run remains the acceptance step.
