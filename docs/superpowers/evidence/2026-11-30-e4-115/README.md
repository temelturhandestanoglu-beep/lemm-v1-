# E4 — experimental settings in the 60-second summary

The exact E4 settings stream is appended after STALL and before lastSummary publication. The title is 1.1.5 and the NR skip label now describes the configurable duration. E4 introduces the default-false DxgiX86SharedFence storage/read/write and reporting field for E5; it does not implement fence behavior. If E5 is rejected, the work order requires a separate cleanup commit removing that field/read/write and the summary suffix.

RED on the pre-E4 source compiled all eight real production/Recorder/ImGui units: existing 15 C2 cases passed, all seven new settings cases failed for missing output, and all 15 normalized existing outputs matched. GREEN: three source contracts, eight compile/link steps, 15 existing cases, seven new cases, and 15 equal existing outputs. The values, raw metrics, intervals, counter deltas and Recorder/log/file lifecycle are compared; normalization removes only the new settings line, wall-clock date, authorized title version and duration label changes.

The actual existing Analyze, MetricText, Start, Present and LastSummary bodies remain verbatim. C2 fixture Config storage comes from the current source declarations. Counter tests start with nonzero totals and check measurement deltas. All 53 canonical CPU groups passed on the first E4 acceptance attempt; source bytes remained unchanged throughout.

Reproduction: python3 tests/test_measure_experimental115.py --repo /workspace/lemmylevni-src --out <fresh-dir>. The per-item CPU runner committed with E3 was used with --stage E4-first --workers 6. Original target logs are aggregated losslessly in raw-logs.json; the complete CPU and target JSON/log archive is identified in external-evidence.json.

Windows, physical GPU and game execution were not performed.
