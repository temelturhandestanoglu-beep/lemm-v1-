# Task 1 report

Base `f4277dfe66ac19c5665d1501bc582613f8013a9b`, branch `stabilization/22-fg-rollback`. The product source at that base is the 2.2 candidate `6746634143d6690866a6d5a352a854d1686fe65a`; the intervening commit contains the design and plan.

## Reproduction on unchanged production

The CPU host fixture composed the real switch boundary, hook detach and publication, resize admission/capture, QueueIdle and QueueIdleSet. All three targeted regressions compiled and failed their semantic expectations. A restored resize returned E_NOINTERFACE instead of the native sentinel -314. Retirement ignored a pending queue registered by ResizeBuffers1. An ambiguous SDK Destroy outcome was presented as Kept when its mock SDK offered the original same-pointer proxy.

The XeFG lifecycle fixture composed the actual shutdown, context destroy, source admission, ticket checks and published state reset. Missing Destroy export and process-exit skip both lost live owner/capacity. An ordinary positive warning incorrectly refused teardown. The original 21 other lifecycle cases passed.

Raw source, compiler/run logs, results and extracted source fingerprints are under `../evidence/fg-rollback-red-host` and `../evidence/fg-rollback-red-xefg`.

## Implementation choices

- Keep the exact drained queue set in a per-attempt detach record, with the previously registered swapchain's canonical IUnknown address as a value. The temporary identity query reference ends before SDK retirement. Successful detach moves ownership, and failed detach leaves the active record in place. The bridge and current provider queues are also accounted for in the existing deduplicating set.
- Recover a live XeFG presenter only after a pre-Destroy refusal, successful proxy retrieval, matching canonical identity and successful hook installation. A newly recovered proxy reference remains temporary through qualification. Unknown teardown or failed qualification follows the existing native D3D11 fallback. The process-lifetime retention that already held guides now holds the detached queue set as well.
- Clear frame-level admission and published observations at retirement so old tickets cannot become a fresh submission. Keep immutable source identity, capacity and conventions live on pre-call refusal, then clear them using the old SDK context key only on acknowledged destruction. A negative actual SDK Destroy sets a sticky non-resumable state, which also blocks activation and cutoff-path Present admission. A nonnegative Destroy result acknowledges teardown per Intel documentation.
- Failure before the retirement transaction (for example, a copy/owned-queue fence still pending or Detours refusing detach) leaves the old ownership intact. It has not invoked SDK Destroy or published a new SDK/source epoch.

## Verification

| Suite | Result |
| --- | --- |
| Host FG switch | 25/25 boundary modes, plus request/menu and fallback window checks |
| XeFG lifecycle | 26/26 scenarios plus compilation |
| XeFG S8 | 44/44 test cases plus one successful compile, 45/45 recorded commands |
| Nonblocking Present | 86/86 modes |
| XeFG menu retirement | 10/10 recorded commands |
| XeFG recovery | 46/46 recorded commands |
| Dynamic MFG | 16/16 recorded compile/run commands |
| Mochi Present telemetry | 38/38 recorded commands |
| Queue idle and XeFG legacy frame admission | Both passed |

Selected green logs are `../evidence/fg-rollback-final-*`, with supplemental suite logs in `../evidence/fg-rollback-verified-*`. The first host green attempt is preserved as `fg-rollback-green-host`. Its sole failure was a fake lacking a live SDK proxy while returning true from CanRestoreRetainedSwapchain. The fake now requires the same live ownership condition as production. The legacy Present forwarding fixture was separately found stale against base 6746634. It compiled neither the copied OwnedTryLockGuard path nor existing DanielPresentSafe dependency. The identical baseline failure is recorded in `../evidence/fg-rollback-xefg_frame_admission_140-baseline.log`. The fix is fixture-only and uses the production OwnedMutex implementation.

The checks are controlled CPU and SDK-boundary tests. They did not run Windows, a physical GPU, game presentation or the private Daniel host/model. The root workstream owns the full frozen CPU and core PE validation.

## Exact commands and evidence

Commands used `/workspace/scratch/3eb086970b05/stabilization22` as the working directory, Bash, Python 3.12.14 and GCC 14.2.0. Paths below are relative to that working directory. Only the environment assignments shown were set inline. For a fresh replay, use fresh output directories to preserve these files. The retained red generated fixtures and manifests capture the pre-fix source and the red test version. The final tests were run on the code/test tree committed as `b784b909d5d9c57f4d7b719d990e175b2e5a69cc`.

