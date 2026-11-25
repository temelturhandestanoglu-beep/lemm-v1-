# Live NR recovery: final owner and preparation follow-up

This follows recovery commits `9b2420011db633170de7e051db1ad148c9489757`
and `b6bb3523090eb74d2e898a8678318921c71d702e`. The root integration owns
Daniel GPU admission, swapchain binding/close and the seven Windows build targets.

## Runtime contract

The selector edits the requested engine's independent profile. It does not claim
that the current renderer has accepted that request. The observed active engine
changes only after a candidate has prepared and the previous owner's submitted
work and source leases have settled. Failed preparation retains the previous
engine and its saved profile. Requested and active labels are separate in the UI.

Verified Daniel NR capacity is provisioned once, including for an Off/Mochizuki
launch. Capacity alone writes `Provider=Off`. Owner demand is a separate bounded,
epoch-checked union; a single worker publishes it without file I/O on a frame
caller. The shared host, carrier and selected FG profile remain intact. A written
INI is delivery evidence, not runtime acceptance: Daniel preparation requires an
actual public output substitution receipt on a product-owned, never-submitted
list. Every such recording is cancelled before reset/reuse. Probes are bounded
to one allocator/list and no more than one attempt per 500 ms.

Preparation now distinguishes deferred admission from failure. A deferred probe
keeps an already-started drain intact; an unavailable target or failed binding
restores the working engine's admission. This prevents both perpetual old-work
rearming during the probe cooldown and permanent suppression after target failure.

The first admitted Mochizuki frame uses the canonical colour and the same raw
guide descriptors that were strictly prepared. Optional foveation and guide
conversion resume afterwards. Unsupported or depth-stencil raw depth is omitted
from preparation and the first frame; later ordinary conversion still handles it.
No frame/job is fabricated by strict preparation.

Final-image routes use `PresentWorkRequested()`: the requested enabled/present
profile or an active/pending final-image owner. Pre-SR-only demand does not cause
GL/Vulkan/native final-image copies. Pending cancellation remains reachable through
the real DX9/DX10/DX11/DX12, GL and Vulkan entry gates. An inactive broken Daniel
candidate cannot veto the active Mochizuki owner's queue migration.

Close retirement matches a nonzero logical source identity and an owner generation
no newer than the closing generation. This also handles close immediately after a
successful native resize without an intervening Present. Delayed older and foreign
closes cannot cancel a newer source. Physical resources and demand remain governed
by actual completion/cancellation proof and captured owner epochs.

Idle policy publication uses a nonblocking borrow of each stable registration.
A vendor idle release that holds the lifetime lease cannot stall the settings
publisher; the worker refreshes the policy before ending that lease.

## Controlled verification

These are compiled C++ behavior tests with production function bodies/headers and
injected OS, SDK and GPU boundaries. They do not execute Windows, the real host,
Vulkan inference or physical GPU work.

| Command (each accepts `--out DIRECTORY`) | Result | Coverage |
| --- | --- | --- |
| `python tests/test_nr_live_state2381.py` | 2 executables passed | owner transitions, stale request/source, deferred drain, hard failure, independent profiles |
| `python tests/test_nr_live_adapter2381.py` | 8 cases passed | actual Config/Selector/Present owner; all nine engine pairs; 4,000 concurrent profile requests; demand cancellation; fence drain; source close/resize generations |
| `python tests/test_nr_prepare2381.py` | 10 cases passed | actual Daniel Prepare/Discard and Mochizuki Prepare/session-worker/Record guide bodies; public receipt requirement; partial failure; cancellation; bounded probe/session worker; first-frame descriptors |
| `python tests/test_daniel_live2381.py` | 9 cases passed | complete DanielRuntime body; Off/Mochi/FG startup capacity; one HostStart; union demand; stale epochs; write failure/retry; menu-write race; bounded 64 owners; 2,000 concurrent changes |
| `python tests/test_nr_seam_selection236.py` | passed | actual EvaluateAtSeam engine routing plus disabled, missing, unsafe and duplicate-post guards and pending Off cancellation |
| `ASAN_OPTIONS=detect_leaks=0 python tests/test_mochizuki_idle_owner.py` | passed | actual release/teardown, scoped policy, blocked vendor release versus nonblocking Publish, idle resume and OOM retention/release |

Behavioral RED evidence was observed before the corresponding change:

- Baseline `db4365a` DanielRuntime compiled but failed Off/Mochizuki capacity.
- Baseline `b6bb352` Owner compiled but failed temporary-deferral drain retention.
- The production adapter failed an unusable candidate binding retaining drain.
- The production adapter failed close after resize with no intervening frame.
- Production preparation failed by passing depth-stencil into direct upload.

Local receipts are under
`/workspace/scratch/adbe52c8912d/verification/live-nr/`; final runs are
`state-final2`, `adapter-final3`, `prepare-final`, `demand-final3`, `seam-final`
and `idle-final`. The test runners produce command/output and production source
hash receipts where supported. Build/physical-device behavior remains a separate
integration and user-hardware verification boundary.
