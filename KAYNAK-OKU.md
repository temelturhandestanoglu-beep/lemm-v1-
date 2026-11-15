# Lemmylevni kaynak kodu

Bu depo / arşiv Lemmylevni Edition'ın (OptiScaler çatalı + Mochizuki NR + MFG Unlocker + XeFG/XeLL + ANR FG
bağlantısı) kaynağıdır. Bu kaynak arşivi **Lemmylevni 1.5.9** sürümüne aittir.

## Kimlik
- Git deposunda kimlik `git rev-parse HEAD`'dir.
- Kaynak zip'inde (`.git` yok) kimlik, sürüm yayını sırasında arşive eklenen `SOURCE_REVISION.txt` (commit) ve
  `SOURCE-SHA256.json` (her dosyanın SHA-256'sı ve boyutu) dosyalarıdır. Derleme betikleri
  (`packaging/h025/rebuild/source_identity.py`, `tools/build-*-cross.py`) bunları okur.
- Bu iki dosya depoda tutulmaz; her arşivde o arşivin commit'i için üretilir (`.github/workflows/yayin.yml`).
  1.4.5'ten kalan eski kopyalar `provenance/1.4.5/` altındadır (tarihsel, geçerli değil).

## Derleme
- OptiScaler.dll: `.github/workflows/optiscaler.yml` (clang-cl + xwin, Linux'ta çapraz).
- MochizukiNrRuntime.dll: `.github/workflows/mochi-runtime.yml` (`packaging/h025/rebuild/build-mochizuki-cross.py`,
  glslang 16.5.0; Interleaved shader'ları `third_party/mochizuki/windows/shaders/renodx-fast`).
- 32-bit vekil: `.github/workflows/x86-proxy.yml`.
- Tam paket için `packaging/v159/build.py --help` komutunu kullan. Girdiler 1.5.8 paket ZIP’i, ANR B16 eklentisi, aynı kaynak sürümünden çekirdek derlemesi ve regresyon raporudur. Kurulum ve geri alma testi `packaging/v159/test_install.py` dosyasındadır.

## Lisanslar
- OptiScaler ve bu çatal: GPL-3.0. Mochizuki DLSSNR-AMD (`third_party/mochizuki`): MIT. MFG Unlocker: MIT (gömülü
  Intel XeSS FG verisi MIT değildir). Ayrıntı: paketteki `Licenses/`.
- NVIDIA dosyaları (model, Streamline), ANR ikili dosyaları ve Intel'in DLL'leri depoda değildir.

## Test
- Yazılım Vulkan (SwiftShader) RenoDX testleri: `tests/renodx_sdr_copy_140.py`, `tests/renodx_interleaved_149.cpp`.
- Oyun / GPU testi yalnız kullanıcı tarafında yapılır; bu kaynakta doğrulanmış sayılmaz.
