# SDD ledger — plan: docs/superpowers/plans/2026-11-21-fg-rollback.md

Base product: 6746634143d6690866a6d5a352a854d1686fe65a. Plan/spec commit: f4277df (corrects initial d8fef21).

Pre-flight: one coupled transaction task; queue ownership restored by the host switch and immutable XeFG state preserved by failed destruction must refer to the same original SDK context and swapchain. No independent product feature additions.

| Task/interface | Produces / consumes | Result |
| --- | --- | --- |
| Task 1 internal consistency | Host rollback consumes the receipt and XeFG retirement outcome it produces | CPU evidence must include production consumers; separate mock-only checks insufficient. |
| Task 1 → final verification | Frozen source commit consumed by CPU runner/cross-build/replay | Commit only after targeted regressions pass, then no source mutations during final runs. |

Ruling: Create a fresh linked worktree from the immutable delivered product even though its prior checkout is already linked — preserving previous candidate/W1 work is necessary; cost is one extra local checkout, no changed main or delivered files.
Ruling: Proceed under Mustafa's repeated continuation/stabilization authorization without a new plan approval — this is a bounded bug fix in existing behavior, not a new feature or release. A mistaken scope choice would be revertible on the isolated branch.
Ruling: Defer the separately noticed XeSS parameter mapping questions — SDK-version semantics are unproven and unrelated to this transactional failure; no settings or rendering-quality change in this task.
Ruling: Intel official XeSS-FG guide does not guarantee resumability after an actual failed SDK Destroy. Correct the initial design: only a refusal before SDK Destroy may regain `Kept`; an actual negative/uncertain SDK result must retain the old owner and use existing terminal native fallback, regardless of a successful pointer query. Cost: an SDK-damaged session cannot resume FG until restart, but the old design could reuse partially destroyed resources. https://github.com/intel/xess/blob/main/doc/xess_fg_developer_guide_english.md#Error-Handling

Task 1: implemented, pending independent task review; implementer /root/audit_present_lifecycle; BASE f4277df; HEAD b784b909d5d9c57f4d7b719d990e175b2e5a69cc. Reviewer /root/fg_task_review. Six semantic regressions failed before correction; targeted final runs pass. Full frozen CPU/core verification remains pending.

Evidence note: The first host green attempt exposed a test fake that claimed restorability without a live SDK proxy; the fake was aligned with the production precondition. A separate legacy forwarding fixture compile failure was confirmed on unchanged 6746634 before its fixture-only glue repair. Raw failed attempts remain in the evidence directory.

Task 1: task review Needs fixes. Important: recovered COM alias is not rebound in provider; unsafe retained contexts remain reusable through creation/admission; failed reactivation can still report Kept. Fix round 1/5 assigned to original implementer, FIX_BASE b784b909d5d9c57f4d7b719d990e175b2e5a69cc.
Task 1: minor (deferred): existing nonblocking generated-fixture unused nativeSourceLease compiler warning, outside changed production behavior; final reviewer must triage.
Task 1: minor test-coverage observation: prior ResizeBuffers1 array repeats one queue instead of two distinct queues.
Ruling: Strengthen the queued-per-buffer test in the same fix wave to use two distinct previous presentation queues because the plan explicitly promises retention of every such queue. This validates the ownership transaction already being repaired, without adding product behavior; cost is a small extra fixture branch and targeted test.
Ruling: Allow a second strong owner of the SAME captured QueueIdleSet while hook restoration and provider activation are qualified, so a late activation failure retains exact queue ownership after reattachment. This must not add a swapchain COM ref across SDK Destroy. Preserve partial-startup cleanup retry only when successful Destroy is acknowledged before any fresh allocation/init; a formerly-ready uncertain context rejects creation until explicit cleanup. Cost: slightly more lifetime bookkeeping; tests must verify no lost queues, unwanted reference retention on successful Kept, or unsafe old-handle reuse.

