# NR live diagnostics implementation plan

> Execution: native implementation in an isolated worktree; parent reviews and integrates.

**Goal:** Preserve real depth, reject legacy placeholder depth, and make the observed Interleaved work and CPU waits distinguishable.

**Architecture:** Keep rendering policy and models unchanged. Gate the legacy NR depth input at its producer, publish Interleaved facts through the existing per-attempt telemetry lifecycle, and measure the already-existing current-frame wait. Append four uint32 fields after the 840-byte Info prefix; reuse the same snapshot's fast frame/timestamp/actual-pass fields.

**Tech stack:** C++20, D3D12/Vulkan production paths, Python extraction fixtures and native C++ contract tests.

**Spec / known evidence:** BO2 logs enter the Interleaved record branch while capturedDepth is false. PresentExperimental currently forwards its constant-0.5 placeholder depth. Interleaved suppresses Fast internally, but the menu compares the saved Fast request. Reset frames execute every Interleaved slot. waitUs covers only the previous-frame wait; the current-frame ReleaseBackBuffer wait is unmeasured. No controlled FPS comparison or physical GPU test is available.

## Global constraints

- Preserve model defaults, quality, scheduling, synchronization and all existing waits.
- Preserve historical Info layouts 616, 624, 728 and 840 bytes; older runtimes show unknown Interleaved execution.
- Active means actual Interleaved commands successfully submitted; never infer it from the checkbox, depth readiness or stale counters.
- No model scheduling or frame-generation changes.

## Review focus

- Missing depth must remain null; current real depth and its polarity must survive.
- Off, building, missing motion, failed/cancelled submission and stale observations cannot show active.
- Late callbacks cannot relabel a newer attempt.
- Reset frames may have N real passes; ordinary Interleaved frames have one.
- Pipelined frames add no wait; non-pipelined frames retain exactly one current-completion wait.

## Tasks

1. [x] Add a failing fixture executing the production legacy NR input assembly with real, missing and reversed depth. Trace the host bridge's real-depth lifetime. Gate only the placeholder at the NR boundary and rerun the depth/guide tests.
2. [x] Add failing telemetry/menu contracts for requested versus submitted Interleaved, reset N versus ordinary one, missing motion, stale/failed/off and late callbacks. Append the 16-byte extension and publish StageFacts through the existing attempt lifecycle. Update capture byte-layout readers and boundary/canary tests; keep every older prefix readable.
3. [x] Add failing production-wait fixture and recorder coverage. Measure current completion separately from previous wait; publish both in NR logs and UI. Preserve exact wait counts and pipelined behavior.
4. [x] Run affected Python/C++ contract suites and production compilation as available. Record test limits and commit for parent integration.

## Implemented boundaries and evidence

- The host has current scene depth bound, but the D3D11-to-D3D12 presenter required an FG object before capture. Plain NR now captures against its own present queue/device and forwards that current resource into the overlay's NR call. The existing depth lease receives the consuming queue. No new capture runs with NR, FSR and FG all absent.
- Only `lastDepthReal` reaches the legacy NR frame; the synthetic FG depth resource remains available to its existing users. Actual Stage depth-view creation supplies the public depth flag.
- The 16-byte Info extension reuses the locked attempt's frame ID, observation tick and actual pass count. Stage flags remain private until successful submission. Failed, stale, missing-motion, off and host-invalidated states cannot display active.
- Dedicated `NR-INTERLEAVED` logs report actual submitted work every two seconds and on resets. The previous normal-stack log and shared Fast/halo-glow log no longer claim a different execution mode.
- The current completion wait is timed around the existing `ReleaseBackBuffer` call. The old previous-frame wait remains separate; neither the pipeline nor wait policy changes.

Validation passed: five production-boundary fixtures (including a rejected missing-publication mutation), Interleaved lifecycle contract, three existing runtime ABI/prepare/submit tests with mutation checks, 24 guide ownership/submission cases, 13 portable native suites, eight capture-file tests, source-continuity ASAN/UBSAN, timing ABI/query fixtures, and actual ImGui Turkish status rendering. Source-continuity leak detection was disabled because LeakSanitizer cannot operate under this container's ptrace environment.

Actual production RenoDX Stage compiled and ran on SwiftShader with copied typed shaders: both presets at N=2/3/4, reset-N then ordinary-one scheduling, history, actual motion/depth/reset flags, and two bounded moving-vector cases passed. The network in this test is a constant-answer fixture. `tests/test_nr_interleaved_stage_155.py` provides the repeatable build/run and records source hashes; repeat `--shaders` to overlay split shader directories. Production shader files are read only.

Windows core/runtime/host integration builds are the parent task's release gate. These portable tests do not substitute for that build.

## Validation limits

Software tests establish branch decisions, telemetry, lifetime boundaries and compatibility. They do not establish RX9070XT frame rate, image quality or physical D3D9 interoperability.
