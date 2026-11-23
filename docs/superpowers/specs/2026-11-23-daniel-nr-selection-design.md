# Daniel NR selection and independent saved controls

The requested 2.3.6 release adds NeuralHub 0.10 as a second NR engine while
retaining Mochizuki. Selection must not imply a loaded model or completed NR
dispatch. The process keeps its launch-time hook owner; changing the requested
engine in the menu is a saved next-launch preference.

## Selection contract

- Append `Kind::Daniel` without renumbering the existing Mochizuki and Off values.
- Accept case-insensitive `daniel` and `neuralhub` as Daniel. Serialize `daniel`.
- Keep empty/auto/mochizuki as Mochizuki. Retired `daniel09`, lmxxf, unknown
  names and explicit off remain Off. Do not silently migrate an unknown engine.
- Both engines can use the existing submission and final-image routes after
  their backend integration is present. Neither selector function loads code.
- Engine switching requires explicit cached local validation. No automatic
  fallback to the other engine is introduced.

## Saved state

The three shared controls (enabled, apply after RR, final-image without an
upscaler) need separate saved values. Extend the existing v1 profile with
`DanielEnabled`, `DanielApplyAfterRR`, and `DanielPresentWithoutUpscaler`.
Existing complete Mochizuki v1 records keep their precedence; old/incomplete
records inherit only their selected engine's generic controls. Future or
malformed schemas remain read-only. A pending engine must not overwrite the
live engine's stored profile. All controls and the requested engine continue
through the existing whole-INI atomic publication and rollback behavior.

## Menu and observation

Keep a visible current-session name and a restart-pending requested name.
An explicit local validation action checks both engines independently. Daniel
uses `DanielRuntime::VerifyNrAssets()` for host/index/model identity checks;
that function must not load or start the host. Render-time routing uses a cached
`IsNrAvailable()` result rather than hashing files. A missing FG model cannot
block NR availability. `NrStatus()` is separate from the existing FG status.

Model settings remain engine-owned. Mochizuki controls must not be written by a
Daniel selection. The general status panel must report the selected/running
engine and use actual engine-specific observations; Mochizuki work receipts
cannot be reused as Daniel inference evidence.

## Validation and integration boundary

First prove selection/profile failures on the current real headers, then run
the same fixture against the implementation. Cover canonical names, retired
name rejection, round trips, both profiles, pending selection, incomplete
legacy records, future schemas, explicit asset admission and failed save.
Exercise the actual ImGui control and existing storage/model regressions after
wiring the menu. The new menu must not ship until the runtime and both calling
routes are implemented and the combined build is verified.

This design is authorized by the user's continuing implementation and release
request. It does not establish a working NR model, physical GPU performance,
or a completed 2.3.6 package.
