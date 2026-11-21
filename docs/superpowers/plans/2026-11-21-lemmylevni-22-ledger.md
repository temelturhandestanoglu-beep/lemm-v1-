# Lemmylevni 2.2 execution record

## Source and authorization

The immutable 2.1.0-recovery.1 base is `49b8f907420b9a9226ffa72c8ba481f60d01c7e3`. The 2.2 release is developed on `release/2.2.0`, using separate worktrees for independent features. The user authorized implementation, a local release ZIP, full source and private project-memory updates. The release label is **2.2.0 candidate.1**.

## Completed task gates

| Task | Reviewed feature head | Outcome |
| --- | --- | --- |
| Mochizuki idle release | `80233bf61d877080461704872acc7ccbc28319df` | Two review fix rounds closed; source and quality passed. |
| XeSS supplied inputs and ownership | `1de405b1c1ba6dbfa00c864ad39536a374bf371d` | Three review fix rounds closed; source and quality passed. |
| Turkish runtime status | `878c1a97c03bf3520f4d5dfdc8b888dc6c1aedd1` | Two review fix rounds closed; source and quality passed. |
| Release identity and packaging gates | `6ceddeda62c3ac90e841f1f4b271390181ff8435` | Initial blocking findings closed. The CRLF follow-up `65b8a0a980ea5bc78fed1f66185c487ef4ee705b` passed its focused checks and is included for final review. |

All feature changes are integrated. The root merge retained the owner-bound NR cache, timestamp and route fields, member invalidation, allocation-free clearing and the worker's ownership rules. The shared test fixture now compiles the complete real settings producer and observation cache. The Visual Studio project and filters register the new headers. Four inherited unclosed filter entries were repaired after reproducing the XML error in the unchanged 2.1 base.

The integrated workflow has **19 executable steps**, including NR lifetime/queue admission, XeSS input/ownership/provider routing and runtime-status checks. Task-specific focused CPU tests and selected Windows translation units have passed. Full final-source workflow, six PE builds, sealed installer matrices and source-archive restoration are pending until the final review and source freeze. No final package completion is asserted by this checkpoint.

## Decisions and consequences

1. **Same-call Unreal inputs.** Automatic scene-depth capture is excluded because same-frame/view identity was not proven. Only suitable resources supplied in the same XeSS Execute may alter motion flags and scale. Games that omit those inputs receive no new inferred depth.
2. **Completion before NR destruction.** Ten seconds is eligibility, not GPU completion. Every tracked D3D12 consumer and Vulkan operation must be proven complete outside the frame locks. Missing proof, an unknown command list or more than eight queues retains the exact session and its references. Reusing that NR backend then requires a game restart.
3. **Worker and module ownership.** A worker holds the host module and exclusive session lease. Teardown cannot discard queue evidence. State publication uses atomics; memory-pressure failure in text formatting cannot interrupt ownership completion. The cost is explicit quarantine when a safe handoff cannot be established.
4. **Observed status.** Settings, successful submission, GPU completion and physical display are distinct. Pre-SR observations require matching current owner/route/model and freshness. Unprovable FinalImage ownership yields historical information and unknown current fields. This intentionally provides less information where evidence is absent.
5. **Provider-created handle identity.** D3D12 Evaluate and Release use the provider and pointer recorded by public Create, not numeric ID ranges. Caller-owned storage is reserved during backend Init and retained on failed retirement. This changes admission of handles that were never created through the supported public route; existing local callers and private native pairs were checked separately.
6. **Existing behavior and dependencies.** F5/FG ownership, user settings, private model files and pinned third-party artifacts are preserved. The optional Mochizuki function adds ordinal8 and retains the previous seven names/ordinals. Broad ProtectMemory, NVIDIA F5Low and carryTrust shader changes are outside this release.
7. **Parallel work, serialized integration.** Features were implemented in isolated worktrees and cherry-picked in order. Shared seams are checked by integration tests and a whole-branch reviewer. Source, binaries, CPU logs, installer proof and source archive must bind to one final clean commit; early diagnostic builds cannot be used for delivery.
8. **Baseline evidence and hardware claims.** Existing 2.1 evidence belongs only to its unchanged source. All final 2.2 release gates are rerun after freezing. CPU and cross-build results do not establish Windows gameplay, RX9070XT performance, VRAM savings or private Daniel runtime behavior. Those remain unmeasured.
9. **Recovery provenance.** This is a new 2.2 product built from the verified recovery base. The original private 2.1 Git tree was not fully recovered. The two unavailable diagnostic GLSL sources remain documented as retained verified SPIR-V headers.

## Final review checkpoint

The whole-branch review of `9c5499e8ffd3cbe6ebca6a98c52f8aed838ed348` found three Important issues. The consolidated fixes timestamp initial Warm/Unsupported registrations, bind current work to a runtime observation strictly after the last re-enable, and verify all six shipped build reports and the CPU result against their canonical reports. Focused regressions cover a fresh host publication of an old runtime job, owner/route isolation, and re-sealed missing or altered evidence copies. The independent scoped re-review of `1447d7077e0b90d600c2831bea0be12390f4fd28` passed requirements and code quality with all three findings addressed and no new findings. Its identical source tree was integrated as `264381f` before this documentation-only checkpoint. The frozen-source workflow, six PE builds, installer matrices and final delivery verification are the remaining release gates; their actual results belong in the final evidence archive.

The detailed RED/GREEN commands, task review outcomes, integration records and final results are supplied in the separate test-evidence archive. The private project record will receive the actual final revision, artifact identifiers and limitations after delivery validation.

## Full-workflow fixture correction

The first frozen source `0e6a0b65825a8649fb7495a30d7131c04caf2ea0` built all six Windows PE roles and restored its complete source archive successfully. Its 19-step CPU run found two environment omissions (LeakSanitizer under ptrace and the pinned PowerShell directory missing from PATH) and one test-fixture integration defect. Two historical Present fixtures extracted the real SubmitOwnLists body without its new idle-queue dependencies. Test-only fix `eb89aa0a4e9b6254f18e7f9cb67a6a9cdce560ba` now extracts the real ownership fields and TrackIdleQueue/ClearIdleQueues methods and strengthens partial-submission assertions. The complete affected steps 04 and 06 passed, and a scoped independent review accepted the fix. The complete step 14 passed with pinned PowerShell on PATH. Production sources were unchanged by this correction.

The earlier build/source artifacts and failed CPU run are retained as an earlier attempt, not accepted as final delivery. A new clean source freeze is required, followed by all six fresh PE builds and the complete 19-step CPU run with both ASAN_OPTIONS and LSAN_OPTIONS set to detect_leaks=0. Address/undefined-behavior instrumentation remains enabled where the tests request it; leak detection is not claimed. The final externally recorded build, CPU, installer and archive receipts determine release acceptance without modifying the frozen source afterward.
