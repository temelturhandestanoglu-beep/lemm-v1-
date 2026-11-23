# Scoped public FFX copy carrier experiment

This is a separate scratch experiment for the exact NeuralHub
`v0.10.0-pre.1` host. It is not product code and does not claim NR inference.
The original `copy-carrier-probe` payload is frozen. Its historical protocol is
copied here as `BASELINE_PROTOCOL.md`; the expectations below supersede that
document for this variant.

## Run

Use Windows x64, PowerShell 7, Visual Studio x64 C++ tools, the Windows SDK and
D3D12 WARP. From this source directory:

```powershell
pwsh -NoProfile -File .\run.ps1 -HostDll C:\inputs\neuralhub_host.dll -OutDir C:\probe-output\scoped
```

Choose a fresh output directory. The runner checks the host before loading it:

| Input | Bytes | SHA256 |
| --- | ---: | --- |
| `neuralhub_host.dll` | 15,724,544 | `2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89` |

The vendor FFX companion is optional and is not needed for this host-only
experiment. If supplied through `-FfxCompanion`, the runner requires its exact
57,664,272 bytes and SHA256
`aad4fccccb29084a655f9a4f9f613bd22c8c03fb4a0f8840148cc6543b4ccace`.
No installer runs; no model, activation state, registry state or user settings
are imported or changed. Each case starts a separate process with a fresh
private data directory and empty model index.

## Scope being tested

Carrier A is our transparently identified FFX API identity adapter,
`good/a/amd_fidelityfx_dx12.dll`. Carrier B is an independent foreign-provider
fixture, `good/b/amd_fidelityfx_upscaler_dx12.dll`. Their PE version resources
identify them as Lemmylevni test adapters, not AMD vendor binaries. They have
separate context registries and module identities.

After the exact host is loaded and before `NeuralHub_HostStart`, the experiment
locates these five named `KERNEL32.dll` imports through public PE metadata:

| Host import | Behavior inside the host only |
| --- | --- |
| `GetProcAddress` | FFX exports are visible only for A's exact pinned HMODULE and immutable full path. Known foreign FFX/XeSS module exports are hidden. Host lookups of five global loader detour targets are refused. All other lookups forward normally. |
| `K32EnumProcessModules` | Current-process discovery exposes only A. Other-process calls forward unchanged. |
| `GetModuleHandleA` / `GetModuleHandleW` | Known foreign FFX/XeSS modules are hidden. Model, graphics and system modules remain visible. |
| `LoadLibraryExW` | Every ordinary load forwards unchanged; the wrapper only counts calls. |

The five refused global detour-target lookups are `GetProcAddress`,
`GetProcAddressForCaller`, `LoadLibraryExW`, `GetModuleHandleA`, and
`GetModuleHandleW`, and only when requested from the real Kernel32/KernelBase
module. This prevents the host from installing a process-wide loader redirect
through those discovered entry points. The experiment itself changes no global
function entry bytes. It changes only the five host IAT pointer slots and checks
their original values before installation. Vendor code offsets, callback slots,
models, file checks, signature checks and licensing decisions are untouched.

The host retains its ordinary D3D12/DXGI discovery and COM hooks. Calls to
`D3D12CreateDevice` and `CreateDXGIFactory2` must remain visible. Direct NGX
exports are resolved on the host from outside its scoped IAT. The experiment
actually calls the public NGX parameter allocate/destroy pair and checks their
success results; it also resolves the Init/Create/Evaluate/Release/capability
exports used by FG. This does not test an actual FG feature or generated frame.

## Required results

The runner builds and runs five isolated cases. A compile error, timeout or
unrelated error does not count as an expected RED result.

| Case | Required result |
| --- | --- |
| `red-no-copy` | The deliberately broken carrier must fail the real GPU byte readback comparison. |
| `baseline` | Independent A/B/A dispatch, explicit descriptor source substitution, exact GPU copies and negative context/size controls pass without the host. |
| `red-unscoped-host` | The real host, with the IAT scope deliberately omitted and NR selected but no model, must hook both A and B and fail the scope gate. This proves the foreign-hook oracle can detect the actual problem. |
| `host-off` | Exact GPU copies pass; B's five public FFX exports and the global loader entries remain unchanged. A need not be hooked when all host features are passthrough/off. |
| `host-missing` | A must be hooked, B must remain unhooked, the global loader entries must remain unchanged, direct public NGX parameter allocation/destruction must succeed, and exact GPU copies must pass. |

B is checked through the address and first 24 bytes of every public FFX entry,
both before dispatch and after the final covering fence. KernelBase loader
entries receive the same checks. The GPU oracle uses 32 by 24 RGBA16F textures,
literal finite half-float words, D3D12 resource copies, readback and a completed
queue fence. No resize, filter, sharpen, AA, SR or neural operation is present in
the identity adapter. Copy inputs must have equal geometry and compatible format.

The original unscoped Windows run compiled and passed its no-copy RED, baseline
and missing-model cases. Its Off case failed solely because the old test wrongly
required host FFX hooks while every host feature was off. That failure record is
preserved; the Off expectation above follows the observed lifecycle.

## Evidence and limits

`report.json`, per-case `events.json`, stdout/stderr, vendor logs, `build.log`,
policy logs and `artifacts.sha256` are written to the output directory.
`source.sha256` pins this payload. `.gitattributes` keeps source bytes stable on
Windows; verify the exact source manifest before compiling.

`scope-policy-local-evidence.json` records the actual local CPU policy RED and
GREEN runs. Those runs are not Windows, host or GPU execution evidence. The
AMD and NVIDIA public header provenance and hashes are recorded under `sdk`.

A passing scoped probe establishes only the observed public transport and
module isolation with this exact host, WARP, these two providers and no model.
It does not establish actual NR inference, FG generation, absence of double NR
with native game upscalers, coexistence with the product's hooks, or behavior of
different vendor builds. Source-pointer substitution, public API success and
fence completion must never be reported as a neural pass count or proof that an
NR model ran.
