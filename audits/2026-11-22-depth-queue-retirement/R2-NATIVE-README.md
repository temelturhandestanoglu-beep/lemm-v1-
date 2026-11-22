# R2 — Native Windows WARP queue A/B ordering audit

Status: independent test-only audit. Not candidate.5, a production fix, a GPU game test or a release. Candidate.4 and R1 files are preserved.

## Purpose

R1 showed the original Tracker::Retire method might retire an old-queue resource using a new-queue completion fence. R2 tests the missing *native D3D12 premise* without repeating the R3–R12 WARP game-loop tests: can independent DIRECT queue B finish while queue A still has pending submitted GPU resource work?

The new native fixture creates a real WARP D3D12 device, two DIRECT queues and separate gate/A/B fences. It records an actual 256-byte UPLOAD -> DEFAULT -> READBACK GPU copy on A, submits A.Wait(gate=1), ExecuteCommandLists, then A.Signal(fence=1). B independently signals its own fence. The fixture verifies B completed while A was blocked: a naive B-fence release decision would be early. No live resource is actually released at that point. CPU then opens A's gate and checks A's completed last-use fence and all 256 GPU-readback bytes. The distinct negative/positive outcomes go to a strict JSON oracle; its self-test rejects 23 deliberately invalid receipts.

This demonstrates a native API ordering boundary **only if the Windows CI passes**. The fixture does not invoke production GpuRetirement::Batch, force a real use-after-free, or run a game/NeuralHub/ANR/XeFG. It cannot establish FPS, ghosting, latency, RX 9070 XT stability or a product fix.

## Test and artifact location

Branch: audit/lemmylevni22-native-crossqueue-20261122-r2. Workflow: .github/workflows/audit-c4-native-crossqueue-warp-r2.yml; Windows Server 2025 WARP, 10 minute ceiling. Source: native-crossqueue-warp.cpp, verifier: verify-native-crossqueue.py. Raw Actions log must contain compile exit status, native exit status, entire JSON receipt, verifier result and SHA256 of source/executable/receipt. No vendor files are supplied to CI.

## Required source fix after audit

Associate every retained depth/copy/converted object with the queue where its final GPU use was submitted. Retirement must follow a fence inserted on that owner queue after final use, or an explicit GPU cross-queue Wait dependency. Keep COM queue/fence ownership valid until the proof completes; on failure, retain rather than early-release. Test repeated A/B changes, abandoned queues, failed Signal, shutdown/device removal, frame lifetime and installer/runtime regressions. Do not substitute three CPU frames for GPU completion.

Physical Windows 11 / RX 9070 XT / unmodified Daniel NeuralHub host and model / actual game + physical displayed generated frame remain open acceptance gates.