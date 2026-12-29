# Lemmylevni 2.1.22

[Kurulum ve ayarlar](lemmylevni/OKU.md) · [Yayımlanmış sürümler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases) · [Test kayıtları](evidence/2.1.22/README.md) · [Yazılım denetimi](docs/DENETIM.md)

Bu ağaç 2.1.22 ürün kaynağıdır. Tam kurulum için ilgili sürüm sayfasında sunulan **Lemmylevni-2.1.22-Tam-Kurulum.zip** dosyasını kullanın. GitHub’ın otomatik kaynak arşivi oyun kurulumu için gerekli iki modeli içermez.

| Konu | Doğrudan bağlantı |
|---|---|
| Geçişler, hale, ten ve ayarların korunması | [Menü](evidence/2.1.22/MENU-TAM.md) · [Oturum ve ölçüm](evidence/2.1.22/OTURUM-VE-OLCUM.md) |
| Boiling ve #503 | [İş yükü](evidence/2.1.22/GHOST-HIZ.md) · [Ayrı filtreler ve birleşik deney](evidence/2.1.22/GHOST-LAB.md) |
| Eski oyunlar ve kararlılık | [CoD2](evidence/2.1.22/COD2.md) · [W3](evidence/2.1.22/W3.md) · [Açılış](evidence/2.1.22/KARARLILIK.md) |
| Uyumluluk ve paket kapsamı | [Yedi madde](evidence/2.1.22/YEDI.md) · [OpenSR 0.1.6 ve OpenFG 0.1.5](evidence/2.1.22/RUNTIME.md) · [Temizlik](evidence/2.1.22/TEMIZLIK.md) |

<details>
<summary>OpenNR projesinin devralınan tanıtımı, kaynakları ve lisans bilgileri</summary>

Aşağıdaki sürüm ve özellik listesi üst projenin tarihsel kaydıdır. Lemmylevni paketinin kapsamı için yukarıdaki kurulum kılavuzunu kullanın.

