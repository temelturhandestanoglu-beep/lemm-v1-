# Simulation execution ledger

Base production 0682aaf702b94386e37fbe94720b37cd69c7f7ad, design f0403f8, reviewed contract dcf9d46. Source work is isolated on simulation/game-loop-20261121. Existing CPU 13/13 and core build passed on exact production base; not repeated during setup.

## Preflight table

| Tasks | Producer / consumer contract | Finding and ruling |
| --- | --- | --- |
| 1 | Native driver and independent oracle, exact Git source capture | Feasible using existing WARP fixture; design review fixes incorporated. No real native result yet. |
| 2 | Production timeline simulation, deterministic trace and JSON | Feasible; target Common/Dispatch, real ring if practical, PresentedRate. Virtual clock must remain explicitly virtual. |
| 3 | CI consumes Task 1 generated text payload and oracle | Root owns remote writes and wrapper. Task 1 reports interface changes before publishing. Source-only payload; selected production files must match baseline. |
| 4 | Report and continuation consume Task 2/3 immutable evidence | Failures remain visible. Scope and source IDs required. No physical display or product acceptance inference. |
| 1 / 2 | No shared modified files; both consume baseline Git objects | Independent worktrees and nonoverlapping directories allow parallel implementation. Root integrates reviewed commits. |
| 1 / 3 | prepare.py -> sources/manifest; run-native.ps1 -> evidence; verify.py consumes it | Exact flags specified in plan. Agent informs root if adapting interfaces. Root adds transport only. |
| 2 / 4 | results.json / trace / source IDs -> report | No simulated FPS presented as hardware measurements. |
| 3 / 4 | Actual Windows run identity / raw logs / hashes -> report and checkpoint | Native pass requires completed CI; compilation alone insufficient. |

Ruling: execute without renewed human design approval — user explicitly requested execution and existing private source/test CI authorization persists — a wrong implementation choice costs reversible test-code rework only.

Ruling: parallel Task 1 and Task 2 in separate worktrees — developer directs independent delegation and directories do not overlap — integration remains root-owned and independent review required.

Ruling: Evaluate failure is process-global, unlike swapchain retirement — exact production DanielEvaluationHealth semantics and independent design review — using a per-chain reset would hide the real behavior, so it is forbidden.

Ruling: private source-only GitHub branch creation/CI and existing Notion/automation updates are within prior authorization — no product ZIP, release, private host/model or main-branch change — publication acceptance stays false.

## Status

- Design review: complete; 5 concrete contracts incorporated, report /workspace/scratch/3c3b899aa66a/simulation-design-review.md.
- Task 1: ready for fresh implementer, no native execution claimed.
- Task 2: ready for fresh implementer.
- Task 3: root prepares CI transport while implementation proceeds.
- Task 4: existing automation prompt updated with active task. Other controller's separate game evidence gate commit 6cfbf62 is preserved and not silently merged.

## CI transport review and validation

Task 3 transport source commits: 66e2c10, dfac7f6, 1505509, 8de6643. Independent sim_transport_review found .inl exclusion, untracked generator identity risk and missing early smoke checkpoint; fixed. It then reproduced relative output deletion under temporary cwd; fixed and isolated absolute/relative probes both passed. No open blocker in reviewed transport. Native actual CI is still pending.

Focused tests: test_transport.py 6/6 exit0; 8 PowerShell workflow run blocks parsed with pwsh7.4.6 exit0. Source preparation now runs committed native sources from fresh Git-object snapshot. Smoke5min,soak8min plus verifier/export caps reserve within20min workflow. Early smoke channel differs from final transport. Root-owned upload preparation accepts only ci/game-simulation/, ci/game-simulation-tools/ and one dedicated workflow path. Inherited product build is path-filtered to OptiScaler/external/third_party/tools/packaging; new CI payload changes none. Publishing workflow is dispatch-only and will not be invoked.

