# DLSSG marker boundary implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans or superpowers:subagent-driven-development. Preserve behavioral RED before editing product code.

**Goal:** Prevent locally rejected/deferred DLSSG presents from sending a frame-type marker or advancing its counter.

**Architecture:** Relocate the existing `dlssg_present()` notification inside the actual original-Present forwarding path after deferred work and Daniel admission. Keep its existing route qualification and all return/flag behavior.

**Tech Stack:** C++20, Python, GCC/UBSan production-fragment tests.

**Spec:** `docs/superpowers/specs/2026-11-23-dlssg-marker-boundary-design.md`

## Global constraints

- No new classifier, all-false fallback, latency disable, version bump or installer.
- Preserve NR/FG quality, multiplier, actual native Present arguments and HRESULT.
- CPU evidence is not driver latency or FPS evidence.

## Review focus

- Native Present and Present1 take exactly one preceding marker.
- Locally deferred Daniel calls emit none.
- Deferred-work exceptions emit none and retain existing exception behavior.
- Failed but actually forwarded native Presents still receive one preceding marker.
- Other provider/timeline states keep their existing marker eligibility.

## Task 1: Move notification after local admission

**Files:** `OptiScaler/wrapped/wrapped_swapchain.cpp`; new `tests/test_dlssg_present_marker_boundary.py` and fixture if useful.

**Interfaces:** No new production API. Existing `InputCommon::dlssg_present()` remains the only notification.

- [x] Extract the actual forwarding seam and execute it with controlled deferred-work, admission and native boundary responses; preserve RED failures for local rejection and wrong order.
- [x] Move the existing notification immediately before actual native Present/Present1. Capture the original route's intent per call; retain the notification function's live eligibility check and phase handling at forwarding time.
- [x] Run the new regression GREEN and the existing swapchain/ANR/Daniel forwarding regressions relevant to this seam.
- [x] Review and commit with exact source/test evidence. Keep the variable-count DLSSG classification defect and full FPS release gate open.

Evidence: original RED compiled and failed 22 of 28 scenarios; the first
forwarding fix passed those 28 but failed all six added route-transition checks.
The captured-route implementation passed all 34. Review added four exception and
blocked-timeline scenarios; final GREEN passed all 38, with the blocked control
preserving a pre-existing nonzero phase. The four final-fixture additions also
failed against the exact original LocalPresent for the expected premature marker
or ordering reasons. Existing nonblocking (86) and wrapped-present (22) cases
passed. ASan/UBSan were enabled; fixture leak detection was disabled. These tests
model Windows/COM/vendor boundaries and do not validate the modulo classifier.
