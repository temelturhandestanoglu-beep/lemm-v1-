# HF4 diagnostics integration verification

* HF3 backend + current journal: the consumer compiled, entered the blocked Close, and failed the independent reader assertion acceptedWork && exact. Integrated backend + same journal passed the same fixture and the full HF4 and legacy HF2 journal programs. See consumer-red.log, hf4.log, legacy.log. test_host_progress_nr.log also confirms the prior success, exception, order and failure assertions plus the new ConsumerFinalize detail.
* Present extraction programs compile with the new aliases and typed calls; the ordinary fixture uses the real unbound journal. The observing submit fixture retains its own phase/detail recorder. Only test support, compile flags and extraction anchors were adjusted. All original test assertions were retained.
* Passed execution logs cover FFX guide gaps, F5 continuity/confidence/reuse/recovery, FSR admission/legacy stage, foveation, graphics submission/lease/lifetime, source ownership, stabilization, source detail, canvas, Vulkan parent, NR owned submission, live adapter/diagnostics, motion validity, depth, FG input/history/delivery, capture stability, source continuity, cut events, legacy mode isolation, and frame admission.
* Standalone Windows probes cannot include files outside their frozen export. Their local unbound diagnostic adapters forward operations once and preserve return types. The original extraction bytes and exporter file sets are unchanged. The complete generated native-pending/probe.cpp and native-owned/owned_submit.cpp passed clang++ 20 syntax-check for x86_64-pc-windows-msvc. The owned syntax check used repository SDK include paths for existing Nvidia headers/spdlog and emitted 14 warnings. These are compile checks only, with no linker, Windows kernel, GPU, WARP or game run. tmp/native-check.sh holds the exact switches. This check does not prove that the existing standalone owned-probe export bundles the external SDK headers.
* Two optional scripts outside the release workflow, nr_admission_snapshot.py and nr_transient_route.py, fail identically on both HF3 and the working source (missing pre-existing Daniel state and depth-lease mock). Raw HF3 and current diagnostics are retained. They were not modified.
* No product, workflow, tests belonging to other owners, or exporter provenance edits were made during this integration assignment. The root runs the frozen workflow and final build.

## Exact repository paths changed by this integration assignment

- tests/present_progress_fixture.h (new)
- tests/host_progress_boundary_stub.h
- tests/test_host_progress_nr.py
- tests/frame_admission_140.py (quarantine extraction end marker only)
- tests/xefg_cut_event_140.py (compiler include only; other pending edits belong to the guide work)
- tests/test_canvas_lifetime162.py
- tests/test_f5_native_recovery_reset.py
- tests/test_fsr_admission_1472.py
- tests/test_legacy_fsr237.py
- tests/test_nr_live_adapter2381.py
- tests/test_nr_live_diagnostics.py (compiler include only)
- tests/test_nr_owned_submit236.py
- tests/test_nr_source_ownership103.py
- tests/test_present_source_detail.py
- tests/test_present_stabilizer_lifecycle.py
- tests/test_present_submission_boundary.py
- tests/test_present_submission_lifetime.py
- tests/test_vk_parent_nr_lifetime23.py
- tests/native_pending_gpu21/probe.cpp
- tests/nr_owned_submit236/owned_submit.cpp.in

Root owns tests/host_progress_win_boundary/consumer.cpp.in and the current tests/test_host_progress_hf4.py consumer runner changes. Initial Task 3 production and fixture ownership is documented in task-3-report.md.
