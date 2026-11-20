# S11 review fix pass

Independent review inspected S10 `c6f254e` through initial S11 `416fa13` and found one critical and four important defects. The initial S11 candidate is superseded by this fix pass. Raw review and red/green witnesses are in the delivery evidence.

| Finding | Correction | Behavioral regression |
| --- | --- | --- |
| Nonblocking Present reacquires its own FG mutex through final-image preparation | Forward the exact provider lease to Menu; public EvaluateState owns its guard, EvaluateStateUnderLock retains the caller's lease, including fgChanged | menu_lease fg-on-changed/fg-off and ordinary evaluation; real OwnedMutex and production state bodies |
| Menu FG disable releases copies after failed off | Require successful full off before copies; retry pending disable while locally inactive | pending_retirement evaluate-disable-retry and evaluate-busy-disable-retry |
| Successful fallback off is reported as successful on/Dispatch | Block native-failed Dispatch before constants, preserve guide ownership, and return false from blocked on requests | dispatch_options native-failure-before-options and native-failure-during-guide-recovery |
| Public FFX/FSR3 destroy/replacement drops checked retirement | Add a legacy-compatible checked provider adapter and a result-bearing DLSSG override; keep existing handle, token/generation and input state on refusal | capi_retirement six complete-create/destroy cases: rejected destroy/replacement retry plus stale-owner controls for each API |
| Overlay retirement HRESULT ignored | Propagate cleanup failure before releasing FG helpers or SDK shutdown | pending_retirement menu-shutdown-retry and menu-swapchain-retry |

The five focused groups contain 10 + 12 + 16 + 3 + 6 named cases. These use real production bodies with documented SDK/graphics boundaries; they are not native Windows or vendor-GPU acceptance. Existing ANR guide, Common options/presentation/cache, token handoff and FFX/FSR3 adapter compatibility tests were also run. A legacy text assertion that required the old unsafe owner-label condition was removed; actual-thread admission tests now cover that contract. One fixture initially needed its new menu-failure reset name qualified; the corrected compatibility run passed, and the first failure is retained.

## Scope decisions

- Exact first natural Present / compute-ready / native Evaluate ordering and displayed generated frames remain unverified. No generic Success, ABI test or cross-build is labeled real Daniel MFG acceptance.
- The nonblocking claim concerns the guarded internal FG admission. Full wrapper/SDK/GPU timing, every callback order and all application bookkeeping are not proven by a composed CPU test.
- Destructor quarantine retains the five helper owners covered by the existing pattern. Universal base-class COM lifetime or GPU use-after-free freedom is not claimed; existing base queue/fence retirement remains in effect.
- The prior cache policy for an ambiguous mutation epoch after a fresh successful SDK setter is unchanged; real host callback ordering still requires native acceptance.
- The FFX token reservation remains before checked destruction. A rejected replacement may consume an unpublished monotonic serial, but keeps the existing active token and cannot reuse an older identity.

Final workflow, clean Windows builds and package verification must be attached to the final revision before delivery; this document records the code-review fix pass, not those future results.
