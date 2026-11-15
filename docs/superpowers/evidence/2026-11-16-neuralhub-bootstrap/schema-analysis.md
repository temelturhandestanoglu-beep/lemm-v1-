# NeuralHub v0.9.0-pre3: settings and FG-only isolation evidence

Static inspection only. No DLL execution or GPU/game validation was performed. No product source was changed.

## Source identity

The manager came from the recovered v0.9.0-pre3 installer. That installer is byte-identical to the setup EXE inside the currently supplied ZIP:

| Item | SHA-256 |
| --- | --- |
| Installer | `224e9edc7d903e1f5419332e53220f499030e5c280d3a575df45d91e8c0d885b` |
| Manager, 32,789,504 bytes | `6e8132903f46506bf009681bdbbddb4c7bedfe792e9b4ecfe790bacb8f049fef` |
| Embedded stub and supplied version.dll | `530a782626d82c1015b5eb76faefe08c182b1f5daf5ea4cb66c9365cda7f88e2` |
| Supplied neuralhub_host.dll | `5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b` |
| Raw extracted settings schema | `83e3837762cff710c008008f1a1226ae17c97a63efbda30b39cbdca92b6afdc0` |

The complete JSON schema occupies raw file offset `0x511918`, length `32776` in the manager. It parses as version 1 with exactly 62 keys. `schema-embedded.json` preserves those bytes. `schema-provenance.json` records identities.

Its own `doc` says this is the one settings schema, from which `gen_settings.py` generates `settings_schema.h` (the DLL table) and `SETTINGS.md`; the manager embeds this schema to build settings pages. Its `profile` identifies this as the release schema with experimental keys removed. This is evidence about the supplied release, not a claim about every internal/debug build.

## Documented settings do not expose a headless, FG-only bootstrap

| Key | Default | Documented relevant effect |
| --- | --- | --- |
| `Enhancement.Provider` | `DLSS-NR` | `Off` disables the Neural Rendering provider. |
| `RayReconstruction.Provider` | `DLSS-RR` | `Passthrough` means ray reconstruction is not offered to the game. |
| `Upscaling.Provider` | `Passthrough` | The game's own upscaler is used, but a game asking for DLSS receives FSR. This does not mean NGX calls are forwarded unchanged. |
| `FrameGeneration.Provider` | `DLSS-FG` | `Off`, `DLSS-FG`, `FSR-FG`; schema marks provider changes as requiring restart. |
| `Compatibility.GpuSpoof` | `Off` | `Off`, `Streamline`, `All`; controls which callers see the NVIDIA adapter identity. |
| `Overlay.ToggleKey` | `End` | Changes the overlay hotkey. There is no disabled/none value in the schema. |

There is no schema key that independently disables NGX frontend registration, module redirection, FFX frontend registration, the Present frontend, or all hooks. There is no overlay enabled/disabled key. Debug keys are fully included in the 62-key schema and provide tracing, input state, exposure, residency, and model controls; they do not provide these isolation controls.

Config file rules from the schema: global settings are `<store>\settings.ini` (manager-owned, DLL reads only); per-game overrides are `neuralhub.ini` in the game folder; old no-store loading reads only game-folder `neuralhub.ini`. Debug keys read from game INI then global INI. The old filename is `dlssnr_on_amd.ini`.

## Stage enable flags do gate some early interceptions

All host addresses below are RVAs; image base is `0x180000000`. Disassembly excerpts are in `schema-stage-gates.asm`.

| Flag RVA | Exact controlling comparison | Setter evidence |
| --- | --- | --- |
| `0xb76bfc` | `Enhancement.Provider == DLSS-NR` | Read key at `0x1353d`, compare at `0x1355b`, `sete` store at `0x135ad`. |
| `0xb76e70` | `Upscaling.Provider == DLSS-SR` | Read key at `0x1ffe9`, compare at `0x20007`, store at `0x20114`. |
| `0xb78578` | `Upscaling.Provider == FSR` | Read key at `0x3bd55`, compare at `0x3bd73`, store at `0x3be49`. |

Common bootstrap at `0x609a9`–`0x609c2` ORs these flags. If any is enabled it launches the early FSR and XeSS interception workers (`0x13070` and `0x41d70`) at `0x609e5` and `0x60a23`. Therefore `Enhancement=Off` plus `Upscaling=Passthrough` can skip these particular early workers. It would be incorrect to say every hook is unconditionally installed for every provider combination.

