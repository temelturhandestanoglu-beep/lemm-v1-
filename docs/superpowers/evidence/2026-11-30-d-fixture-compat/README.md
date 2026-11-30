# D — current-version regression fixture compatibility

The first completed full run on `a885aa1e9dbeb29c8ffb42eaef62313035a6ee90` finished **51/53 groups** with groups **37 and 41 failing**. The source stayed unchanged. The raw aggregate report, failed scripts, receipts and logs are retained here without rewriting. The C1–C4/version command run on that revision separately passed 7/7 commands, 158 cases and 126 parity comparisons; it is not a full CPU acceptance.

## Group 37

The mock linker emitted the independent historical 1.1.3 PE image although the fixture repository copied the current 1.1.4 resource header. The actual builder correctly rejected the version mismatch before later source guards could be reached. Only three fixture lines change: import the existing 1.1.4 image helper and expect the explicit 1.1.4 numeric/string versions. Historical 1.1.3 tests, the real builder, PE verifier, source identity guards and negative cases remain unchanged. The exact existing 12 tests pass. RED identity and GREEN log/receipt/patch are retained.

## Group 41

The frame diagnostics generator extracts the production STALL namespace, omitting its original include preamble. Its fixture now includes the real `telemetry/LemmylevniMeasure.h`; no counter implementation is copied. This single include is the only change. Existing snapshot, log and bounded-label assertions remain unchanged. The affected child has 4/4 compile/run steps; the parent completion suite has 5/5 steps including 9/9 timing regressions. The parent run covers checks skipped after the original failure. Software Vulkan execution is not physical GPU or Windows execution.

## Local source archive permission repair

An attempted source archive on the same revision was rejected before creating a ZIP: three generated shader headers had local mode 0600 while their Git mode was 100644. All three contents matched the committed blobs. Local permission bits were restored to 0644, with identical contents and Git modes. This makes no production change. The failure and repair receipts are preserved; a fresh archive is required after the new final source is committed.

## Independent review and next gate

Independent read-only review found no Critical/Important issue: changes are the three current-version fixture lines and one actual-header include. No production source changed. This focused GREEN evidence is not the final full acceptance; after commit, run all 53 CPU groups and all seven C1–C4/version commands in fresh directories, then perform clean native builds and packaging on that exact revision.
