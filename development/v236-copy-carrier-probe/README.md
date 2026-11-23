# Public FFX copy-carrier spike for NeuralHub 0.10

This is a scratch experiment, not an implemented or validated Daniel NR backend.
It does not contain model weights, activation patches, vendor callbacks, private
ABI calls, RVA calls, or an AMD provider implementation. Both DLLs identify
themselves as Lemmylevni public FFX identity copy adapters in their API and PE
version resources. The compatibility basenames are the normal public API names
recognized by NeuralHub's loader hooks.

## Run on a disposable Windows x64 / WARP runner

Requirements: PowerShell 7, Visual Studio 2022 C++ x64 tools, Windows SDK, WARP.
The script discovers the installed MSVC tools. No network access is required by
the script, and no installer or manager executable is launched.

```powershell
pwsh -NoProfile -File .\run.ps1 `
  -HostDll C:\inputs\neuralhub_host.dll `
  -OutDir C:\probe-results\copy-carrier
```

Use a fresh output directory. Upload that directory even when the command fails;
build diagnostics, separate process logs, and the vendor's private probe log are
part of the evidence. Every probe child has a 45 second timeout by default
(`-TimeoutSeconds`, maximum 60). Host-off and missing-model cases run in separate
processes with independent generated settings and empty model directories.

The host input is mandatory and hash pinned before loading:

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| neuralhub_host.dll | 15,724,544 | 2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89 |
| amd_fidelityfx_upscaler_dx12.dll (optional vendor companion) | 57,664,272 | aad4fccccb29084a655f9a4f9f613bd22c8c03fb4a0f8840148cc6543b4ccace |

Both files were extracted without execution from the supplied
`NeuralHub_v0.10.0-pre.1.zip`, SHA-256
`0c6f9a8a517fe3a09a9501333de046319a7ec9641eaabeaca5f827b0f6df170e`.
The actual host's static imports are Windows system DLLs only. The companion
is not expected to be necessary for this passthrough copy experiment; if a
follow-up requires it, the script accepts `-FfxCompanion C:\inputs\...dll` and
checks its size and hash before staging. The companion is not our copy adapter.
The manager, stub, installer and model files are not required by this probe.

## Controls

1. **RED:** Build the real adapter with the `CopyTextureRegion` block disabled.
   It still returns public `FFX_API_RETURN_OK`. The test must reach a completed
   GPU fence and find different readback bytes. A compile failure, load failure,
   exception or timeout does not count as the expected RED result.
2. **Baseline:** A and B are separate modules with separate registries. Create
   two contexts, then dispatch A, B, A. Compare exact finite RGBA16F fixture bytes
   after queue submission and covering fence completion. Reject a foreign
   context and a scaling request.
3. **Descriptor substitution:** Supply another owned texture in the public
   descriptor. The copied bytes must come from that delivered source. This
   controlled source swap is our fixture and is never reported as NeuralHub NR.
4. **Host off:** Call only `NeuralHub_HostAbi`, `NeuralHub_HostVersion`, and
   `NeuralHub_HostStart` directly. Observe ordinary exported API hooking of both
   compatibility modules after a real WARP swapchain Present. Repeat the GPU and
   context isolation controls with Enhancement=Off.
5. **Missing model:** Repeat in a new process with Enhancement=DLSS-NR and an
   empty generated `index.ini`. No model is copied, downloaded or synthesized.
   Same-source passthrough and zero claimed inference are required.

The adapter accepts matching active dimensions and RGBA16F resources. It records
only barriers, `CopyTextureRegion`, and restoration of the declared public FFX
resource states. It does not run a shader, FSR, temporal AA, sharpening, resize,
NGX, or a model. Invalid geometry, alternate devices, unexpected output/list,
unbound calls and foreign contexts are rejected.

## What a passing report means

`report.json` separates successful transport controls from unverified gates.
The event stream distinguishes API acceptance, copy command recording, queue
submission / fence completion, source substitution and byte equality. The
module/context identity observations come from our own diagnostic exports.

Even a completely passing run leaves these fields false:

- `actual_nr_pass_verified`: no legitimate model or hardware inference run is
  provided. Source pointer substitution by itself is not proof of a model pass.
- `native_double_nr_verified`: the host's Enhancement configuration is global.
  It can run NR in another native FFX/NGX upscaler and again on a final-image
  carrier. The product must implement native-dispatch frame admission or use an
  independently scoped process. Missing-model WARP cannot verify two real NR
  passes or the avoidance of them.
- `product_hook_coexistence_verified`: this standalone process does not contain
  OptiScaler's LibraryLoad/GetProcAddress/FFX proxy hooks. A narrow owned-module
  loading path and preserved module-specific dispatch still need product proof.

If host A/B dispatch routes to the wrong original function, the independent
context registry, module ID and GPU oracle fail. Successful API return alone is
insufficient. A positive standalone result is an entry gate for design review,
not permission to report the NR integration complete.

## Sources and local validation

`sdk/` contains four unmodified public AMD headers, copied from the product's
baseline dependency. Their original MIT notices are retained and
`sdk/SOURCE.json` records hashes. `host_contract.h` describes the actual public
bootstrap ABI found in the exact 0.10 official stub, size 80 / ABI 1 on x64.

`test_policy.cpp` was run locally with g++ before Windows execution: an initial
always-admit implementation failed `upscale-refused` (exit 1); the geometry and
format policy then passed all ten literal cases (exit 0). The Windows GPU RED
and all host/WARP controls remain unexecuted until the Windows runner returns
its logs. `policy-local-evidence.json` records those local command results.