### Semantic red

```bash
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 tests/test_host_fg_switch.py --out ../evidence/fg-rollback-red-host --case restored-resize --case tracked-queue-busy --case ambiguous-destroy
python3 tests/test_xefg_lifecycle_failures.py --out ../evidence/fg-rollback-red-xefg
```

- Host returned 1. `../evidence/fg-rollback-red-host/results.json` records the three failures. The individual messages are in `restored-resize.log`, `tracked-queue-busy.log` and `ambiguous-destroy.log` in that directory. The successfully compiled fixture is `boundary.cpp`.
- XeFG returned 1. `../evidence/fg-rollback-red-xefg/results.json` records the successful compilation and the three semantic failures. The individual messages are in `pre-destroy-rejected.log`, `pre-destroy-skipped.log` and `destroy-warning.log` in that directory. The fixture and compiler output are `lifecycle.cpp` and `compile.log`.

### Final targeted green

```bash
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 -B tests/test_host_fg_switch.py --out ../evidence/fg-rollback-final-host > ../evidence/fg-rollback-final-test_host_fg_switch.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 -B tests/test_xefg_lifecycle_failures.py --out ../evidence/fg-rollback-final-xefg > ../evidence/fg-rollback-final-test_xefg_lifecycle_failures.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 -B tests/test_xefg_shutdown_s8.py --out ../evidence/fg-rollback-final-s8 > ../evidence/fg-rollback-final-test_xefg_shutdown_s8.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 -B tests/xefg_frame_admission_140.py > ../evidence/fg-rollback-final-xefg_frame_admission_140.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 -B tests/test_nonblocking_present21.py --out ../evidence/fg-rollback-final-nonblocking > ../evidence/fg-rollback-final-test_nonblocking_present21.log 2>&1
```

All five commands returned 0. Host, XeFG lifecycle and S8 store machine-readable results in `results.json` inside their output directories. Nonblocking Present stores its case receipts in `results.json` and source identity in `manifest.json` under its output directory. The legacy admission output is the redirected `.log` above.

### Supplemental targeted green

```bash
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 tests/test_xefg_menu_retirement.py --out ../evidence/fg-rollback-verified-xefg-menu
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 tests/test_xefg_recovery_1472.py --out ../evidence/fg-rollback-verified-xefg-recovery
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 tests/test_dynamic_mfg.py --out ../evidence/fg-rollback-verified-dynamic
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 tests/test_mochi_presented_telemetry.py --out ../evidence/fg-rollback-verified-telemetry > ../evidence/fg-rollback-test_mochi_presented_telemetry.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 tests/swapchain_queue_idle_140.py > ../evidence/fg-rollback-swapchain_queue_idle_140.log 2>&1
```

All five commands returned 0. Each named output directory has a `results.json`. The queue-idle test's output is the redirected `.log` above.

The command below ran in the unchanged candidate checkout `/workspace/scratch/1212ce9bf493/work22/product` at `6746634143d6690866a6d5a352a854d1686fe65a` and returned 1 with the inherited legacy forwarding-fixture compile failure.

```bash
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 -B tests/xefg_frame_admission_140.py > /workspace/scratch/3eb086970b05/evidence/fg-rollback-xefg_frame_admission_140-baseline.log 2>&1
```

## Independent review fix round 1

Fix base `b784b909d5d9c57f4d7b719d990e175b2e5a69cc`, fix commit `3e56ce191fc5074edeb93c353f363c4e4c62e69f`. The three Important findings are in `../evidence/task-review.md`.

