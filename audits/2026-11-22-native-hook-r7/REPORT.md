# Lemmylevni 2.3 — R7 independent native-hook evidence audit (2026-11-22)

**Scope:** Read-only verification of existing Windows Server 2025 / D3D12 WARP hook fixture evidence. No production files, installers, private model/host, or 2.3 active work branch were modified.

## Immutable identities / commands

- Production-source revision represented by frozen fixture: `3574073917ca1959bec3c1059cf21a4701663c08`. This is **not** the GitHub hosting commit.
- Hosted input/workflow commit at time of successful job: `8f315488fb5e6a9b92d2d6aed924e74291812199` (`work/lemmylevni-2.3-20261122`).
- [Native run 45037270559](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/45037270559), job [137253694665](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/45037270559/job/137253694665), **completed / success**, six scenarios at the end of the raw job.log.
- Read-only local replay command: `node audits/2026-11-22-native-hook-r7/verify-r7.mjs path/to/original-job.log`. It takes the **original unedited** job log downloaded from the above job. Requires Node.js, no dependency installation or network execution.
- Independent V8 in-session semantic check of the connector-returned raw log: **pass**, five intentional negative mutations rejected; semantic observations recorded below. This independent check **did not rerun Windows**. The checked-in Node replay source follows the same invariants but has **not been separately executed on the original raw job.log within a Node runtime**.

## Frozen observed results

| Scenario | EVENT count | DEBUG 821 warning count | READBACK records | raw Execute calls |
|---|---:|---:|---:|---:|
| native-binding | 310 | 12 | 1 | 5 |
| native-unknown | 573 | 15 | 3 | 8 |
| native-predicate | 561 | 15 | 3 | 8 |
| native-pass | 587 | 16 | 3 | 8 |
| native-suspend | 519 | 13 | 2 | 6 |
| native-reset-failure | 243 | 6 | 1 | 3 |
| **Total** | **2793** | **77** | **13** | **38** |

The Windows job also prints `{"passed": true, "cases": 10, "readbacks": 39, "texels": 5967}` for the existing native depth cases and `{"passed": true, "cases": 6, "texels": 1989}` for the newly added actual hook cases. These are separate categories; do not add their readback and texel figures without checking their scopes. For each of the six actual-hook cases: `debug-errors=0`, ordered `EVENT 0 ... N-1`, matching `END ... events=N` and `PASS`, at least one readback and texel-verification event, scenario-specific positive markers. For each logged API kind (`game-barrier`, `private-barrier`, `draw`, `indexed`, `execute`, `reset`, `predicate`, `begin`, `end`), the aggregate `original-enter` count equals `raw` count and equals `original-leaf + original-return` counts. This aggregation correctly tolerates debug layer's **distinct COM objects** and inner forwarding; it does not collapse objects into one counter.

Negative controls rejected by the independent semantic checker: disrupted event numbering, removal of raw execute forwards, omission of the predicate-veto marker, nonzero serious debug counter, and mismatched `END` event count (**5/5**). These controls are offline mutations of parsed evidence, not Windows crashes or GPU faults. The original Windows log remains unchanged; logged D3D12 `DEBUG id=821 severity=2` optimize-clear performance warnings were counted (77), **not deleted or mislabeled as corruption**.

## Precise acceptance boundary / next actionable gate

This validates the six **fixture actual-callback paths** on D3D12 WARP, not complete native game `ExecuteCommandLists` coverage, nor the real user's Windows 11 / RX 9070 XT / unchanged private NeuralHub host-model / physical output. Native VulkanFG and full provider/overlay/installer acceptance remain separate. Source 3574073 is not a frozen 2.3 final release. Existing R6 and R5 checks from candidate.4 cannot be silently credited to different 2.3 source.

Native code-owner controller continues work on Vulkan overlay failed-submit/device loss and integrated freeze/build/install; this R7 branch is intentionally audit-only and unmerged. Neither old Windows WARP tests nor the 300-second synthetic game-loop were rerun just to increase counts.

Evidence: original raw GitHub Actions job log at the job link above, plus this report and [the executable offline validator](./verify-r7.mjs). If the source log cannot be acquired, the offline replay cannot be claimed as performed.