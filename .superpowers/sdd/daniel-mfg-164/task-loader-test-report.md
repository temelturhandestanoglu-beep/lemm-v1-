# Loader hook production-body validation

Added `tests/test_daniel_loader_routes.py`. Production files were read-only. This is validation of already-written implementation, not a claimed TDD red/green cycle.

The harness extracts both complete `KernelHooks::hk_K32_GetProcAddress` and `KernelHooks::hk_KB_GetProcAddress` definitions verbatim from `OptiScaler/hooks/Kernel_Hooks.cpp`, and includes the actual `DanielNgxRouting.h`. Only Win32/module lookup, caller address/classification, logging, and GPU/AMD boundary dependencies are faked. It does not reproduce either hook's routing implementation in the fixture.

Run:

```sh
python3 tests/test_daniel_loader_routes.py --out /tmp/daniel-loader-routes
```

Result: compile exit 0; 20/20 cases exit 0, with C++20, ASan and UBSan (`ASAN_OPTIONS=detect_leaks=0`, `UBSAN_OPTIONS=halt_on_error=1`). `--out` is required. The output directory contains generated C++, compiler log, executable and structured `results.json`, with `windows_executed=false`, `gpu_executed=false`, and hashes for both hooks and the policy.

Combined production SHA-256 at validation: `bcb2642aeb22e60adec319b8c4aec39a19fff00e04ada41288a9e0a0887d7657`.

For each hook, nine cases verify game-facing SR CreateFeature and NR EvaluateFeature names route from the exact host handle to Opti; verified host caller obtains the raw host export; unrelated module and non-NGX host exports preserve their source; null and ordinal pointers pass unchanged without caller classification or dereference; absent runtime module disables interception; missing Opti export returns null after exactly one lookup, without host fallback. Two additional K32 cases retain active/inactive FSR4 `AmdExtD3DCreateInterface` behavior.

The fake original K32 boundary actually invokes the production KB hook with a changed caller address, representing K32 forwarding. Host routing requires one raw KB lookup, zero original K32 calls, and zero nested KB calls; this catches loss of the original host caller rather than merely checking the final module name.

Two sensitivity checks changed only generated `/tmp` C++ and were rejected by the assertions:

- Replacing K32's raw KB bypass with original K32 forwarding: `k32-host-sr` exited 1, `lookups=1 originalK32=1 originalKB=1 raw=0 nestedKB=1 callerChecks=2`.
- Introducing raw-host fallback after missing Opti export: `k32-missing-opti` exited 1, `lookups=2 originalK32=0 originalKB=0 raw=2 nestedKB=0 callerChecks=1`.

No production bug was found in this scoped check. Native Windows loader/Detours installation, actual DLL exports, SR/NR execution, host binaries, GPU work, and game acceptance were not executed or established by this Linux boundary harness.