- The host snapshots the old SDK handle and generation before retirement. Before rebinding, the provider confirms that handle and generation are still current and verifies the newly obtained interface's canonical identity against its own source owner and the detached queue owner's identity. It borrows the exact new interface and retains the post-refusal admission epoch, SDK ID watermark, initialization conventions and capacity. The host composition uses distinct interfaces for one mock COM identity. The actual provider fixture exercises rebound `DisplayRegion` with dimensions different from the creation size, a fresh binding and Present receipt, a rejected old receipt, and rejection of foreign identity, receipt mismatch or changed SDK handle/generation.
- A formerly ready context with an uncertain Destroy outcome rejects both swapchain factory variants, direct SDK context creation and frame binding before clearing metadata or calling Init/ForceXeLL on the retained handle. An explicit acknowledged cleanup allows fresh initialization. The existing partial-startup path may retry cleanup for a context that never became ready, with fresh initialization allowed only after successful Destroy. A separate in-flight guard prevents a reentrant SDK callback from trying to Destroy that same partial-startup handle recursively.
- Following hook reattachment, an originally active provider must recover actual activity before the host reports `Kept`. Refused activation goes to the existing terminal native D3D11 path, which retains the recovered proxy, provider, guides and all captured queues and rejects further switch requests. Preflight-only failures and originally inactive providers preserve their previous handling. The active hook and rollback hold a strong reference to the same queue set until activity is confirmed. A successful `Kept` drops the temporary extra set reference, while terminal fallback keeps it independently of later hook queue changes. There is no additional swapchain reference across SDK Destroy.
- The host fixture supplies two distinct prior per-buffer queues through production `ResizeBuffers1`, observes each queue's wait/refcount on restoration, native resize and final retirement, and checks that a pending second queue prevents retirement. It also checks their retained ownership after failed activation, destruction of the active hook's queue-set reference and later native Present.

All commands below used the worktree and compiler listed under Exact commands and evidence. No Windows/GPU/private-host execution was performed.

### Review round 1 red

```bash
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 -B tests/test_host_fg_switch.py --out ../evidence/fg-rollback-review1-red-host --case alias-restore --case failed-reactivation > ../evidence/fg-rollback-review1-red-host.log 2>&1
python3 -B tests/test_xefg_lifecycle_failures.py --out ../evidence/fg-rollback-review1-red-xefg > ../evidence/fg-rollback-review1-red-xefg.log 2>&1
python3 -B tests/test_xefg_lifecycle_failures.py --out ../evidence/fg-rollback-review1-red-reentry > ../evidence/fg-rollback-review1-red-reentry.log 2>&1
```

All three red commands returned 1, with successfully compiled fixtures. The first two tests used unchanged fix-base production source. Host case logs `alias-restore.log` and `failed-reactivation.log` record the stale internal interface and incorrect `Kept`. The lifecycle results record `uncertain-direct`, `uncertain-factory0`, `uncertain-factory1` and `uncertain-binding` rejected by their assertions. Each factory case recorded an additional SDK Init and ForceXeLL enable on the uncertain handle. The intermediate third run, after top-level creation/activation/rebind fixes and before the new in-flight guard, had only the new `destroy-during-startup` failure and logged two Destroy calls. Per-case raw logs, generated fixture and `results.json` are in each command's output directory. The separately retained reviewer probes are `../evidence/task-review-negative-create.log` and `../evidence/task-review-failed-reactivation.log`.

### Review round 1 final green

```bash
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 -B tests/test_host_fg_switch.py --out ../evidence/fg-rollback-review1-final-host > ../evidence/fg-rollback-review1-final-test_host_fg_switch.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 -B tests/test_xefg_lifecycle_failures.py --out ../evidence/fg-rollback-review1-final-xefg > ../evidence/fg-rollback-review1-final-test_xefg_lifecycle_failures.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 -B tests/test_xefg_shutdown_s8.py --out ../evidence/fg-rollback-review1-final-s8 > ../evidence/fg-rollback-review1-final-test_xefg_shutdown_s8.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 -B tests/test_xefg_recovery_1472.py --out ../evidence/fg-rollback-review1-final-recovery > ../evidence/fg-rollback-review1-final-test_xefg_recovery_1472.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 -B tests/test_xefg_menu_retirement.py --out ../evidence/fg-rollback-review1-final-menu > ../evidence/fg-rollback-review1-final-test_xefg_menu_retirement.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 -B tests/xefg_frame_admission_140.py > ../evidence/fg-rollback-review1-final-xefg_frame_admission_140.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 -B tests/swapchain_queue_idle_140.py > ../evidence/fg-rollback-review1-final-swapchain_queue_idle_140.log 2>&1
```

All seven commands returned 0. The five output directories contain per-case receipts and `results.json`. Host has 29/29 boundary modes plus auxiliary checks. XeFG lifecycle has 32/32 cases plus compilation. S8 has 44/44 cases plus compilation. XeFG recovery has 46/46 commands, menu retirement 10/10 commands, and legacy admission and queue idle both passed. The native fallback case confirms its public status, successful native Present and no repeated getter, activation or switch attempt. The worktree was clean after the fix commit.

