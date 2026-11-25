# Streamline per-output producer role: inspected contract

Date: 2026-11-25. Product work: 2.3.8.2, recovered baseline `b3327ed3adf1a177d1e7f2fe4b363a048979b1f5`.

The adapter reads the producer's role on the selected output record. It does not reconstruct a role from the number of interpolated frames, presentation order, or repeated game frame IDs. This applies to DLSSG, ANR and Daniel when they use this exact packaged Streamline presenter. Other presenter binaries do not inherit this contract.

## Immutable binary and hook body

| Property | Verified value |
|---|---|
| File | `sl.dlss_g.dll` |
| File size | 637056 bytes |
| File SHA-256 | `3ed9538df724993bea8a050195a6a78b9c8c8a566d5b05ade477aab3c390e90f` |
| PE machine / image base | AMD64 / `0x180000000` |
| PE SizeOfImage / TimeDateStamp | `0x9d000` / `0x6ac513f6` |
| Helper RVA / exclusive end | `0x486a0` / `0x48837`, also the `.pdata` boundary |
| Helper body size / SHA-256 | 407 bytes / `a9920e9db0a43cdb2dbf7c075bf19d0d4158075972e5fe29ba7d090e31113cea` |
| PE base relocations inside the helper | None; the mapped-body hash is stable under image rebasing |

Installation verifies the immutable file and the mapped helper bytes before the checked Detours transaction. A successful hook retains its exact module for the process lifetime. A verification, retain or transaction failure leaves roles unknown; it does not disable the latency provider or alter rendering settings.

## Actual Windows x64 helper ABI

```cpp
std::int32_t helper(
    void* context,         // RCX: DLSSGContext
    void* backend,         // RDX: backend presentation interface
    void* state,           // R8: present state
    const void* frame,     // R9: the selected Frame record
    std::int32_t subframe, // stack argument 5
    void* parameters      // stack argument 6
);
```

All six arguments are forwarded unchanged. The helper saves the backend result from EAX at `0x487ec` and returns it through EAX at `0x48817`; the adapter preserves the 32-bit status bits. These parameter names describe observed use and do not claim recovered vendor type definitions.

## Data-flow proof

All addresses below are RVAs in the pinned file. `streamline-critical-disassembly.txt` records their instruction bytes.

| Observation | Instruction evidence | Consequence |
|---|---|---|
| Output array has 0xc0-byte Frame records; resource wrapper is at Frame+0 | Producer `0x461f0–0x464ac`; NGX resource selection `0x60bc3–0x60c1d` | The record carries the actual output resource, not only a counter. |
| Frame+0xb8 is explicitly written as 0 for the real-output slot and 1 for generated-output slots | `0x4644c–0x4646a` | Read the already assigned byte. Reject values other than 0/1. |
| The generated slot is bound to `DLSSG.OutputInterpolated`; the real slot to `DLSSG.OutputReal` | String RVAs `0x7c810`, `0x7c830`; bindings `0x60bd1–0x60be8`, `0x60bfb–0x60c1b` | Independent semantic check of the role byte against named NGX output resources. The wrapper's native texture is at +0x28. |
| The selected Frame resource is copied to the selected swapchain buffer | `0x49752–0x49773`; selected Frame pointer retained at `[rbp-0x78]` | The native submission is associated with this output record. |
| Both normal submission and fullscreen recovery pass that same selected Frame to the helper | Calls at `0x49d95` and `0x49fb3` | Each actual attempt gets a fresh scope, even when the same output is retried. |
| `context+0x4180` is a raw DXGI swapchain in the D3D12 path | `slHookCreateSwapChain` reads `*ppSwapChain` into this field at `0x54c0d–0x54c10`; `slHookPresent1` compares it with its incoming RCX swapchain at `0x5452d` | It is suitable for the existing swapchain private SourceStamp lookup. It is not the backend compute object. |
| The same field is forwarded to the backend native presentation method | `0x487dc`, call through backend vtable+0xc0 at `0x487e6` | Scope covers one native-attempt helper, not an entire multi-frame group. |
| Context+0x4350 is the render API discriminator | Initialization/query at `0x58f3f–0x58f64`; public enum in `external/streamline/sl_device_wrappers.h` | Only value 1 (D3D12) permits the DXGI field read. Value 2 is Vulkan; its handle must never receive a COM call. |

The helper has one backend presentation call. Its backend is supplied by the loaded presenter; this inspection does not execute that external backend. The consumer only uses the receipt at an observed native forwarding boundary. If no matching boundary occurs, the receipt expires unused; a second boundary cannot reuse it.

## Runtime receipt and ownership

`DlssgFrameRoleHook::Observe` requires a non-null selected output, a valid 0/1 role, D3D12 API, and an existing swapchain identity/generation. Field reads use `memcpy`. An empty scope is installed at entry, before the external COM source lookup can reenter. The actual observation then creates its own common `ProducerFrameRole::Scope`, including for invalid observations, so a nested foreign call cannot borrow an enclosing role. The consumer requires provider, swapchain identity, generation and thread to match and can consume the scope once.

The two owned load paths in `Streamline_Proxy.h` install the adapter. An external FG owner is respected. Repeating installation for the retained module is idempotent; another module is rejected. No heuristic fallback is introduced.

## Executed validation and limits

The regression runner first failed because the production adapter was missing (`dlssg-hook-red.json`). Review then reproduced a source-lookup reentry consuming its caller's receipt (`dlssg-lookup-reentry-red.json`). The entry mask fixed that boundary. All nine groups passed in the final adapter run (`dlssg-hook-green.json`): irregular explicit roles; invalid/missing metadata; non-DXGI handles; failure/retry; source generation; nested scopes; source-lookup reentry; thread isolation; installation/retention failure and idempotence.

The runner compiles the complete production `Observe`/`Install` body and common TLS scope with C++20, ASan and UBSan. Only Win32/module APIs, file/code verification, Detours, swapchain metadata and native submission are boundary doubles. The tests verify ABI forwarding and return preservation. They do not execute Windows, the vendor DLL, a GPU, or a display. Windows component builds and game/display measurements remain separate release gates.

Independent XeFG review confirmed its pinned file/hash, helper `.pdata` range `0x21f730–0x21f9b4`, 32-bit EAX return, admission-gated chain access, low-byte role and absence of base relocations in the helper. Its CPU role replay used LeakSanitizer disabled because this local environment runs under ptrace; ASan and UBSan remained enabled. XeFG's own evidence record contains its final regression count and source identity.