An [OptiScaler](https://github.com/optiscaler/OptiScaler) fork for AMD Radeon cards, part of the OpenNR project. Games
that ask for DLSS get NVIDIA's DLSS 5 neural rendering (NR) networks and DLSS Ray Reconstruction, run on AMD hardware
by open and community runtimes. Everything else OptiScaler does (FSR, XeSS, frame generation, spoofing) is still here.

This README covers what the fork adds. For OptiScaler itself, see the
[upstream project](https://github.com/optiscaler/OptiScaler) and its wiki.

Discord: <https://discord.gg/wYhvS3JSHM>

Ko-fi: <https://ko-fi.com/T6T213OVFE>

## Supported GPUs

| Feature | Radeon cards |
|---|---|
| NR, mochizuki 0.1.1-alpha-hotfix (Vulkan) | RX 9000; RX 7000, RDNA3 APUs and RX 6000 (INT8) on experimental networks |
| Ray Reconstruction, OpenRR 0.2.0 | RX 9000 (RX 7000 and RDNA 3.5 experimental), D3D12 and Vulkan games |
| Ray Reconstruction, FSR-RR (AMD Ray Regeneration) | RX 9000 |
| Super Resolution, OpenSR 0.1.2 (DLSS SR presets K, L, M) | RX 9000 (RX 7000 and RDNA 3.5 experimental), D3D12 games |
| Frame generation, OpenFG 0.1.1 (DLSS-FG presets C and A) | RX 9000 (RX 7000 and RDNA 3.5 experimental), D3D12 games; D3D11, Vulkan and 32-bit games experimental |

## Install

Follow the [Lemmylevni installation guide](lemmylevni/OKU.md) for your architecture.
Use a clean source folder for the installer. Run `KUR.bat` with the game closed.
Keep the core and the Mochizuki runtime from the same build together.

## Features

- **AMD NR** uses [Mochizuki](https://gitlab.com/mochizuki0323/DLSSNR-AMD) through Vulkan.
  Existing engine choices migrate to `NrBackend=mochizuki`. An explicit `off` or `none` and `Enabled=false` are respected.
- **NR before upscaling, or on the final image** in games without an upscaler (D3D9, D3D11, D3D12, Vulkan, OpenGL).
- **OpenSR**: our own DLSS Super Resolution runtime (GPL-3.0-or-later), presets K, L and M built from the game's
  `nvngx_dlss.dll` 310.5 or newer (310.2 and 310.3 carry K alone). Off by default; settings in `[OpenSR]`.
- **OpenFG**: our own DLSS Frame Generation runtime (GPL-3.0-or-later), built from the game's `nvngx_dlssg.dll`, up to
  6X (`FGOutput=openfg`). Settings beside `FGOutput` in `[FrameGen]`; D3D11 through the D3D12 bridge, Vulkan (on the
  game's own swapchain with `OpenFGVulkanNative`), final image and 32-bit games are experimental and off by default.
- **OpenRR**: our own DLSS Ray Reconstruction runtime (0.2.0, GPL-3.0-or-later), built from the game's `nvngx_dlssd.dll` 310.9.1. When it
  can't run, Ray Reconstruction falls back to FSR-RR. In D3D12 games mochizuki runs on its denoised image by default. `Mode` picks New (default, cheaper kernels, about 8% faster at a small measured loss of precision) or Legacy. On RX 9000
  in D3D12 New runs TheAutomatic's ACO kernels by default and Legacy 0.1.7's (`Compiler`). Settings in `[OpenNR-RR]`.
- **Foveated NR** (experimental, off by default, `Foveation`): the network runs at full density in the centre and lower
  toward the edges, about 15 to 35% less neural pass time. mochizuki before the upscaler, also with OpenRR in D3D12
  games and on the final image in D3D11 and D3D12.
- **FSR SDK 2.4**: FSR 4.1.2 upscaling, frame generation 4.0.2 and Ray Regeneration 1.2.1 as FSR-RR
  (`Dx12Upscaler=fsr-rr`).
- **XeSS multi frame generation** up to 8X on AMD cards (`FGOutput=xefg`).
- **RenoDX colour controls** in Mochizuki and optional **person protection** (`NrPersonPartition`).
- **Hardware lines in the FPS overlay** (GPU, CPU and RAM, off by default, `FpsOverlayGpu/Cpu/Ram` in `[Menu]`).
- **32-bit games**: D3D9, D3D10, D3D11 and OpenGL through the proxies in `x86\` and a 64-bit host
  ([tools/dx9-x86/README.md](tools/dx9-x86/README.md)).
- An NR toggle key (Numpad 5), a neural pass timer on the FPS overlay, an optional "NR ON" badge, and a screenshot key
  (F6) that saves the frame with NR applied.

Every key is documented in `OptiScaler.ini`, next to its default. On NVIDIA cards the fork can drive NVIDIA's own
DLSS-NR instead; see [INSTALL-DLSSNR.md](INSTALL-DLSSNR.md).

## Building

Visual Studio with the v143 toolset, `Release|x64`, after `git submodule update --init`. Keep `tools\` beside the
solution, a pre-build step runs from it.

- `tools\build-mochizuki-runtime.cmd exports\mochizuki-runtime` builds the mochizuki runtime (MSVC prompt, Vulkan SDK
  1.4.357 or newer, Python).
- `tools\build-person-worker.cmd` builds the person protection worker.
- `tools\PACKAGE_RELEASE.ps1` makes the release zip.

OpenRR, OpenSR and OpenFG are built from their own repositories. CI checks formatting with clang-format 22 under `OptiScaler/`.

## Credits

- [OptiScaler](https://github.com/optiscaler/OptiScaler) by cdozdil and contributors, which everything here is built
  on. It uses [FreeType](https://gitlab.freedesktop.org/freetype/freetype) under the FTL.
- [Dagherbou/OptiScaler_DLSSNR](https://github.com/Dagherbou/OptiScaler_DLSSNR), which first put DLSS-NR into
  OptiScaler, and [wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass](https://github.com/wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass),
  which added the pre-SR multipass pipeline.
- [MatheusGViana](https://github.com/MatheusGViana/dlss-5-amd-project) and
  [TheAutomatic](https://github.com/TheAutomatic/dlss-5-amd-project): the AMD bridge, multi-slot scheduling, the D3D12
  state freeze and restore, and person protection.
- Kien, for earlier integration work. See [the MIT notice](Licenses/Kien-MIT.txt).
- [mochizuki0323/DLSSNR-AMD](https://gitlab.com/mochizuki0323/DLSSNR-AMD) (MIT), vendored under `third_party/mochizuki`.
- [burak113/OptiScaler](https://github.com/burak113/OptiScaler/tree/ffx-denoise-experimental): FSR-RR.
- [Coldwood1026/OptiScalerDp4aUnlock](https://github.com/Coldwood1026/OptiScalerDp4aUnlock): the XeFG multi frame
  generation unlock and pacing. YiBoF added its Intel Arc support.
- [RenoDX](https://github.com/clshortfuse/renodx) by clshortfuse: the colour composition in `dlssnr.hlsl`.
- [FoveatedDLSS5](https://github.com/maximedgoulet/FoveatedDLSS5) by maximedgoulet (MIT): the warp behind foveated NR.
- Person protection models: PP-HumanSeg (Apache-2.0) and YuNet (MIT) from the OpenCV Zoo, Ultralytics YOLO11n-seg
  (AGPL-3.0), run by ONNX Runtime (MIT). See `third_party/onnxruntime/README.md`.

NVIDIA's DLSS binaries and model weights are not redistributed. FidelityFX, XeSS and the DirectX Agility SDK keep
their own licences, in `Licenses/`.

## License

GPL-3.0, the same as OptiScaler. See `LICENSE`.

</details>
