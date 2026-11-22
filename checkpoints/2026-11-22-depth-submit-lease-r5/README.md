# R5 native Windows WARP lease-gated late-submission checkpoint

Test-only, no production source changes, no new product ZIP, no third-party host/model payload.

## Immutable provenance

- R5 audit source/workflow HEAD: 3b16f177aca48a1eb171bc6aa03c3dc1e3740f03, branch audit/lemmylevni22-depth-submit-lease-r5-20261122.
- R4 audit parent: 5cb7f0dd0932ef9bab06b6583747b2b06f620524.
- Current completed candidate.4 product source: ed158614d479f67b24c8f9bcde73ad9cef3f46fd (untouched).
- [Windows Server 2025 / native D3D12 WARP run 45018411698](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/45018411698), job 137195683873, completed/success on 2026-11-22.
- Original R5-WINDOWS-job.log: 20,471 UTF-8 bytes, SHA-256 06fb608d3de9c575fc89ae935e02281c0617aab357961f6e2eff7d57a61fed1b, Git blob 6a8ee1dc661e151fc14d33c705b305daef8fde75. Stored text was fetched again and compared exactly with the original Actions job log, including ANSI status bytes and line breaks; no token values unmasked.
- Hashes reported by Windows job itself (source, oracle, EXE, JSON in this order):
  391de2cffbbca26b50c2c111e3a712d90d3497f732bdc9b04a5dfcd6b4d05f00
  884c3bc492eb05b8808c394c86e393a2e2e5f7545abeb253ed46cdf62eeba31d
  745e0b9e5c891061a6294ad5375aa68e2508a143dd4669d17759543fb2c54960
  8f956285459739fab4237ca441fc2c1d5fce9123cc90b2e2c49b9bc1bf890dfb

## Evidence and scope

The actual MSVC /W4 /WX build, native test, and strict Python oracle completed successfully; 34 deliberately invalid receipts were rejected. A recording lease acquired before retirement blocked early resource release. After retirement, new recording requests and wrong-queue/duplicate submits were denied. Actual A DIRECT queue ExecuteCommandLists was followed in the gate by its own last-use fence, and an independent B DIRECT queue finished separately. The obsolete A fence completed while a later A workload remained GPU-pending. The gate retained the old resource until its final-use fence completed, and a 256-byte GPU readback matched. Device healthy. The test did NOT intentionally free a live GPU resource.

**The gateway is only valid when every consumer/submitter of that resource is instrumented.** The test explicitly reported real_game_submissions_instrumented=false, neuralhub_used=false, production_patch_applied=false. Thus it does not establish candidate.4 resource safety under untracked game command-list submissions, nor test RX 9070 XT/Windows11/NeuralHub or visual frames, FPS, lag, ghosting, HDR. R3 proposed patch remains unmerged and insufficient as a universal last-use proof.

## Independent offline replay

From repository root:

    python3 -B checkpoints/2026-11-22-depth-submit-lease-r5/replay-r5.py

Verifies original full log SHA and byte count, the exact 4 Windows SHA lines, the archived native receipt and oracle results, actual source/oracle bytes in the checkout, and six corrupt-log/source/provenance mutations. It does not repeat Windows D3D12; a replay success is not a second GPU pass.

Do not use GitHub hosting checkpoint commit as if it were the executed source commit. The Windows execution pin is 3b16f177aca48a1eb171bc6aa03c3dc1e3740f03.

Next: inventory all native depth recording and ExecuteCommandLists pathways, wire an enforceable admission/retire barrier or quarantine unknown consumers, then patched production native Windows and physical hardware tests with A-B-A/resize/device removal. No product release until real acceptance.
