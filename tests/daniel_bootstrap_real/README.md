# Exact-host Daniel bootstrap characterization

This fixture measures a previously untested distinction in the public Daniel
host contract. The production bootstrap emits `Enhancement.Provider=Off`, while
the previous real-host WARP fixture started with `DLSS-NR` already selected.
Static inspection of the exact host shows different carrier-installation paths.

This is an experiment with unchanged production code, not a product fix or an
inference test. No vendor-private RVA, callback, state variable, weight, check or
access restriction is patched or bypassed. The production five-import scope is
used unchanged. The carrier exports are observed, never invoked for rendering.

## Exact inputs

- Product source revision: `d38da913800c079f1072d9fb8761a101818a56cc`.
- Host: `neuralhub_host.dll`, 15,724,544 bytes, SHA-256
  `2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89`,
  ABI 1, `v0.10.0-pre.1`. The workflow supplies this file separately.
- Carrier: the shipped HF7 `amd_fidelityfx_dx12.dll`, 140,288 bytes, SHA-256
  `0215790b7c6537d747dd725d0ef65429387c5b48909a926fd3b8f0b89bd6b64d`.
  `carrier.b64` contains these exact bytes; the runner verifies them after
  decoding. The carrier is not rebuilt for this experiment.
- Five unchanged production files and their hashes are recorded in
  `source-manifest.json`. The replacement `pch.h` supplies Windows declarations
  and suppresses the scope's single informational log; scope behavior is intact.
- No vendor model files are installed. An empty private `data/index.ini` is
  supplied. Every output states `model_files_present=false` and
  `inference_claimed=false`.

The exact host payload is retained in the same private repository at commit
`916bd66575aa8e099af50881293de5dfbacf595b`, directory
`development/v236-copy-carrier-input`. Its 18 manifest-verified XZ parts assemble
to 13,437,352 bytes with SHA-256
`f829fc823331cc2cd880576de7249683d3d793ce3122964a791982c523df5605`.
The existing `.github/workflows/v236-nr-present.yml` contains its reconstruction
procedure. This fixture never downloads or discovers a replacement host itself.

## Invocation

The directory is self-contained and can be copied to
`tests/daniel_bootstrap_real/` in the private repository.

```powershell
& ./tests/daniel_bootstrap_real/run.ps1 `
    -HostDll "$env:RUNNER_TEMP/nr-present-host/neuralhub_host.dll" `
    -OutDirectory "$env:RUNNER_TEMP/daniel-bootstrap-real"
```

The runner selects the installed Visual Studio x64 shell and compiles
`probe.cpp` plus the unchanged production `DanielHostScope.cpp`. It requires a
new output directory and checks all source/host/carrier identities. Optional
`-TimeoutSeconds` controls the parent watchdog, default 35 seconds per child,
allowed range 15–60. There is no safe host unload contract, so each case is a
separate process and ends with `ExitProcess` after flushing its observations.

## Cases and observations

Both cases perform the same steps:

1. Verify both actual DLL hashes. Load and pin the shipped carrier; validate its
   public identity and exports; record create/dispatch pointers and their first
   24 original bytes **before loading the host**.
2. Load and pin the exact host; install the production scope; retain the exact
   80-byte HostArgs paths for the full process; call public HostStart.
3. Observe carrier entries without any Present. Initial-On polls up to 10
   seconds for the asynchronous early installation (three positive polls).
   Initial-Off observes a full second. Every entry change is journaled.
4. Create an ordinary WARP D3D12 device, DIRECT queue, visible HWND, and native
   swapchain **after** HostStart. HWND creation, message pumping and Present use
   the same thread. Both cases perform 16 ordinary Presents with their initial
   provider setting. The host log is snapshotted to `host-before-on.log`.
5. In the Off→On case, write the exact production `GameSettings({true,false},
   NrSettings{},true)` to the same private INI via create-new temporary, write,
   flush, close, atomic replacement and readback. The initial Off settings also
   retain `nrCapacity=true`. Record its timestamp and SHA-256. Observe 500 ms
   without another Present to separate successful delivery from hook readiness.
6. Continue the same swapchain for at most 600 additional Presents or 10 seconds.
   Each Present has flushed begin/end records, thread ID, elapsed duration and
   the original HRESULT. Occlusion is counted, not converted to S_OK. Native
   errors and an unreturned Present are preserved in the event trail.

The entry criterion corresponds to the production's **two** tracked exports:
`ffxCreateContext` and `ffxDispatch`. An entry must either point into the exact
host image or retain its original address with changed first 24 bytes. Scope
integrity is recorded separately and required for the combined observation.
This observation is called `carrier_hooks_observed`; it is deliberately not
called full `NrReady` or backend readiness because this fixture has no models.

### Controls and exit meanings

The initial hypothesis controls are that initial-On installs both hooks before
Present, initial-Off does not, and the scope remains intact. The late case must
also show the vendor's `from the first presented swapchain` log marker during
the initial provider period. Missing controls cause the script to fail after
saving all available evidence.

| Child result | Meaning |
|---|---|
| 0 | The child completed its bounded observation without a native/API error or failed initial hypothesis control. This is not a product fix verdict. |
| 1 | A fixture/API/identity/scope error occurred; inspect the event trail. |
| 42 | Initial-On early hooks were not observed. The static early-install hypothesis was not confirmed in this run. This is not a regression RED. |
| 43 | Initial-Off already had hooks before Present; the assumed contrast did not hold. |
| Parent watchdog | A child did not return within the bound; inspect its last flushed event. No thread-stack dump is collected by this fixture. |

Late Off→On hooks remaining absent is recorded without asserting that Daniel is
broken. The actual host's late path requires device/runtime validation and
model availability before carrier scanning. WARP and absent model files can
legitimately stop that path. The fixture measures this boundary explicitly.

## Evidence layout

- `input-manifest.json`: actual input identities, copied production hashes,
  probe/runner/compiler hashes, and toolchain versions. It records execution
  requested, not a premature assertion that execution succeeded.
- `build.log`: native compiler/linker output.
- `{initial-on,off-to-on}/events.jsonl`: flushed original-export, scope, byte
  change, publication and per-Present observations.
- Each case's `result.json`: child conclusions, when it completed.
- Each case's `runner-result.json`: exit/timeout, malformed-line count and last
  event, also available when the child failed before creating `result.json`.
- Each case's `neuralhub.log`, `host-before-on.log`, `stdout.log`, `stderr.log`.
- `comparison.json`: explicit control results, late activation observation and
  limits; no inference or game-fix claim.
- `evidence-files.json`: file sizes and SHA-256 values.

## What this cannot establish

A raw count of 121 or 600 Present calls does not prove that the host accepted that
many callbacks for its refresh counter. The host marker is an independent
observation of participation, not a hidden callback counter. This fixture does
not modify or read a private counter to manufacture that proof.

The after-HostStart native swapchain does not reproduce a pre-existing game
swapchain, the game's DX9/DX11 bridge, the full OptiScaler loader/NGX routes,
Mochi's hooks, simultaneous FG activity, physical AMD inference, model-cache
extraction, rendered output, or game stability. Those limits remain even if all
fixture controls pass.

At staging time this fixture was reviewed and its immutable input identities
were verified on Linux. Windows compilation and native execution remain a
separate pending gate; no Windows result is fabricated from local checks.
