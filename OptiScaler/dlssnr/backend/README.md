# Mochizuki NR

The AMD NR bridge has one implementation. `Kind.h` maps automatic, unknown and legacy
selections to Mochizuki. Explicit `off` or `none` disables the bridge. The independent
`[DlssNr]` switch `Enabled=false` stays disabled on upgrade.

Build the runtime with `tools\build-mochizuki-runtime.cmd exports\mochizuki-runtime`.
Install `MochizukiNrRuntime.dll` and `dlssnr-amd\` beside the matching OptiScaler core.
For 32-bit games these files live beside the 64-bit host in `OptiScaler64\`.
The loader resolves `MochizukiNrGetApi` and checks `MZ_NR_ABI_VERSION` against
`mochizuki_runtime/MochizukiNrApi.h`. A mismatched runtime cannot process a frame.
Keep the core and runtime together when upgrading or restoring a build.

The Vulkan runtime owns its network and logs to `mochizuki_nr.log`. The D3D12 bridge
records inputs and outputs around the submission split. See the [submission notes](../submission/README.md).
For games without an upscaler, `PresentWithoutUpscaler` selects processing on the final image.
The RenoDX keys, types, bounds and defaults live in `MochizukiRenoKeys.inc`.
The two model files are `dlssnr.bin` and `dlssnr-small.bin`. RDNA2 INT8 is a mode of the
same runtime.

Run `python -B tests/lemmylevni2/run.py` for selection, ABI and source checks.
