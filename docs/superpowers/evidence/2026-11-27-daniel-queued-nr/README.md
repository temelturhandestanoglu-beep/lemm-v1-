# Daniel queue-ahead correction evidence

User scope: XeFG and other paths work; only Daniel intermittent NR output is active. All 18 new input hashes are preserved. The 1.04 rc1/fab2120 source was restored byte-for-byte before implementation.

The unchanged production RecordOwned rejected B after A was submitted while its GPU fence remained incomplete. The RED log is a runtime behavior failure, not a compiler failure. The changed path passes three queued current frames, bounded fourth-frame rejection, exact per-job input/host-source retention, consumer-fence lifetime, receipt separation, unsubmitted and Daniel-FG gates, failed-signal/device-removal quarantine, discard and generation changes. 29 stage cases passed at controlled DX12/FFX boundaries.

Carrier ownership: 37 cases, including real AddRef/release and final destruction across subsequent Bind/context destruction; unchanged observation ABI2. Conversion preparation: six cases, real production methods with controlled DX12 devices. Preparation: 39 cases. Workspace: six invocations, including two separately observed RED second-slot allocation/conversion failures, now retaining the full-quality first workspace.

Independent runtime review requested two changes: preserve complete workspaces when an optional extra allocation fails; log preparation fallback before returning from pre-SR. Both were implemented. No CPU fence wait, quality downgrade, old-frame image carry, new private host API, shared submission ordering change or XeFG algorithm change was introduced.

These pre-freeze artifacts retain their original source hashes. Full clean build/workflow/package validation is recorded separately against the frozen source. Native Windows game, physical GPU, private neural host and displayed continuity are not executed by these CPU fixtures.
