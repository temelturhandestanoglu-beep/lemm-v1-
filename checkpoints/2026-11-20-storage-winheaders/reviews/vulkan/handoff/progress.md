# SDD ledger — plan: docs/superpowers/plans/2026-11-20-vulkan-query.md

Base: a7629f2a347b798b859a03c217f78bda9efd4131
Branch: stabilization/vulkan-query-20

Pre-flight: one integrated task; shared QueryVersionsVulkan signature and null/valid descriptor semantics verified across menu and InitFFX callers.

Ruling: parent owns commit, integration and final full gates; this child edits only the four approved production files plus focused tests/design/plan and evidence. No additional worktree automation copied from cloud skill — explicit parent-selected worktree and evidence path used.

Ruling: explicit selection uses real CustomOptional::value_as_chosen().has_value(), never has_value() alone. Unset and volatile-only default remain default. Existing IsInited early return preserves a live initialized feature.

Task 1: in progress — design approved, source/config ownership traced, no production edits yet. Next: write real-body harness and record behavior RED on frozen base.

Task 1: RED observed on frozen a762 after successful compilation: 7/34 pass, 27 behavior assertions fail. GREEN: 34/34; actual upstream compatibility regression: 30/30. Both ASan/UBSan; no Windows/GPU runtime claim.

Ruling: root will run full clean core/NR/host/proxy and CPU workflow on the committed integrated source; no duplicate translation-unit build here. Current dirty branch cannot pass run_cpu.py committed-byte identity gate and is not represented as a full-workflow pass.

Ruling: focused test now derives query declaration from the production header and driver-cache cases call the real EnsureVersionsVulkan before real InitFFX; final RED/GREEN results were rerun with those stronger boundaries.

Review pending. Worktree frozen at review-manifest.json; four production files + workflow + two tests + design/plan. Separate workflow step yields 12 steps here, 13 after storage integration.

First independent review completed by /root/upstream_release_check/vulkan_query_review. Review and first manifest remain unchanged. Verdict: with fixes; one important failed-refresh/retry identity loss, repeated negative menu global spoof scope, and permissive effect-type test oracle. The reviewer additionally verified save/reload index drift but initially treated it as the prior design boundary.

Root ruling: successful explicit-ID remap must use normal assignment so the current index is saved. The earlier volatile-only expectation was not a user requirement. Missing-ID fallback, initial bounds clamp and unset/volatile defaults remain temporary. This is the existing numeric INI contract, not stable provider-ID persistence across future catalog-order changes; the legacy index-0/auto representation remains.

Root ruling: close all findings in one narrow correction pass; use last-complete metadata snapshot/restore for failed refresh, with no CreateContext on failure. No production files beyond the four approved files. Final independent review must compare final hashes. Root will trigger that reviewer after implementer yields its concurrency slot.

Correction RED: production compiled successfully, 30/38 PASS and 8 behavior assertions FAIL. New cases demonstrated repeated menu scope, wrong saved index, and lost last complete metadata on failed refresh. Evidence: continuation20/vulkan-query-review-red/results.json.

Correction GREEN: 38/38 PASS with ASan/UBSan; upstream regression 30/30 PASS. Snapshot restores previous complete ID/name pairs only when the fresh query has no usable catalog and returns false without context creation. Reordered retry and a new user selection between attempts both select their intended ID. Explicit remap save/reload uses real CustomOptional::value_for_config and set_from_config. Evidence: continuation20/vulkan-query-review-green/results.json and vulkan-query-review-upstream-regression/results.json.

Minor 1 decision: retain global spoof scope for the first metadata-only driver discovery. FSR4DriverDll::Load primes UpdateFfxApiProvider before GetProvider's inner scope. A menu-only driverMetadataTried flag suppresses repeated negative menu work; the provider already has permanent negative init caching. InitFFX always performs a fresh live-device query and never consults that flag.

Minor 2 decision: the SDK boundary compares createDescType with one exact expected effect per case (UPSCALE for upscaler, FRAMEGENERATION for FG). Both generated-copy mutation probes passed: each wrong-effect change failed with the exact effect assertion. Copies are outside the worktree; these are oracle checks, not vendor/GPU runs.

Declined/outside this patch: module VersionVk metadata path and SDK/proxy upgrade; global device lifetime tracking, concurrent/multi-device State redesign; unsupported-driver auto-selection, duplicate-provider IDs and FG identity selection policy; vendor memory writes that violate the declared count/layout contract; existing context pNext lifetime/provider device table redesign; private Daniel/host/models or package/release operations. Root owns integrated clean builds, committed-source CPU workflow, and any real Windows/GPU acceptance evidence. These are not claimed complete by this child.

Handoff: final-manifest.json pins all nine production/test/doc/workflow files. No commit made. Initial review, baseline RED/GREEN and correction RED remain preserved. Worktree is frozen for root-triggered final closure review; full integrated workflow is not claimed passed here.

First closure review: prior three findings closed and 38/38 independent run passed, but approved=false due a new material regression. A second InitFFX promoted an already-volatile fallback to a persistent numeric choice. Saved missing-ID index 1 and invalid index 8 became auto. Numeric chosen/effective equality cannot distinguish explicit 0 from volatile fallback 0 after ID loss.

Root authorized a fifth production file, Config.h, solely for `constexpr bool has_volatile_value() const noexcept { return _volatile; }`. No fields, constructor, serialization or layout changes. InitFFX captures this provenance before refresh; found-ID remap uses normal assignment only for an already non-volatile explicit effective value, and set_volatile_value otherwise. New user operator= assignments still clear volatility.

Before changing production, four behavior cases were added against real CustomOptional and unchanged production extraction. RED compiled successfully: 39/42 PASS, 3 FAIL (repeated missing-ID init/save, repeated invalid-index init/save, and same-zero fallback followed by catalog reorder). The new explicit-user-assignment-after-fallback control already passed. Evidence: continuation20/vulkan-query-provenance-red/results.json.

Provenance correction GREEN: 42/42 PASS with ASan/UBSan. Existing real CustomOptional pending/current H026 regression compiled and ran with exit 0. The prior effect-oracle and upstream regressions remain historical evidence; no full or duplicate integration gates were run. Root retains full gate ownership.

Prior FINAL-REVIEW, review identity, final manifest and final patch/handoff were copied byte-for-byte to round1 historical names before replacement. round1-history.json records exact SHA-256 values. Updated spec/plan scope is five production files, ten total changed files. The next final-manifest.json supersedes the nine-file manifest only for the new pending final review; it does not claim approval.
