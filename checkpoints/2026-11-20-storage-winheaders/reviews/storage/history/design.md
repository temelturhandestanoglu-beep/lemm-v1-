# Mochizuki shared storage roots

Approved by root before production edits, based on the user's standing continuation authorization.

## Goal and evidence

Fix the demonstrated copied-DLL layout: host settings/model/menu paths stay in the copied module directory while the runtime falls back to the process executable directory. Historical source `7cabb2f48974ce213eb3a78cf9c2fd8dfad9475c` produced one CPU divergence probe; implementation starts from profile-preserving `a7629f2a347b798b859a03c217f78bda9efd4131`. The comparison report identifies unchanged root/loader/validation bodies. No Windows/GPU/model execution is claimed.

## Alternatives

1. Change global Util::DllPath or move every path to the EXE: rejected; changes unrelated plugins and the x86 helper layout, and can validate a DLL different from the loaded copy.
2. Add identical independent static resolvers to host and runtime: rejected; their first access may observe different filesystem states.
3. Freeze the host decision, explicitly bind it through the existing Create boundary, and validate module/data files against their respective roots: approved.

## Contract

- The only candidates are the host/runtime module parent and the current process executable parent. No CWD, parent scanning, environment override, copying or migration.
- Existing local data has priority. An existing invalid/reparse local candidate is an error, not permission to fall back. If neither data directory exists, the ordinary module root remains the default; a later installation never changes the cached choice.
- The first valid host snapshot is process lifetime. An initially invalid resolution is not committed and may recover after repair. Read/write/model availability/profile preflight/menu selection share it. Each use refuses a now unsafe root instead of choosing a new root.
- ABI remains v1 with unchanged struct sizes and exports. Mochizuki feature bit16 advertises root binding; Create flag4 gives assets_directory the explicit data-root meaning. The runtime owns a copy of that path. Lmxxf behavior remains untouched.
- New host + legacy runtime is allowed only for genuinely co-located, currently valid local data. Split or unsafe layouts fail explicitly without capability. ACO retry preserves the binding flag.
- Runtime commits a root only after a valid Create and all fallible session preparation required before publication. Failed arguments/device/queue/path do not change the global root or output context. Rebinding the same root is idempotent. A different root is rejected, including after an earlier DataDirectory/log read. No per-session root freedom is promised.
- DataDirectory/log/model/shader/INI consumers use that one committed or legacy-resolved root. A removed directory never triggers a new fallback.
- VerifyMochi retains strict receipt/model pins and file validation. Receipt, models and shader data use dataRoot; the actual requested/loaded runtime copy uses moduleRoot. A valid original DLL cannot hide a tampered copy.
- Global Util, installer/stage precedence, Options/Optimized/reset/profile transactions, model hashes and unrelated LUT/profile storage paths stay unchanged.
- Normal x64 remains colocated. For x86 the EXE candidate is the x64 OptiScalerDx9Host.exe directory in OptiScaler64, not the original game's parent.

## Files

New production: `OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h`.

Production edits: `LemmylevniControls.h/.cpp`, `MochizukiProfilesMenu.h`, `DlssNr_Menu.cpp`, `NrEngineAssets.h`, `LmxxfBackend.cpp`, `lmxxf_runtime/LmxxfNrApi.h`, `mochizuki_runtime/MochizukiNrControls.h`, `mochizuki_runtime/MochizukiNrRuntime.cpp` under their existing backend/menu locations.

New tests: `tests/test_mochizuki_storage_roots20.py`, `tests/mochizuki_storage_roots20.cpp.in`. Existing fixture integration: `tests/test_mochizuki_model_alias20.py`, `tests/mochizuki_model_alias20.cpp.in`, `tests/optimized_alias_menu_flags.cpp.in`, `tests/optimized_alias_profile.cpp.in`; keep their assertions while making their simulated process module root stable. Trust tests: `tests/nr_engine_assets.cpp`. Workflow: `.github/workflows/birim-testleri.yml`, add a distinct twelfth CPU step.

## Acceptance

Actual unchanged production-function RED before edits, then GREEN with original assertions. Cover copied roots, normal x64/x86, local precedence, invalid/reparse candidates, no-data default, filesystem changes between host selection and Create, same/different second binding, invalid Create, early data/log access, legacy capability boundaries, ACO retry preservation, and publication failure with Optimized retained. Split-root tests verify the copied DLL using real portable SHA-256; official model weights remain the existing explicitly labeled fixture boundary. Parent owns broad gates, commit and checkpoint after independent review.

## Final reviewed refinements

Known installation-root junction ancestry is supported; owned relative data/receipt/runtime/model/shader links are refused. Windows path identity uses wide ordinal case-insensitive comparison and normalizes trailing separators. The local growing module query is shared by host/runtime and preserves drive/UNC/extended separators; it does not change global Util or AmdBridge.

Runtime root access, cached log writes and BuildMarker cleanup revalidate the selected root. Repair may restore the same selected root; no later fallback or per-session switching is added. There is no claim of new atomic protection against concurrent filesystem replacement between a check and an I/O call.

Host admission failures use existing retry backoff before verbose COM calls. Menu checks preserve unavailable results and revalidate state at one second or on manual request. Native Windows filesystem semantics, full Windows builds and real game/GPU acceptance remain parent-owned gates.
