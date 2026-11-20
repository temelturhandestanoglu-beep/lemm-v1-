# Post-2.0 stabilization work

Status: in progress. No new release or package is authorized for delivery before the required behavior is verified.

## Accepted constraints and source

- Preserve the user's existing Daniel / NeuralHub host. Do not modify, bundle or update it.
- Correct observed failures in the current integration; preserve existing NR, ANR, XeFG and bridge routes.
- Do not call CPU fixtures, cross-compilation or WARP evidence proof of vendor-host or physical-GPU frame generation.
- Leave the delivered 2.0 artifacts and their source checkout unchanged.
- Base: `1005060dda55b2422bcc6be60dca8e52fd9b04e8`, tree `9bfbc32d080ad2cbc09c301ff4ec387e88a9eee8`.
- Isolated worktree branch: `stabilization/post20-native`.

## Confirmed failures and implementation order

1. **Menu retirement:** execute unchanged production menu, XeFG and bridge retirement bodies against controlled fence/event/SDK boundaries. Record the failure where menu cleanup refuses retirement but the caller destroys the context or releases its swapchain anyway.
2. Make XeFG shutdown return failure before SDK deactivation/destruction when menu cleanup fails. Make bridge final release return before clearing hooks, publishing a null swapchain or releasing COM references. Preserve retry after temporary menu retirement failure.
3. Verify completed work, timeout, stale event, removed device, SDK refusal, bridge timeout-to-completion retry and bridge without an FG provider. Repair the independently stale bridge fixture using the real settings-commit function, then include it in the existing CPU workflow.
4. **Daniel initial binding:** record the native factory path that returns a valid swapchain after nonblocking hook-install contention, leaving no queue association and no production retry. Add an explicit bounded retry policy that retains only the exact validated creation queue, rejects hard failures, cancels after successful explicit-queue resize and preserves nonblocking behavior.
5. Verify real production retry entry points, COM lifetime, canonical device/queue identity, invalidation races and failure paths. Review independently before freezing source.
6. Run the actual CPU workflow and compile affected Windows translation units. Record the exact source revision and all results; do not combine results from different source revisions as one build.

## Native execution gate

A separate 16-file source-only Windows/WARP test payload was prepared from the unchanged base commit. It includes native Bind-to-first-Present checks, COM lifetime, private data, resize and queue/fence checks. It does not execute the product factory/wrapper, the private vendor loader, models or Evaluate.

An additive GitHub tree creation for the private repository was rejected by automatic approval review: the latest instruction to share nothing before verified stability was not treated as authorization for this exact payload and destination. No remote tree, branch, commit or workflow run was created by that attempt. Do not retry through an alternative upload route. Continue unaffected local work.

## Completion criteria and limits

- Required regression failures must be reproduced before their fixes and pass afterward.
- Related existing tests and Windows compilation must pass on the frozen modified source.
- Native Windows/WARP execution is a separate pending gate; local PE compilation does not satisfy it.
- Actual Daniel-host frame generation and NR/ANR/XeFG provider behavior on the user's Windows/RX 9070 XT/game paths require real runtime evidence. Neither the prepared native harness nor controlled fixtures satisfy that gate.
- No new installer, ZIP, release or stable/final claim is to be delivered while those acceptance requirements remain unmet.
