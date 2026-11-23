# Native Daniel NR first-present queue regression

This fixture checks a specific startup contract: a native D3D12 swapchain created
while Daniel NR is selected retains its actual DIRECT creation queue, including
when the vendor host has not started and Daniel FG is not selected. The exact
vendor's own `Present` callback must then recover that queue through the existing
host-only `GetDevice(ID3D12CommandQueue)` compatibility endpoint.

The runner stages the same experiment against pinned e529249 baseline files and
the current source. It compiles the whole production interop, launch selector,
host discovery scope and copy carrier without rewriting their implementation.
The factory helper and runtime caller/readiness functions are copied as complete
byte ranges; their source and extraction hashes are in `input-manifest.json`.

The target swapchain exists before `HostStart`, deliberately removing the
vendor's creation-map path. Binding also happens before `HostStart`. A later
ordinary `D3D12CreateDevice`/`CreateCommandQueue` call lets the vendor attach its
graphics hooks; no other swapchain is presented or recreates the target.

| Case | Baseline | Fixed source |
| --- | --- | --- |
| Daniel NR, other FG | Exit 42 only after actual host Present is observed and rejects its missing queue | Host resolves the native queue and reaches downstream initialization |
| Other NR, Daniel FG | Existing host queue discovery succeeds | Same discovery succeeds |
| Other NR, other FG | Native `GetDevice(queue)` stays `E_NOINTERFACE`; host stays unloaded | Same behavior |

Every case checks that an ordinary external caller still receives the original
native `GetDevice(queue)` result. A compile error, missing vendor Present hook,
unrelated failure, exception or timeout is never accepted as the baseline RED.

Run from Windows x64 with Visual Studio C++ tools and the Windows SDK:

```powershell
./tests/nr_present236/run.ps1 -HostDll C:/inputs/neuralhub_host.dll -OutDirectory C:/evidence/nr-present236
```

The runner requires host SHA256
`2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89`, size 15,724,544,
and checks the public ABI/version before starting it. No model is provided.
WARP's unsupported compute result is preserved. Success proves native queue
discovery and its observed downstream initialization; it does not prove model
inference, the Intel FG wrapper path, the full game's hook order, or the original
user-session failure's unique cause. Each process is bounded; exception or
timeout dumps and logs are retained by the private CI workflow.