Remaining acceptance: native build and actual Windows job, complete connector log restore, compare returned runner commit/run IDs and payload bytes with pre-dispatch manifest, semantic verifier GREEN and rehashed-corruption RED.

Ruling: root is Task 3 implementer as planned; independent transport reviewer checks root changes and fixes — no Task 1/2 implementation is edited by the controller — remaining interface mismatch can still cost a failed private CI attempt, retained as evidence.

## Task reviews

Task2 implementer591d59c integrated219e213, independent review spec+qualityPASS, no blockers. Root integratedseed21 producedsame162events/17065000virtualus/SHAe0c5679b... asprimary,ASan/UBSanexit0. Oldunrelatedsuiteattemptwasinterruptedanditsfailuresremainrecorded;noall-suitepassclaim.

Task1 f2628f3 integratedcb25d17. Independent review foundP1 timeconsistency/idlepadding andP2 flipbufferprogress oracleholes with3complete rehashedtrace repros; driverrealAPI/sourcecapturepassedreview. CIhasnotbeenpublishedorstarted.

Ruling: requirecontinuous50ms-targetsession evidence beyondtheoldloose60sprogressrule — reviewerproved7groupswith50sidlescouldpass300s — thiswasplan-insufficientagainstusergame-likeintent. Requireper-groupserialduration/eventbounds andboundedidleversustargetwithOSslack;allowmeasuredWARPworktoexceed50mswithoutinventingAMD/FPSfloors. Too-tightOSslackcanfailanoisyCIattempt;preservefailureanddiagnose,insteadofclaimingrealgameacceptance.

Task1fixround1/5 dispatchedoriginalimplementerforP1/P2;freshscopedreviewplanned.

Task1fixround1/5 complete:2addressed0open;commitf2628f3..45346c4(root4d73d96),freshscopedreviewclean;9testsrootexit0. NativeCIr1dispatchedonhosting8a8bcb84d1d1bfe285e4d5ffa23a27b2df7e1b13,run44853682549;source4d73d967b7e3ce6f9bf1a6311bcfab936ac890bb,production0682aaf. Remote45newfiles271582byteshash/size/modeverified,9090oldblobfilespreserved. No productworkflowtriggerobservedinbranchruns.

## Actual Windows R1 and corrective R2 preparation

R1 failed: early/injected child exits 0, healthy game child exit 2173; no timeout, no captured stderr, soak skipped. Restored 20 text evidence files (2,146,997 bytes), runner/payload/native manifest bytes bound to the dispatched source. Log SHA-256 13c485a3d9c1669deda416de89b18ba0780246afeccf58750bcc3798e366e863. Partial healthy record has 5 real WARP images, 4 full P3 captures and 2 completed groups; this is not a profile pass. Last durable group ends at 222093 us, before the first resize call in source order; buffered logging prevents locating the terminating operation. Exit 2173 cause remains unknown.

Ruling: retain R1 intact and add immediate diagnostics, plus the missing post-Present same-queue fence before ResizeBuffers. The fence follows the documented D3D12 resize lifecycle; this does not prove it caused R1. Fresh review of candidate 8a36d78 (root7346657) found two issues: final debug sampling precedes all Chain releases, and smoke wrapperUs includes diagnostic I/O. Original implementer is correcting both before R2 dispatch. Production/verifier contracts remain unchanged.

Task4 report builder298a8d9 integratedd74cc68. Fresh review requires frozen-manifest identity binding, type-exact hosted receipts, atomic output publication, explicit synthetic NGX labels and exact GitHub repository/run URL binding. Original implementer dispatched for these five scoped corrections. Actual failed R1 correctly produces no report. Full Windows report still awaits passing smoke and sustained profiles.

