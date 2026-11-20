# Independent review — Optimized alias installer parity

## Assessment

**APPROVED for Task 2 integration. No open P1/P2/P3 findings in the reviewed scope.** The C++ parser task and combined new-source gates remain separate requirements; this approval is not product, model, Windows/GPU or release acceptance.

Reviewed against `docs/superpowers/plans/2026-11-20-optimized-model-aliases.md`, base `56dbca1a27116e3be0d56e6f946ab4a856028c3f`. Scope is exactly the three packaging files in `installer.patch` (SHA-256 `28d3b1df6048a31a5d040635cbf52a6e9c2515c488d7e92bba4daeb7cbb3e5d5`); concurrent C++ edits were not reviewed here. The saved full-index patch is byte-identical to the current packaging-only diff from that base.

## Code findings

- `installer-model-selection.ps1:70` adds only the two complete ASCII spellings `CC_SILVER_AARDWOLD_OPTIMIZED` and `OPTIMIZED` to the existing Classic-family match. The expression remains anchored at both ends. Existing Classic aliases, non-ASCII rejection, case normalization and last-Model interpretation are unchanged.
- Host flags still take precedence at lines 46–49: effective INT4 with ACO needs Classic plus INT4; forced Original needs Classic; absent Classic retains Small fallback. No model SHA, size, path, alias priority, discovery or hash-verification logic changed.
- Optimization quality does not change the base family: explicit `Optimized=0` still requires Classic for either accepted alias. The shared requirement function continues to serve actual Prepare and Refresh paths without rewriting either INI.
- The helper digest is exactly `1fd59396e6afee49e4271ff9b4317713974d71d71d2f1768cdb7e15421a8a1ed` and equals the updated patch-spec pin. Both patched-target descriptors remain structurally equal to frozen56. `build.py` still verifies helper identity before writes, records the current patch-spec digest, verifies exact patched targets, and checks all of them again in the package.

## Evidence reviewed

Inspected the real PowerShell fixture and Python oracle, source staging through the actual builder, all new case specifications, RED/GREEN result JSONs, corresponding staged script bytes, alias results and builder log. The model/utility hash boundary is narrowly substituted for owned fixture files; the underlying Prepare/Refresh filesystem and readiness logic is real.

- RED: 73/79, with exactly six new failures. Both Classic-only names were falsely rejected; stage/live corrupt Classic could be masked by healthy Small; the selected live/staged x86 Network paths were incorrectly classified. The old 70 cases all passed.
- GREEN: 79/79 with exactly the same ordered expectations. All case processes exited 0; expected application failures are asserted through `H024.MochiUnavailable`, readiness and missing-model details rather than being mistaken for success.
- Every RED/GREEN record asserts unchanged INI and live-game bytes. The source/layer path cases use opposing stage/live INIs, so selecting the wrong root is observable.
- RED's staged helper is byte-identical to frozen56. GREEN's helper is byte-identical to the reviewed source and pin. The other three staged script hashes are identical between RED and GREEN.
- Existing alias suite: 16/16. Builder log: 11 tests, all successful, including deliberate package/spec/helper tampering and preflight-before-write checks.

The nine new cases cover long/short aliases, BOM/case/comments, valid CC Classic naming, optional INT4 failure, required INT4 failure, missing-Classic fallback, corrupt selected Classic, independent staged/live inputs, x86 staging and a later explicit Small overriding an earlier alias. They use independent literal expected outcomes rather than the production selector as an oracle.

## Limits and handoff

This review did not rerun the broad suites, build binaries, modify production, commit or write externally. It checked existing raw evidence and identities directly. Tests use controlled model hashes and POSIX converter/extractor stand-ins; no vendor weights, optimized-weight generation, actual Windows product, physical GPU or game were executed. The host/runtime alias and explicit Optimized boolean precedence need the separate C++ review, followed by root's same-source CPU/build/package/installer gates.
