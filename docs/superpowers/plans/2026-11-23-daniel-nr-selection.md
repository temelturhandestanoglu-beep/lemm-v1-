# Daniel NR selector and profile work

Spec: `docs/superpowers/specs/2026-11-23-daniel-nr-selection-design.md`.

- [ ] Run a real-header behavioral RED fixture on unchanged Kind/Profiles/Save.
- [ ] Add canonical Daniel selection and independent v1 shared profiles.
- [ ] Run GREEN and inspect old schema/pending-selection/save controls.
- [ ] Add explicit cached two-engine availability and restart selection UI.
- [ ] Wire the read-only runtime availability API once supplied by the runtime lane.
- [ ] Show actual Daniel route/status without borrowing Mochizuki evidence.
- [ ] Run relevant real ImGui/storage tests and review the combined runtime integration.
- [ ] Register the tests in the final CI suite; commit only with coherent runtime routes.

The runtime and copy carrier are handled in the separate NR lane. F5 eligibility
and final packaging have separate owners. This lane does not change their files.
