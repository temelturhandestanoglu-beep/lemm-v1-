# Independent review of the Daniel live-settings correction

Reviewed range: `b5159982b03b3ae060efac51284dace26d69400f..93071aeee7fe2d5f0c37c475b72c08bc77f21a47`.

One fresh, read-only reviewer inspected the product diff, exact-host evidence,
regression fixtures and supplemental same-version upgrade wrapper. No nested
reviewers were dispatched.

## Findings

- No critical issue.
- Important: a held Daniel slider updates Config, but hiding the menu through
  the shortcut skips the visible panel's delivery logic. Releasing while hidden
  leaves the running host on the old private INI until the panel reopens.
  Add a one-shot flush of an actual unfinished edit on panel hide and test that
  subsequent hidden frames do not rewrite or retry automatically.
- Minor: the status table displays requested quality and passes, but only the
  transmitted structure and tone. Display the two missing requested values so
  a failed transmission can be diagnosed in the same table.

## Positive checks

The reviewer accepted the atomic private-file publication, startup-frozen FG
selection, rejection without a started NR slot, last-successful snapshot on
failure, explicit retry and failed-readback/revert repair. The 8-case actual
ImGui and 60-case runtime results were inspected. The supplemental b515
same-version upgrade test preserves the standard 2.3.6 release gates.

## Deferred judgments and executor ruling

- Physical GPU output and the particular frame consuming a setting are not
  measured by these CPU fixtures. Accepted: keep these explicitly unmeasured.
- Complete product builds and installer/rollback results belong to the next
  delivery phase. Accepted: require those gates before delivery.

Verdict on the reviewed revision: ready with fixes. The two findings above
must be resolved and verified before the product source is frozen for build.

## Resolution

Both findings were corrected after two new behavior tests failed on the
reviewed revision. The hidden guard now consumes an actual unfinished edit
once without starting an ImGui frame; failed publication waits for a new value
or the visible retry button. All 10 actual-ImGui cases pass, including 65
hidden redraws without extra writes. Requested structure and tone are now
shown beside the delivered values. The full source build remains the next
required gate; this resolution makes no hardware claim.
