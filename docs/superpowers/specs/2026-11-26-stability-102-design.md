# Lemmylevni 1.02 stability design

The user requests implementation of the attached `Lemmylevni-1.0-Stabilite-Arastirmasi.docx`, review of prior project decisions, and a complete 1.02 installer package. The exact baseline is product commit `caadef6a691b1e7758b3612127760f76db24d363`, not the old historical 1.0. The report is a requirements and research input; hypotheses and tuning examples are not measured root causes.

## Approach

Extend the existing production identity, command-list recording, and resource-retirement infrastructure. Do not introduce a second unused ledger. Keep render token, provider present sequence, and generated-present count distinct with explicit associations. An incomplete or stale bundle must preserve the real frame. A timeout must not permit reuse of resources still used by the host/GPU.

Retain the current single presentation owner and serialize provider lifecycle through it. If full teardown cannot be bounded safely in-process, persist the requested FG provider for the next launch and keep the active provider intact. Live NR changes remain separate. A thread timeout cannot cancel a blocked vendor destructor safely.

F5 remains selectable as an experimental motion provider. Local low confidence must not automatically become a global XeFG temporal-history reset. Genuine cuts, frame discontinuity, invalid motion, and unfinished GPU work remain distinct rejection/reset causes. Preserve existing user-selected quality, model, resolution and pass settings. Prefer native guides when valid; use existing FidelityFX flow for new present-only defaults, visibly documented, without silently overwriting an existing F5 selection.

## Deliverables and limits

Implement exact-frame collection and diagnostics, truthful Daniel stage results, bounded x86 failure isolation, provider transition safety, F5 confidence policy, DRED and reproducible external capture tooling. Rebuild all seven Windows roles, rerun current production-body CPU/software GPU checks and the installer matrix, package with source identity and hashes, and update project memory. Never equate those tests with physical RX 9070 XT or game validation. Features without hardware acceptance remain experimental; do not claim all games are stable.

## Review focus

1. Two render frames overlap and PCL targets the older one: select its exact record, never the latest record's resources.
2. Host times out while it still owns shared resources: detach safely, never close/reuse in-flight buffers or accept a stale ACK.
3. Daniel throws before the dispatch or while recording: preserve actual stage/result validity, discard partial command lists, and keep input color.
4. F5 confidence fluctuates while motion is finite: use hysteresis/local fallback without repeated global resets or stale guides.
5. Provider transition, resize or shutdown overlaps Present: retain one owner, prevent concurrent destruction and preserve resource lifetime.

## Authorization and execution

The user's explicit instruction is to analyze and implement the report and release 1.02. Existing session authorization covers reversible code edits, isolated checkout, tests, packaging and project recovery checkpoints. No new feature brainstorming or additional confirmation is necessary. Independent implementation areas may run concurrently with exclusive file ownership; shared integration edits are coordinated by the root agent.