Task 1: fix round 1/5 complete (3 Important addressed, 0 open; two-distinct-queue requirement also verified), commits b784b90..3e56ce1. Independent scoped re-review found no new Critical/Important issue. Task1 accepted. Final source frozen at 3e56ce191fc5074edeb93c353f363c4e4c62e69f / tree 306c90da5574691e19d32a4e55ccb891b56d6d0b. Full CPU/core validation and whole-branch review pending.

Final review at3e56ce1: Changes required, three Important findings. Public factory/native hook quarantine bypass (including implicit cleanup and reentry); sibling COM interface bypasses resize queue capture/wait; post-deactivation detach/wait rejection can falsely report Kept if restart fails. Core PE passed on3e56ce1; CPU still completing. These receipts describe a superseded candidate and cannot approve the final corrected source. One complete final-review fix wave assigned to original implementer after frozen jobs end.
Ruling: Extend the narrow patch into the IFGFeature_Dx12 public factory boundary and its native FGHooks callers because composed production probes proved the internal-only XeFG guard can be bypassed. Keep other providers behavior-compatible. Cost: a wider internal interface/call-site check and a required new frozen CPU/core run; no public SDK ABI, settings or product release change.
Ruling: Correct the earlier preflight preservation instruction: only a refusal that never changed provider activity is untouched preflight. If the transition actually disabled previously active XeFG, every Kept exit must verify reactivation, including Detours refusal and later wait failure. Cost: a failed recovery enters native fallback and retains unsafe dependencies rather than advertising a working old FG session.

Frozen3e56ce1 runs closed: core passed, CPU18/19 (legacy swapchain_hooks_140 fixture lacks new identity globals/helper). Source unchanged and clean for both. Prior source payload moved to attempts/3e56ce1/source; evidence retained. Original implementer given GO for all final findings plus fixture integration repair.

Final fix wave implemented and targeted green at e368017c0876ccfa72c44d66c7bb3d616878e2a9 / tree6b0f748f3086931a07e12a0015e2149c8de87fa0; six covering commands passed. Fresh source freeze, fullCPU/core and scoped final rereview running without checkout mutation.

Scoped final rereview ate368017: all3 previous Important findings addressed, one NEW Important regression from guard ordering: a confirmed independent HWND no longer receives normal E_NOINTERFACE/native routing while game proxy is quarantined. Actual production classifier probe compared3e vs e368. Frozen e368 jobs still active; original implementer preparing read-only until GO.
Ruling: Perform one narrow follow-up to restore the existing verified-secondary-window routing before provider quarantine refusal, while denying active/replacement HWND operations. This fixes an introduced observable regression; leaving it open would not complete the authorized stabilization. Cost: a small ordering/test change, scoped re-review and fresh final CPU/core evidence after the current frozen jobs. No further broad audit is authorized by this follow-up.

Frozen e368 runs closed: core passed, CPU18/19 (step04 sliced bridge fixture lacks CanEnterSwapchainFactory; inspect after ordering change). Source unchanged/clean. Follow-up GO sent to original implementer; prior payload/evidence preserved.

Narrow secondary-window correction committed87b0117996af4d554af94d0f34100e7b149f07fc / tree0af5dbe7974e2de4829b6801996bbb666042caa4. Targeted38lifecycle/19bridge/31host green. Fresh freeze + final scoped review + fullCPU/core running, checkout must not mutate.

Final narrow review approved87b0117996af4d554af94d0f34100e7b149f07fc / tree0af5dbe7974e2de4829b6801996bbb666042caa4: all Important findings closed, no new fix-local defect. Existing nonblocking fixture warning remains Minor. Fresh CPU/core still in progress. Independent final source bundle+patch replay/fsck passed.

Final acceptance closed at87b0117996af4d554af94d0f34100e7b149f07fc / tree0af5dbe7974e2de4829b6801996bbb666042caa4: full CPU19/19 and full clean core279TUs passed on unchanged clean source; x64 PE32+ DLL independently inspected; all CPU script/log and console hashes verified. Independent reviewer reconciled gates in final-acceptance-review.md, no open Critical/Important findings. Bundle and patch independently restore the exact target. Source remains on isolated stabilization branch. Hardware/Windows product/game/private Daniel acceptance remains open; LeakSanitizer disabled. Private source checkpoint and evidence delivery pending.
