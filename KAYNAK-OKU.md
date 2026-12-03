# Lemmylevni kaynak kodu

Bu depo / arşiv Lemmylevni Edition'ın (OptiScaler çatalı + Mochizuki NR + Daniel NR/MFG + MFG Unlocker +
XeFG/XeLL + ANR FG bağlantısı + F5 hareket motoru + OpenSR) kaynağıdır. Bu kaynak arşivi **Lemmylevni 1.1.7**
sürümüne aittir (sabit dal `kaynak/1.1.7`). 1.1.7.1 kaynağı `kaynak/1.1.7.1` dalındadır; sürüm `OptiScaler/resource.h` ve `packaging/v117/assemble.py` içinde 1.1.7.1'dir. Sürüm numaralandırması 1.5.x serisinden sonra 1.1.x olarak yeniden
başlamıştır; 1.1.x daha yenidir.

## 1.1.7 derleme ve paket
- Çekirdek ve x86 köprüler: `.github/workflows/optiscaler.yml` (`build` işi) ve `.github/workflows/bridge-117.yml`.
- Paket: `packaging/v117/assemble.py` mühürlü 1.1.6 tam paketinden 1.1.7'yi kurar; kurucu düzeltmesi
  `packaging/v117/model-ownership.ps1` buradan paketteki `installer/h024/transaction.ps1` dosyasına eklenir.
- Testler: `tests/test_installer_windows117.py` (gerçek Windows kurucu işlemleri, 4 yol),
  `tests/test_installer_recovery1171.py` (kesinti ve kurtarma, 16 durum), `tests/test_nr_handover1171.py` (NR geçişi RED/GREEN),
  `tests/dynamic_mfg_invariants1171.cpp`,
  `tests/installer_model_ownership117.ps1` + `tests/check_model_ownership117.py` (RED/GREEN),
  `packaging/v117/check-package.ps1`.
- Yayın: `release-draft-117` işi yalnız taslak oluşturur; yayımlama elle yapılır.

Aşağıdaki bölümler 1.5.x döneminden kalmıştır ve tarihsel bilgidir.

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
