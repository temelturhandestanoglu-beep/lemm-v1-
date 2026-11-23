# XeFG actual batch count attribution

## Purpose and limits

The user requires FPS drops seen with ANR, XeMFG and Daniel to be solved before
any new package. This bounded change fixes a proven XeFG batch-attribution bug
in the shared low-latency integration. It does not change NR quality, F5 safety,
the selected FG multiplier or provider scheduling. Passing CPU regressions is
not a claim of physical FPS improvement or a new release authorization.

## Defect

The Present hook records the last XeFG marker before Present and only forwards
the queried output count if that old marker equals the current SDK frame ID.
The receiver then rejects a count if the new marker equals the old one. The
normal marker-inside-Present order fails the caller, and the early-marker order
fails the receiver. Requested counts remain in the batch ledger even when a
reset generates only one output. Later outputs can receive the previous batch
ID, which in turn changes AntiLag2's frame-type marker. The generation-success
predicate also rejects otherwise attributable warning/real-only batch counts.

## Design decision

Use an exact SDK batch ID plus a reset epoch, captured before the SDK Present.
Apply a successful, attributable query result only to that exact batch in the
same epoch. A global latest marker is not an ownership proof. Warning status is
separate from successful query/count availability. Retain existing source,
provider/admission, overlap and outer-Present receipt checks.

Alternatives rejected: resetting a process-global ordinal from CPU Present;
using the newest marker as the completed batch; treating a requested multiplier
as the actual count. All can confuse asynchronous batches.

## Contracts

- `InputCommon::XeFGBatchStatusTicket` contains `epoch` and `sdkId`; epoch zero
  is invalid. SDK ID zero is data, not by itself a validity sentinel.
- `capture_xefg_batch_status(uint32_t)` captures the current batch reset epoch
  under `xefg_batch_mutex` before forwarding Present.
- `xefg_present_status(ticket, uint32_t)` updates only the matching active or
  queued batch in that epoch, under the same mutex. It never consults the latest
  global marker. A missing/old ticket is a no-op and returns false.
- Reset clears the ledger and advances epoch; exhaustion disables new tickets
  instead of reusing an old epoch.
- The hook must qualify a current exact Present receipt, successful outer
  Present, a non-overlapping attribution scope and successful SDK query before
  applying the count. `frameGenResult` warnings do not invalidate a successful
  count query. Do not weaken the provider's existing generation telemetry rules.
- Count zero is a legitimate empty batch: skip it without stealing an output
  from the next known batch. Reject malformed/out-of-capability counts before
  changing the ledger, using the captured accepted interpolation count in the
  hook rather than a guessed global multiplier.
- Do not introduce new driver calls or change AntiLag2 enable/disable state.

## Review and acceptance

Run extracted production functions and the actual hook count-publication seam
against controlled actual-output groups. Cover marker-before/inside Present,
one-frame warning groups, zero groups, queued groups ahead of the output,
stale reset epochs with reused SDK IDs, out-of-order completion, failed queries,
failed or foreign Presents, overlap and context replacement. Preserve the old
behavioral RED evidence. Verify integration tests that already extract the
same hook. Provider/driver/GPU execution remains a separate pending gate.

## Explicitly deferred

Counts that are absent or arrive after outputs have already been attributed can
still leave requested-size placeholders or irreversible old driver markers.
This change transfers a reliable count correctly; it does not infer unknown
counts or establish proprietary output ordering. The existing first-output-real
interpretation in the AntiLag2 consumer is not validated by the CPU fixture.

The DLSSG/ANR/Daniel modulo type bug is independently reproduced, but the public
bridge supplies no proven per-output real/generated flag. Replacing it with
another guessed ordinal or silently degrading every output to real is not part
of this correction. The common NR producer-fence optimization is also deferred
until the concrete batch defects and their runtime effects are resolved.