This is not full isolation. The alternate branch `0x60a51`–`0x60a9b`, taken with all three flags disabled, launches worker `0x13220`. That worker calls the interception helper for `kernelbase.dll!LoadLibraryExW` at `0x13261`, and conditionally for `d3d12.dll!D3D12CreateDevice` at `0x132a7`. The global NGX registrar is separately invoked earlier at `0x60924`; its enable flag is set at `0x335f8`. The parent analysis separately traces NGX registration to active redirection.

## FG itself requires and starts the Present frontend

This is a static call-chain proof of the hook installation attempt, not a claim that installation succeeded on real Windows. Excerpts are in `schema-present-overlay-chain.asm`.

1. `0xb2a0` registers the frontend named `DXGI Present (D3D12)` as stage **3** (`0xb34d`–`0xb359`). Its startup callback is `0xb0b0` (`0xb314`–`0xb31b`, copied into the stage-3 descriptor).
2. FG registrar `0x564e0` puts requirement callback `0x5be20` into its addon descriptor at `0x566b8`–`0x566bf` and registers that descriptor in the common addon list. Its record flags at offset `+0x14` are zero, so it is included in the common bootstrap requirement loop.
3. `0x5be20` is only six instructions: it sets `*r9 = 0`, computes `edx == 3`, writes that Boolean as a 32-bit value to `*r8`, and returns. It reads no provider, NR/SR/RR, spoof, or overlay setting. Its requirement for stage 3 is unconditional once the FG addon is registered.
4. Bootstrap `0x60ab5`–`0x60b5c` enumerates stages **0** and **3**, invokes every eligible addon requirement callback, and calls `0x8e2e0(stage)` whenever the output at `r8` is nonzero.
5. `0x8e4c0`–`0x8e4ef` iterates matching frontend-stage descriptors and actually calls their startup function pointers. This is not merely table construction.
6. Present startup `0xb0b0` checks only its once flag and launches worker `0xa5a0` through CreateThread at `0xb0e3`.
7. Worker `0xa5a0` waits for D3D12 and DXGI modules, builds a dummy swapchain, and if that succeeds calls hook helpers at `0xaf08` for `IDXGISwapChain::Present` (vtable slot byte offset `0x40`, detour `0xa060`) and `0xaf29` for `IDXGISwapChain1::Present1` (byte offset `0xb0`, detour `0xa300`). A missing dummy swapchain produces the explicit no-present-hook error at `0xaf3d`.

**Conclusion supported by this chain:** setting NR off, RR passthrough, SR passthrough, and GPU spoof off does not keep the host Present frontend dormant while using registered FG. Those provider settings are not consulted by FG's stage-3 requirement callback. The original stub reaches this same full-host bootstrap; using it solves private-call reproduction, but does not create a headless bootstrap mode.

## Overlay cannot be disabled by assigning zero to its hotkey

The schema offers only `Overlay.ToggleKey`, with displayed choices End, Home, Insert, Delete, Pause, ScrollLock, F9–F12. The host parser also accepts F1–F12 and numeric virtual-key codes, as shown by the diagnostic string at RVA `0xb1221c`.

The parser at `0x8f00` reads `Overlay.ToggleKey`, with fallback string `End` at RVA `0xb12301`. Numeric-key acceptance at `0x9082`–`0x9093` is restricted to values 1–255. A zero/unusable key reaches the fallback branch (`0x90c9`, `0x90f6`), whose final assignment is `edi = 0x23` at `0x918a` (VK_END). The diagnostic explicitly says the unusable value is replaced by End. Consequently `0` or an invalid name is not an evidence-backed overlay-disable mechanism.

The schema's `shownWhen`, empty-tab text, and overlay visibility flags control which rows/tabs are shown. They are not an API for disabling the overlay frontend or its input hooks.

## Limits

No published private SDK header or arbitrary internal function ABI was inferred or called here. Undocumented controls outside the complete release schema were not demonstrated. An unknown control cannot be treated as an implementation dependency. This work establishes specific settings behavior and a static Present activation chain for the supplied exact binaries. It does not establish safe coexistence with OptiScaler's own Present/NGX hooks, successful FG Create/Evaluate, or visible generated frames.