## Whole-branch review fix wave

Fix base `3e56ce191fc5074edeb93c353f363c4e4c62e69f`, fix commit `e368017c0876ccfa72c44d66c7bb3d616878e2a9`. The three Important findings and reviewer probes are in `../evidence/final-review.md`, `../evidence/final-review-host-edge-cases.log` and `../evidence/final-review-preserve-public-factories.log`.

- Both public D3D12 FG descriptors and both native FGHooks factory entries check the provider's admission before touching the published proxy or attempting implicit retirement. The base policy allows ordinary factories by default. XeFG rejects in-flight Destroy and an uncertain previously ready or still-published proxy. Only the established no-published-proxy, never-ready path can retry startup cleanup, and fresh allocation follows acknowledged Destroy. Refusal returns no output ownership and performs no resize, factory work, wait, Destroy or Init. Tests compose the actual two public descriptors, both real native factory bodies and the production XeFG lifecycle with controlled COM/SDK boundaries.
- The resize hooks admit exact active interfaces and siblings of the same canonical registered owner through the same real queue wait and capture routines. Ordinary foreign/unpublished forwarding is unchanged. The host test registers two distinct per-buffer queues through a sibling ResizeBuffers1, blocks retirement on the second queue while it is busy, and waits on both through a sibling ResizeBuffers after restoration. Separate checks cover a foreign chain and an unpublished unsafe sibling after terminal fallback.
- Before disabling active XeFG, the host takes a strong reference to the exact registered queue set. If an owner cannot be established, it declines before touching activity. Once the transition actually disabled XeFG, every otherwise-`Kept` exit confirms restored activity, including failed wait and failed Detours detach before SDK retirement. Failed recovery keeps the old hooks, proxy, provider, guides and queue set while routing to native D3D11. The tests sever the global hook's queue-set reference and check that both retained queues survive through native Present with no retry. Originally inactive providers and untouched preflight refusals keep their existing behavior. This adds no proxy reference across Destroy and uses the same existing receipt through successful detach and later recovery.
- Frozen CPU step05 at the fix base had a fixture-only compile failure in the legacy swapchain hook exporter for missing `fgQueueOwnerIdentity` and `FGSwapchainIdentity`. The fixture now models canonical registration in the extracted factory completion and release bodies, checks registration survives preserve and clears on release, and recognizes the explicit canonical resize owner check. See the inherited failure at `../evidence/final-verification/cpu/05.log`. The full `swapchain_lifetime_140.py` entry passed after the repair.

### Whole-branch review red

Worktree `/workspace/scratch/3eb086970b05/stabilization22`, Python 3.12.14 and GCC 14.2.0.

```bash
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_host_fg_switch.py --out ../evidence/fg-rollback-final-review-red-host --case tracked-queue-busy --case alias-restore --case preflight-reactivation --case detach-reactivation > ../evidence/fg-rollback-final-review-red-host.log 2>&1
PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_xefg_lifecycle_failures.py --out ../evidence/fg-rollback-final-review-red-public > ../evidence/fg-rollback-final-review-red-public.log 2>&1
```

Both returned 1 on the unchanged fix-base production. For the first, all four selected host regressions failed semantically after compilation. The log records missing sibling queue ownership, missing restored-sibling waits, and both pre-detach paths reporting the wrong public status after failed reactivation. For the second, compilation succeeded and four public factory cases failed their behavioral guards. Preserve/reentry resized or AddRef'd the old proxy, and each native factory made a second Destroy followed by a new Init. Each directory contains the generated fixture, `results.json` and per-case logs. Two initial lifecycle test-assembly attempts are separately preserved as `fg-rollback-final-review-red-factories{,-semantic}`; they exposed a missing fixture include and an invalid synthetic proxy address respectively. The recorded final red uses a live mock proxy and has no fixture compiler or sanitizer failure.

### Whole-branch review green