Native R2 final candidate54a4a8e integrated386b719. Both scoped findings closed by sim-native-rereview-3; all19committedfixtureinputs and20productioncaptures independently verified. Hosting2e5f6460fcc3022a8a75e6ad75d0ba36aa3d7faf, run44855113255/job136695373644 failed with game exit2173. 26textfiles11,579,279bytes restored, logSHAe9a2b6f1321065acd4d88a7718267c184a8bd4b7a7af632c5e6b06e4696f8415. Actual Windows messages now identify D3D12 ERROR id921: final release while GPU operations remain in flight. Both resize paths,2x–6x groups,10fullcaptures and25images verified through7groups; oracle stops at missing A retire. Soak skipped. The owned fixture's retirement path must drain its final Present before releasing resources; production remains untouched. R1 cause is still unknown. Original native implementer preparing scoped R3 correction.

Task4 report fix eb69054 integrated1a94e0c. Independent scoped re-review closed all5findings, no newP1/P2. Six focused regressions pass. TrueR1 andR2 each rejected by exact frozen verifier and manifest with no output. Real success report and browser visualQA remain pending; browser previously blocked by environment socket EPERM.

## Completed R3 and final review

R3 source dc62920a5bff8eb5d5e53869b7fcd6869f4c7ed6, hosting fa13bd844514fdb43e6a4f6bd80723ad7127a54f, run44855582967/job136696879053 SUCCESS. All4children exit0, no timeout. Both native hosted verifiers and both exports succeeded. Restored37UTF8files23,814,331bytes; logSHA67b8185ad3570f25cf994725bfae4e005f70b2dd997900c76b7260d0e13549de. All runner/source/hosting identities matched and hosted receipts matched local originals except the explicit PE locallyRehashed flag. No PE transferred. Real smoke8healthy groups29images10captures, A-retire then B4x, bothresize/minimize/probes accepted. Soak4205groups,16820images,12615synthetic outputs,300054716us span; each2x–6x841groups. Four rehashed semantic mutations rejected.

Fresh whole-branch review found one P2: individual Present durations could exceed their local event window while remaining below group work. One fix wave423e4da(rootb529ffa) added serial earliest-feasible call completion bound and a separate current-oracle report audit. Native11/11, old actualR2 mutation RED/currentGREEN, actualR3 negative report rejected withoutoutput. Original frozen verifier/manifest/receipt unchanged. All16855imagePresents in4cases passed new offline audit, codeSHAd36bba0146fa7f208b39f1378eac1dd0bc9f0f013206b77e7a78decce2359092. Reviewer independently reproduced this. Follow-on scope annotationa1a1772(root6385cc5) reviewed; no remaining important source/test blocker.

Ruling: do not rerun identical native driver merely for the offline timing verifier repair — original raw R3 bytes and both old/new code hashes are retained and all actual calls pass the strengthened audit — if this separation is misunderstood, it could falsely attribute the newer oracle to the original hosted job; report records the two identities separately.

Ruling: retain R3 as a completed frame/pacing simulation with an explicit DXGI diagnostic boundary — final queues held1024messages, discarded count not recorded, registered liveD3D12 callback saw no severe errors — no claim of lossless zeroDXGIerrors. Concrete next scheduled work is severe-message storage filtering plus discarded counters. The cost is that a transient DXGI-only error outside retained messages cannot be excluded. Real hardware/private-host/game acceptance and product release remain open.

Root actual report rebuilt at simulation-native-r3/report; HTMLSHAaf55123cc2aaeb22a33e7ae08bb0e15985620b67146122e3a365bffae8e279e7, JSONSHAce93814136b9ee40eecba09df96ba8c98be86ad026f5a05a6701e9c9f16f4364. Ten PNGs preserve all original P3RGBbytes. Browser layout not observed dueAF_UNIXEPERM. Final source a859818e466670a526d043bd8ad7ba9f645f7569/tree972887c0a4e42d395cd4ec371de1cf292b003272,8610files. Source-checkpoint contains33commits and independently replays from baseline-only archive; every fileSHA/mode and fsck passed. Production remains byte-identical to0682aaf. Remote checkpoint and Notion/automation delivery are controller's final external steps.
