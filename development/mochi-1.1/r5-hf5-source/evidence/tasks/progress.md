# SDD ledger — plan: docs/superpowers/plans/2026-11-29-hf5-guide-wait.md

## Identity

- Repo: /workspace/library-files/lemmylevni-r4-resume-20261128/source-r4-hotfix
- Branch: work/mochi-1.1-r5-hf5-guide-wait-20261129
- Product base: 06222f809475575e7edabd990bdbf56f089eaabc (sealed HF4)
- Plan commit / Task 1 BASE: c27204e (resolve full SHA from git)
- Evidence and delivery: /workspace/library-files/lemmylevni-r5-hf5-20261129
- Current task: 1, pending implementation. No build or broad workflow launched.

## Preflight

| Scope | Interface and requirement check | Finding |
|---|---|---|
| Task 1 internally | Snapshot wait uses existing 16 ms total grant and existing proof; new diagnostics use existing detail word; tests extract real code; core version change leaves HF4 runtime unchanged | Consistent |
| Task 1 / controller delivery | Task produces committed core source/tests; controller consumes frozen source for clean core build and full workflow, preserves runtime binary | Consistent; controller alone launches final build/workflow |
| Event lifetime / main ownership | Event is Context/snapshot-owned, retired only after existing full ownership proof; early guide completion never retires main consumer | Consistent; reviewed explicitly |

Ruling: Continue authorized repair after returned HF4 logs without another permission question — the user requested fixes and returned test evidence — any uncertain host subcall is instrumented rather than claimed fixed.

Ruling: Keep the existing isolated linked worktree and create a new HF5 branch — verified different git/common directories, no superproject, clean exact HF4 HEAD — HF4 commit and artifacts remain intact.

Ruling: Do not repeat the unchanged HF4 broad baseline — sealed HF4 has a clean 48/48 run and source identity was verified unchanged before branching — new RED tests and final committed full workflow cover the remaining concrete risk.

Ruling: One component task includes bounded guide observation, its diagnostics and current core identity — they share Context lifetime and the same CPU extraction fixtures — task review plus final branch review remain required.

Ruling: Existing authorization for private GitHub checkpoints and Notion project memory persists — publish only a new private checkpoint branch and append the exact repair/test result — no shared default-branch merge or messages to other people.

## Evidence already reviewed

- HF4 game session 11400839959937025, host 16188/game 14912.
- 31 complete active-NR FG windows: 3694 presents, 12 interpolated, 16 single, 3666 unprepared.
- 31/32 active-NR sampled exports pending, each completed=required-1.
- 135 IL3 submissions sampled: all actualPasses=1, motion=depth=1; 107 seed/reset rows are not 107 independent reset events.
- Terminal CoreGuides/GuidePrepare age172ms; identity coherent; no proof of a single blocked API, failed model build, device loss or VRAM exhaustion.
- F5 first Init is an untagged synchronous potential setting-transition path; actual final setting is unknown.

## Task and review record

- Task 1: pending dispatch.

- Task 1 implementer: /root/hf5_guide_fix; BASE c27204e480e72d4b8caf2f8210e4312306f1fb45; running.
- Evidence refinement: excluding the observed SDK-disabled span and both transition windows leaves 21 full active windows: 2514 presents,11 interpolated,15 single,2488 unprepared. Active-SDK guide snapshots:22 pending +1 ready.

Ruling: Include one existing telemetry label in OptiScaler/menu/MfgTelemetryMenu.h: `Kare/kılavuz tamamlanmasını bekleme` — completionWaited can now refer to the bounded snapshot path, so full-frame-only copy would misrepresent the measurement — cost if wrong is one reversible label edit; no ABI or extra state.

- Task 1 implemented at 5fc5292c068091ea2f38618b58526d76f52d329b; report reviewed by controller. 24/24 new and 50/50 existing Context checks passed; same HF4 baseline 19 behavior failures plus 5 expected controls. Initial fixture failures and ptrace/LSan limit are retained and explained. Task review dispatched to /root/hf5_task_review; build and broad workflow remain unstarted.

- Task 1 review: one Important, no Critical/Minor. RemainingMs floors elapsed milliseconds, allowing a 1 ms request with only 0.1 ms remaining after 15.9 ms. Reviewer actual-Context probe reproduced the requested-grant overrun; physical latency was not measured. Fix round 1/5 dispatched to the same implementer with fractional entry/setup cases and unchanged no-snapshot semantics.

- Task 1: fix round 1/5 (1 addressed, 0 open — fractional-millisecond remaining grants; commits 5fc5292..59b6e3f). Scoped review found no new breakage or out-of-scope observations.
- Task 1 COMPLETE at 59b6e3fafdfe567ba7519316fe1c5b5722b4ba91. No deferred minors. Whole-branch review is next; no broad workflow/build started.

- Whole-branch review: all 18 changed source files and seven external helpers inspected. Source 0 Critical/Important/Minor. One Important external-only publication checkpoint identity/hash guard is open and dispatched as the one final fix wave.

Ruling: Freeze approved source 59b6e3f and start the clean core build/full workflow while the external publication guard is repaired — the reviewer explicitly cleared the immutable source, and the repair cannot modify source or build runners — cost if wrong is discarded build/test time; ZIP/publication remain blocked until the external fix is independently cleared.

Ruling: Archive the fixed publication helper with the checkpoint — reproduction currently omits its own guard logic — cost if wrong is one extra private text artifact, no user DLL change.

- Final review fix wave: external publication checkpoint guard addressed, 18 focused expectations pass including 17 rejected invalid inputs; scoped re-review reports 0 Critical/Important/Minor and no out-of-scope observations. Source stays 59b6e3f. All final review findings closed; build/workflow still running.

- Final controller verification: frozen source59b6e3f, canonical source manifest67b0c5cd8decb52d455ed23ff1ad233fb793e00112c04beaf154df8dc5608af5. All48 workflow groups passed; clean core283COMPILED/0CACHED; source unchanged before/after. Core PE export names/ordinals and import module sets match HF4. Actual VERSIONINFO file10.0.0.1/product1.1.0.5 matches HF4. Runtime unchangedSHA2126769905d75623e48ff7f77bae0f5c59c64743bd4aec021486855fe6e88154. One-DLL ZIP content/CRC/SHA verified.

- Final-review declined boundaries adjudicated: build/workflow/PE/ZIP now verified; physical Windows/D3D12 timing and game acceptance remain explicitly pending;172ms GuidePrepare root call remains unknown; no leak-scan claim under the documented ptrace limitation. Private upload and immutable remote byte verification are controller delivery steps next.

Ruling: Preserve the completed task workspace in the evidence archive and keep the source branch — unique review/fix evidence must remain recoverable and no default-branch merge was requested — cost if wrong is extra private text storage, with no product behavior change.