```bash
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_host_fg_switch.py --out ../evidence/fg-rollback-final-review-green-host > ../evidence/fg-rollback-final-review-green-test_host_fg_switch.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_xefg_lifecycle_failures.py --out ../evidence/fg-rollback-final-review-green-xefg > ../evidence/fg-rollback-final-review-green-test_xefg_lifecycle_failures.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_xefg_recovery_1472.py --out ../evidence/fg-rollback-final-review-green-recovery > ../evidence/fg-rollback-final-review-green-test_xefg_recovery_1472.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 PYTHONDONTWRITEBYTECODE=1 python3 -B tests/swapchain_lifetime_140.py > ../evidence/fg-rollback-final-review-green-swapchain_lifetime_140.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_xefg_shutdown_s8.py --out ../evidence/fg-rollback-final-review-green-s8 > ../evidence/fg-rollback-final-review-green-test_xefg_shutdown_s8.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 PYTHONDONTWRITEBYTECODE=1 python3 -B tests/xefg_frame_admission_140.py > ../evidence/fg-rollback-final-review-green-xefg_frame_admission_140.log 2>&1
```

All six commands returned 0. Host had 31/31 boundary modes and auxiliary tests, XeFG lifecycle had 36/36 cases plus compilation, S8 had 44/44 cases plus compilation, and XeFG recovery had 46/46 recorded commands. The full legacy swapchain lifetime entry and standalone XeFG frame admission passed. The named output directories contain machine-readable `results.json`; the other two scripts use the redirected logs. No compiler or sanitizer errors in the final targeted logs. Product checkout clean. These are controlled CPU tests. Frozen full CPU and clean core build on this commit are controller work.

## Secondary-window follow-up

Base `e368017c0876ccfa72c44d66c7bb3d616878e2a9`, fix `87b0117996af4d554af94d0f34100e7b149f07fc`. The sole introduced Important finding is recorded in `../evidence/final-rereview.md`; the independent baseline comparison is `../evidence/final-rereview-secondary-window.log`.

Both FG factory descriptors still enter the bridge-retirement gate first. The existing production secondary-window classifier now runs ahead of the provider admission decision. A distinct window while the original game HWND remains visible returns `E_NOINTERFACE` and follows normal native DXGI routing. The same game HWND and requests replacing a hidden or destroyed game HWND still hit the quarantine guard before any SDK, copy-queue or output-ownership work when Destroy is in flight or returned a negative result. The lifecycle fixture executes the unchanged classifier with controlled window-probe responses and checks all four routes for both descriptors at both lifecycle boundaries.

The bridge final-release exporter previously sliced both factory entries through the start of the provider-status block. The slice included a provider admission call that its modeled provider did not implement, which caused frozen CPU step04 to fail at the base (`../evidence/verification-e368017/cpu/04.log`). The exporter now compiles the exact bridge admission scope and busy return, the behavior that the bridge propagation cases exercise. The lifecycle fixture covers the subsequent window and provider decisions independently.

### Commands and evidence

Worktree `/workspace/scratch/3eb086970b05/stabilization22`, Python 3.12.14 and GCC 14.2.0.

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_xefg_lifecycle_failures.py --out ../evidence/fg-secondary-window-red > ../evidence/fg-secondary-window-red.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_xefg_lifecycle_failures.py --out ../evidence/fg-secondary-window-green-lifecycle > ../evidence/fg-secondary-window-green-test_xefg_lifecycle_failures.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_bridge_final_release_157.py --out ../evidence/fg-secondary-window-green-bridge > ../evidence/fg-secondary-window-green-test_bridge_final_release_157.log 2>&1
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 PYTHONDONTWRITEBYTECODE=1 python3 -B tests/test_host_fg_switch.py --out ../evidence/fg-secondary-window-green-host > ../evidence/fg-secondary-window-green-test_host_fg_switch.log 2>&1
```

The red command returned 1 after successful compilation on unchanged base product. Both `public-window-quarantined` and `public-window-inflight` logged `visible-secondary expected=-2 legacy=-4 hwnd=-4`. The same, hidden and destroyed cases had the expected refusal, without additional SDK calls, waits, resizes or references. The three green commands each returned 0, with 38/38 lifecycle cases plus compilation, 19/19 bridge cases plus compilation, and 31/31 host boundary cases plus auxiliary checks. Each output directory contains `results.json`, generated unit and per-case logs. Tests exercise controlled CPU boundaries. Controller owns full frozen CPU and clean PE validation and runtime acceptance remains separate. The worktree was clean after commit.
