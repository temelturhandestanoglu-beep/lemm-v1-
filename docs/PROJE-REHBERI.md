# Lemmylevni — proje rehberi

[Geliştirme sırası, kaynaklar ve araştırmalar](../DAL-ENVANTERI.md#çalışma-dizini) · [Oyun analizleri](../evidence/README.md)

## Güncel yayın · 2.1.20

[Ana paket](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.20) · [Sabit kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.20) · [15 test işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52145065267) · [Yayın denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52162654903)

`kaynak/2.1.20` ve `lemmylevni-2.1.20` aynı [`ad0e36ff6a0ab158e46c557c46843413590fe635`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ad0e36ff6a0ab158e46c557c46843413590fe635) kaydına bağlıdır. Geliştirme dalı `work/lemmylevni-2.1.20`. Test 3 üzerine dört Fast Pass yöntemi getirildi. Temiz kurulum standart Small ve Gerçek geçişlerle başlar. Sade V3, Ekstrapolasyon ve eski profiller korunur. Ortak Hızlı menüde yoktur.

[Kurulum](../README.md#kurulum) · [Ayarlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/lemmylevni/OKU.md) · [Test raporu](../evidence/2.1.20/README.md) · [Mochizuki hotfix kapsamı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/evidence/2.1.20/mochi/README.md)

`MochizukiRenoPassesMode=0` gerçek geçişleri seçer. Hızlı modda önce `MochizukiRenoFastUseExtrapolation` okunur. Açıkken Ekstrapolasyon kullanılır. Kapalıyken `MochizukiRenoFastVariant` anahtarının 0–4 değerleri sırasıyla Sade, Geri besleme, Karma, Düzenleme gücü ve Dönüşümlü seçer. Bu anahtar yalnız ana uygulamadadır. Eski profilin `MochizukiRenoFastMethod` değeri yöntemi kendiliğinden değiştirmez. Temel ve gelişmiş menüler aynı seçiciyi kullanır.

[İki menünün testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/tests/lemmylevni2/nr_menu218.py) · [Profil geçişleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/tests/lemmylevni2/profile218.py) · [Görüntü koruma denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/tests/lemmylevni2/visual220.py)

[Yayın notları ve çalışma kayıtları](arsiv/2026-12-30/README.md) · [2.1.20 kurulum ZIP’i](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.20/Lemmylevni-2.1.20-Tam-Kurulum.zip)

<a name="güncel-temel--2122"></a>

## 2.1.22 · Yeni sürümün kod tabanı

Yeni sürüm [2.1.22 kaynak kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/63312fbb6eed0e4ce8f803119dc171c88f5ac9be) üzerinde geliştiriliyor. [2.1.20](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/ad0e36ff6a0ab158e46c557c46843413590fe635) kararlılık karşılaştırması ve geri dönüş için korunuyor. [Yayın değişikliği ve test bağımlılıkları](arsiv/2026-12-30/BAKIM.md)

[Doğrulama raporu](../evidence/2.1.22/README.md) · [GitHub geçmişi](../evidence/2.1.22/GITHUB-GECMISI.md) · [Kurulum ve ayarlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/lemmylevni/OKU.md)

[2.1.22 arşiv notları](../docs/arsiv/2026-12-30/notlar/2.1.22.md) · [Sabit kaynak `kaynak/2.1.22`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.22) · [Etiket `lemmylevni-2.1.22`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/lemmylevni-2.1.22)

Ürün kaydı [`63312fbb6eed0e4ce8f803119dc171c88f5ac9be`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/63312fbb6eed0e4ce8f803119dc171c88f5ac9be)

[Ana testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52541181277) · [İzole deneyler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52541180871) · [Yayın doğrulaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52561062029)

Temiz kurulum standart Small ve tek gerçek geçişle başlar. Sade ve Ekstrapolasyon için ayrı güç değerleri kaydedilebilir. Boiling Filter ve `#503` birbirinden bağımsızdır ve başlangıçta kapalıdır.

<a name="güncel-temel--2121"></a>

## Tarihsel kayıt · 2.1.21

[2.1.21 arşiv notları](../docs/arsiv/2026-12-30/notlar/2.1.21.md) · [Sabit kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.21) · [15 test işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52257634392) · [Yayın denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52271901720)

`kaynak/2.1.21` ve `lemmylevni-2.1.21` aynı [`9532cdcd5d791e10b106ff6b1c886a3a044bd35a`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/9532cdcd5d791e10b106ff6b1c886a3a044bd35a) kaydına bağlıdır. Geliştirme dalı `work/lemmylevni-2.1.21`. Temiz kurulum standart Small, tek gerçek geçiş ve Orijinal profil ile başlar. Yedi geçiş yöntemi korunur. Üç yeni görüntü seçeneği kapalıdır.

[Kurulum](../README.md#kurulum) · [Ayarlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/9532cdcd5d791e10b106ff6b1c886a3a044bd35a/lemmylevni/OKU.md) · [Test raporu](../evidence/2.1.21/README.md) · [Geliştirme ölçümleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/9532cdcd5d791e10b106ff6b1c886a3a044bd35a/evidence/2.1.21/README.md) · [Paket incelemesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/9532cdcd5d791e10b106ff6b1c886a3a044bd35a/evidence/2.1.21/PAKET-TARAMASI.md)

Görüntü profili elle girilen değerlerin bir kopyasını değiştirir. Orijinal ve %0 profil gücü bağımsız korumaları kapatmaz. Çift taraflı hale koruması gerçekten etkinleştiğinde eski parlak kenar filtresi aynı karede atlanır. Sade V3 korunur. V4 denemeleri pakete alınmadı.

Windows denetimleri 2.1.19’u model ve karşılaştırma kaynağı olarak kullanır. [2.1.20’den doğrudan yükseltme ve kaldırma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/9532cdcd5d791e10b106ff6b1c886a3a044bd35a/tests/lemmylevni2/upgrade220_221.ps1) ayrıca sınanır. Yayın, test edilen ZIP’i bağımsız kurulumla dosya dosya karşılaştırır. CPU, WARP ve yazılımsal Vulkan sonuçları fiziksel kartta oyun içi görüntü, FPS veya gecikme ölçümü sağlamaz.

## 2.1.19

[Kurulum](../README.md#kurulum) · [Kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.19) · [Testler ve açık bulgular](../evidence/2.1.19/README.md)

[08e6440e](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/08e6440e1a0250d5216ef05683cd36f4d92cb896) kaydında Gerçek geçişler, Sade ve Ekstrapolasyon ayrı seçimlerdir. Standart Small varsayılandır. RX 9000 için OPTIMIZED ağlar isteğe bağlıdır. ACO veya gerekli dosyalar eksikse aynı ailenin standart ağı kullanılır. [Mochizuki dosya dökümü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/08e6440e1a0250d5216ef05683cd36f4d92cb896/third_party/mochizuki/UPSTREAM.md) ve [paket farkları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/08e6440e1a0250d5216ef05683cd36f4d92cb896/tests/lemmylevni2/delta219.tsv) kaynak denetimine dahildir.

NR dizini temiz kurulumda 2.324 dosyadır. ZIP içinde bu dizinde 1.461 dosya bulunur. Kurucu 863 kopyayı doğrulanmış dosyalardan oluşturur. [İz seçeneği kaldırıldı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/08e6440e1a0250d5216ef05683cd36f4d92cb896/evidence/2.1.19/hayalet/SONUC.md). Yeni hızlı ağların oyunda Sade ile ölçümü açıktır.

## 2.1.18

[Kurulum](../README.md#kurulum) · [Kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.18) · [Testler ve açık bulgular](../evidence/2.1.18/README.md)

[4f4caf75](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/4f4caf75cc7c102290cd331e74d5c32c5a9f095f) kaydında üç geçiş modu var. Gerçek geçişler varsayılandır. `MochizukiRenoPassesMode=1` ve `MochizukiRenoFastUseExtrapolation=false` Sade’yi seçer. İkinci değerin açık olması Ekstrapolasyon’u seçer. Parlak kenar koruması Sade’deki yeni kuralla, diğer iki yöntemde önceki süzgeçle çalışır.

- [2.1.17 Ekstrapolasyon](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/470134b9f015f512f67a7b077c7961140f268a57) ve [Sade testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ea48b704de73912175f1dfc24855f71175c049ae) sabit kaynak geçmişindedir.
- [Önceki oyun kayıtları](../evidence/2.1.17-sade/oyun-analizi/24-aralik.md) ve [2.1.18 dosya farkları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/4f4caf75cc7c102290cd331e74d5c32c5a9f095f/tests/lemmylevni2/delta218.tsv)

- [Denenip elenen yöntemler](../evidence/2.1.17-sade/ARASTIRMA.md#elenen-yöntemler). Yeni bir hızlı geçiş denemeden önce okuyun.
- [Geliştirme kuralları](../AGENTS.md) ve [dal envanteri](../DAL-ENVANTERI.md)
- [Oyun analizleri](../evidence/README.md) ve [önceki çalışmalar](../evidence/arsiv/README.md)

<details>
<summary>3 Aralık 2026 tarihli 1.1.7.2 teknik rehberi</summary>

Bu belge, projeyi devralan her ajan ya da geliştiricinin önce okuması içindir. 3 Aralık 2026 tarihinde 1.1.7.2 taslak ön sürümü için hazırlanmıştır. O tarihte 1.1.7 ve 1.1.7.1 de taslaktaydı.

İçerikteki bilgilerin kaynakları:
- doğrudan kaynak koddan okunanlar,
- CI kayıtlarıyla doğrulananlar,
- "bilinmiyor" ya da "doğrulanmadı" diye işaretlenenler.

## 1. Amaç

Hedef: AMD ekran kartlarında, özellikle RX 9070 XT / RDNA4 ve 1440p çözünürlükte, aşağıdakileri tek kurucuyla ve geri alınabilir biçimde sunmak.
- NVIDIA DLSS 5 Neural Rendering (NR) modelini çalıştırmak
- Çok kareli kare üretimi (MFG)
- Modern yükselticiler

Bu amaç hem modern DX12 oyunları hem de eski DX9, DX11 ve OpenGL oyunlarını (x86 dahil) kapsar.

Taban: OptiScaler (GPL-3.0). Lemmylevni üstüne şunları ekler:

| Bileşen | Kaynak | Lisans | Konum |
|---|---|---|---|
| Mochizuki NR (DLSSNR-AMD) | mochi, `third_party/mochizuki` | MIT | Ayrı DLL: `MochizukiNrRuntime.dll` |
| Daniel NR/MFG | NeuralHub (Danielblnc) | Kapalı, ücretli | Kullanıcı kurar; paket kurucuyu `Ekler/` altında taşır. Daniel kodu değiştirilmez |
| XeFG / XeMFG | Intel XeSS FG SDK, MFG Unlocker | MIT (Intel veri dosyaları hariç) | `OptiScaler/framegen/xefg`, `framegen/dlssg/MfgUnlock.*` |
| ANR FG | Apex Neural Rendering | Kapalı ikili | Paket `bundled/OptiScaler/custom/Apex Neural Rendering FG` |
| F5 hareket motoru | janblade/OptiScaler-F5-DLSSNR-Multipass `4d72d53` | GPL-3.0 | `OptiScaler/legacy_motion`, adaptör `dlssnr/amd/F5*` |
| OpenSR | OpenSR 0.1.0 | Bkz. `runtime-opensr/` | `OptiScaler/upscalers/opensr`, `OpenSrRuntime.dll` |
| FSR4 sürücü sağlayıcısı | AMD | | `OptiScaler/fsr4` |

## 2. Mimari şeması

```
Oyun (DX12 / DX11 / Vulkan / DX9-x86 / OpenGL-x86)
  │  proxy DLL (dxgi/version/winmm… x64; d3d9/dxgi/opengl32 x86)
  ▼
OptiScaler.dll (x64)                      x86 oyunlar: x86 proxy ──IPC──► OptiScalerDx9Host.exe (x64)
  ├─ hooks/ (D3D11, D3D12, DXGI, Vulkan, Streamline, NVNGX, FFX)          ve OptiScaler64/ altındaki x64 çalışma kökü
  ├─ inputs/ (oyunun DLSS/FSR/XeSS çağrılarını yakalar)
  ├─ upscalers/ (FSR2/3.1/4, XeSS, DLSS, OpenSR; Dx11wDx12 ve VkwDx12 köprüleri)
  ├─ dlssnr/ ── NR geçişi (yükseltmeden sonra)
  │     ├─ backend Mochizuki ─► MochizukiNrRuntime.dll + dlssnr-amd/CC_*.bin modelleri
  │     ├─ backend Daniel ────► NeuralHub runtime (kullanıcının kurulumu)
  │     ├─ amd/AmdBridge, submission/ (komut listesi bölme, G1)
  │     └─ amd/F5* ──► legacy_motion (optik akış, sahne kesimi, güven maskesi)
  ├─ framegen/ (FSR-FG ffx, DLSSG/Streamline → XeFG/XeMFG, ANR, Daniel MFG)
  ├─ low_latency/, gpu_time/, diagnostics/
  └─ menu/ (Insert menüsü; Türkçe metinler)
Kurucu: KUR.bat → installer/h024/*.ps1 (işlem, geri alma, model hazırlama)
```

## 3. Kaynak kodu organizasyonu

Kod hattı `work/*` ve `kaynak/*` dallarındadır. Başlıca dizinler:
- `OptiScaler/`: çekirdek DLL. NR modülü `dlssnr/` altında (bkz. `OptiScaler/dlssnr/README.md`). Kaldırma prosedürü ve çağrı noktaları o dosyada.
- `third_party/mochizuki`: Mochizuki NR runtime (MIT).
- `third_party/lmxxf`: emekli NR arka ucunun kalıntıları. Seçim artık Mochizuki'ye taşınıyor (`backend/Kind.h`).
- `third_party/minhook`, `third_party/onnxruntime`, `external/`: SDK'lar ve bağımlılıklar.
- `packaging/`: her sürümün paketleme betikleri, sürüm başına bir klasör (`v117` güncel). `h024` kurucu katmanıdır, `toolchain` sabit derleyici tarifidir.
- `tests/`: Python, PowerShell ve C++ testleri. Kurucu ve paket testleri `*117*` adlıdır.
- `docs/`, `evidence/`, `provenance/`: tarihsel tasarım notları ve kanıtlar.

## 4. Bileşenler ve sürümleri (1.1.7.2; bileşenler 1.1.7.1 ile aynı)

- **Çekirdek ve köprüler:** OptiScaler.dll, `opennr/x86/{d3d9,dxgi,opengl32}.dll` ve `OptiScalerDx9Host.exe`. Hepsi 1.1.7.1 commit'inden yeniden derlendi; PE sürümü 1.1.7.1. Dört parçalı sürüm için `tools/pe_version.py` ve runtime `ProductVersionAccepted` (`NrEngineAssets.h`) 1.1.N.M kabul eder.
- **MFG Unlocker:** 1.7.3 (DLL 1.7.3.5, SHA-256 `ae31d1d4…`, kaynak commit `75395377`). Pin ve değiştirme: `packaging/v117/mfg173.py`. 1.1.7'de 1.7.2.19 vardı.
- **FSR Frame Generation:** `amd_fidelityfx_framegeneration_dx12.dll` 4.0.2.4555 ve `amd_fidelityfx_loader_dx12.dll` 2.3.0.4555 (AMD FidelityFX SDK v2.4.0, commit `7539ae8b`, `Kits/FidelityFX/signedbin`). Pin ve değiştirme: `packaging/v117/ffx240.py`. FSR 4 yükseltici 4.1.2.4555 ve Vulkan FFX dosyaları değişmedi.
- **XeSS/XeFG/XeLL:** libxess_fg 1.3.1.78, XeLL 1.3.2.10 (1.1.6'dan devralındı).
- **Devralınan ikililer:** MochizukiNrRuntime.dll ve Mochi 1.1.0 model araçları 1.1.6'dan sabit SHA-256 ile devralındı, yeniden derlenmedi. Tam liste: paketteki `BUILD-INFO.json` (`payload_roles`) ve release'teki `DOSYA-LISTESI.tsv`.
- **Mochi modelleri:** Kurulum sırasında `nvngx_dlssnr.dll` içinden çıkarılır, delta ve INT4 araçlarıyla üretilir. Sabit SHA-256 değerleri `installer/h024/mochi110-assets.ps1` içindeki `Get-Mochi110Pins` fonksiyonundadır.

## 5. NR ve FG motorlarının çalışma mantığı

### NR (Neural Rendering)
- **Sıra:** NR geçişi yükseltmeden **sonra** çalışır. Çağrı noktaları:
  - `inputs/NVNGX_DLSS_Dx12.cpp`
  - `upscalers/IFeature_Dx11wDx12.cpp`
  - `upscalers/IFeature_VkwDx12.cpp`
- **Arka uç seçimi:** `[DlssNr] NrBackend`. Değerler:
  - `auto`, `mochizuki` ve eski `lmxxf` → Mochizuki
  - `daniel` ve `neuralhub` → Daniel
  - bilinmeyen değer → Off (kapalı)

  Seçim tek başına modelin hazır olduğu anlamına gelmez. Model varlığı `OptiScaler/h024-assets.json` makbuzundan okunur (`NrEngineAssets.h`).
- **Mochizuki:** Modeller oyun klasöründeki `dlssnr-amd/` altındadır: Silver/Small, FP8, Optimized ve INT4 türleri.
- **Motor geçişi (`AmdBridge.cpp`, `Live::Owner`):** Yeni motor, eskisi `Quiescent` olunca devralır. 1.1.7.1'den beri kalıcı hata almış, işi olmayan, kapanmayan ve cihazı kaybolmamış Daniel arka ucu "park edilmiş" sayılır ve geçişi engellemez (`dlssnr/backend/NrHandover.h`). Cihaz kaybı ya da durumu bilinmeyen GPU işi varsa güvenli tarafta beklenir. 5 sn'yi aşan bekleme bir kez `NR handover waiting >5s` ile loglanır.
- **Present beklemesi (1.1.7.2):** Her Present, önceki karenin NR/kılavuz işini bekler. `NrQueueBudgetMs=-1` (varsayılan) iken FG açık veya kapalı ortak son tarih `NrPresentWaitCapMs` (varsayılan 100 ms, 4000 = sınırsız); 4 s yetişmezse NR durur. 0–16 ms yalnız kullanıcı açarsa. 1.1.7.1'e kadar kılavuz karesinde gizlice 16 ms'ydi. Atlanan kare NR/F5 geçmişini sıfırlar ve FG'yi birkaç kare durdurur.
- **DX12 tamamlanma beklemesi (açık):** `menu_overlay_dx.cpp FinalImageFrameGen` `Render(pipelined=false)` çağırır; `Context::Frame` FG açıkken her karede o karenin GPU işini bekler (CPU ile GPU seri). D3D11 köprüsünde sıralı teslim (`pipelined`, `GuideReadQueue`, `GuideReadLease`) var. Plan: Claude projesi `claude/lemmylevni-dx12-tamamlanma-beklemesi-arastirma.md`.
- **Daniel:** NeuralHub runtime'ını kullanıcının kendi kurulumundan yükler. `DanielMFG` için `RuntimePath` ve `DataPath` mutlak yol olmalıdır.
- **G1 komut listesi bölme (`dlssnr/submission`):** NR işinin oyunun komut listesi içinde doğru noktaya yerleştirilmesi için listeleri bölüp sürdürür. Güvenli olmayan bir durumda bölme reddedilir ve sıradan SR yoluna dönülür (fail-closed).
- **F5:** Oyunun hareket vektörü veya derinlik verisi zayıf ya da yoksa (eski oyunlar) optik akış, sahne kesimi ve güven maskesi üretir. Çıktısı NR ve FG için kılavuz (guide) verisidir. F5'in kendi NVIDIA FG çıktısı ve doğal girdi kancaları alınmamıştır (`legacy_motion/NOTICE.txt`).

### FG (Frame Generation)
- **FSR-FG:** `framegen/ffx`.
- **DLSSG yolu:** Oyunun Streamline/DLSSG çağrıları yakalanır (`framegen/dlssg`). Arka uç XeFG/XeMFG olabilir (2x–6x, MFG Unlocker), ANR FG olabilir (`custom/Apex…/dlssg/nvngx_dlssg.dll`) ya da Daniel MFG olabilir.
- **Legacy ve modern XeMFG profilleri:** Farklı tempolama ve girdi bekleme davranışına sahiptir (`low_latency/Legacy*`, `proxies/XeFGPacing.h`).
- **Dinamik MFG:** `framegen/xefg/XeFG_Dynamic*.h`. 1.1.7.1'de modellenmiş yüklerle CPU değişmezlik testi eklendi (`tests/dynamic_mfg_invariants1171.cpp`); hata bulunmadı. Gecikme ölçümü oyunda doğrulanmadı.
- **XeMFG kurtarma (1.1.7.2):** Admission yolunda SetEnabled başarısız olursa `TryRecoverAdmission` önce onaylı Off ister, sonra olağan FG değişiklik yolu yeniden açar (30–480 kare aralık, SDK bağlamı başına en çok 8 deneme; cihaz/bellek/desteklenmeyen hatalar ve sayı değişikliği hatası denenmez). `framegen/xefg/XeFGAdmissionRecovery.h`.
- **NGX tutamakları:** `CreateFeature` çağıranın verdiği `*OutHandle` değerini okumaz ve ayırmaz; tutamak bağlama aittir ve yalnız başarıda yayımlanır (`tests/xess_supplied22.cpp.in`, `tests/test_ngx_outhandle1171.py`).

## 6. Grafik API destek matrisi

Kodda yolun var olduğu = ✓. Oyun testiyle doğrulanmış satır yok.

| API | Mimari | Yükseltici | NR | FG | Not |
|---|---|---|---|---|---|
| DX12 | x64 | ✓ | ✓ doğrudan | ✓ | Ana yol |
| DX11 | x64 | ✓ | ✓ Dx11wDx12 köprüsü | kısmi | Unity oyunlarında sorun raporu var |
| Vulkan | x64 | ✓ | ✓ VkwDx12 köprüsü / Vk | kısmi | FSR4 INT8 Vulkan yolu var |
| DX9 | x86 | — | x64 host üzerinden | Legacy XeMFG | `d3d9.dll` proxy, `OptiScalerDx9Host.exe` |
| DXGI (DX10/11) | x86 | — | x64 host üzerinden | Legacy | `dxgi.dll` proxy; `DxgiX86 SharedFence` varsayılanı false |
| OpenGL | x86 | — | x64 host üzerinden | deneysel | `opengl32.dll` proxy, `GLPresentExperimental` |

## 7. Derleme

- **CI:** `.github/workflows/optiscaler.yml`. Ubuntu üzerinde sabit LLVM, clang-cl ve xwin ile Windows'a çapraz derleme yapılır (`packaging/toolchain/bootstrap-pinned.py`, `build-optiscaler-cross.py --shader-verify-only`). x86 köprüler `bridge-117.yml` ve `packaging/v117/build-bridge.sh` ile derlenir.
- **Yerel derleme:** `packaging/toolchain/README.md` dosyasını izleyin. Kaynağı sabit bir klasör yolunda derleyin, çünkü yol ve `NR_BUILD_STAMP` PE baytlarını değiştirir.

## 8. Paketleme

- `packaging/v117/assemble.py` şu girdilerle çalışır: mühürlü 1.1.6 tam paketi, yeni çekirdek, köprüler, OpenSR, resmî MFG Unlocker 1.7.3 arşivi (`--mfg`) ve FidelityFX SDK `signedbin` klasörü (`--ffx`). Sürüm tek yerde: `VERSION`. Bunlardan 1.1.7 ağacını kurar, kurucu betiklerine 1.1.7 yamalarını çapa denetimiyle uygular ve paketi mühürler (`release-manifest.json`).
- `check-package.ps1` ve `test_mochi_manifest116.py` paket bütünlüğünü denetler.
- `release-draft` CI işi şunları üretir: `Lemmylevni-1.1.7.1-Tam.zip`, `-Kaynak.zip` (git archive), `1.1.7.1-OKU.md`, `DOSYA-LISTESI.tsv`, `SHA256SUMS.txt`. Bunlarla **taslak** prerelease oluşturur. Yalnız kendi işaretli taslağını (`<!-- lemmylevni-ci-draft -->`) siler; yayımlanmış ya da elle açılmış release'e dokunmaz.

## 9. Test protokolü

| Katman | Nerede | Ne kanıtlar |
|---|---|---|
| Birim testleri (53 grup) | `birim-testleri*.yml`, `packaging/v116/run_cpu.py` | Saf C++ ve Python mantığı, CPU üzerinde |
| Shader ve WARP | `fg-warp-157.yml`, `hlsl-check.yml`, FSR4 INT8 testi | Shader derlemesi ve WARP üzerinde çalıştırma (fiziksel GPU yok) |
| Paket | `check-package.ps1`, `test_package_inventory117.py` | Mühür, katalog, envanter |
| Kurucu | `test_installer_windows117.py` (4 yol), `installer_model_ownership117.ps1` (22 durum), `test_installer_recovery1171.py` (4 kesinti noktası × kur/geri al × 2 yol = 16) | Gerçek Windows'ta kurma, tekrar kurma, geri alma, kullanıcı dosyası koruma ve süreç öldürüldükten sonra kurtarma |
| Odaklı regresyon | `bridge-117.yml`: NR kılavuz beklemesi (`test_nr_guide_wait1172`, RED 1.1.7.1), XeMFG kurtarma (`test_xefg_admission_recovery1172`, RED 1.1.7.1), NR geçişi 9 senaryo (RED/GREEN), NGX OutHandle (ASan), 0x0 swapchain, oyun ayarları, Dynamic MFG, `nr-profile-135` | CPU, ASan/UBSan |
| Oyun ve GPU | Depo sahibi | Kabul matrisi: Claude projesi `claude/lemmylevni-1.1.7-teslim.md` |

## 10. Geçmişte yaşanan önemli hatalar

| Sürüm | Hata | Çözüm |
|---|---|---|
| 1.1.4 | Varsayılan menü modunda 60 saniyelik ölçüm başlıyor, bitmiyor | 1.1.5'te düzeltildi |
| 1.1.5 | E5 (x86 paylaşılan fence) iki denemede reddedildi | Geri alındı; 1.1.6'da A4 olarak döndü. 1.1.7'de x86 `SharedFence` varsayılanı false |
| 1.1.6 | A4 kaynakta vardı ama paketteki x86 ikilileri 1.1.5'tendi (etkisiz) | 1.1.7'de x86 köprüleri aynı commit'ten derlendi |
| 1.1.6 | Release etiketi `ana` commit'ine bağlandı | `DAL-ENVANTERI.md`'de belgelendi |
| 1.1.7 RC | Kurucu geri almadan sonra üretilen `CC_*.bin` modelleri kalıyordu ("Undo inventory differs") | Makbuz ve hash'e bağlı model sahipliği (`packaging/v117/model-ownership.ps1`) |
| 1.1.7.2 | FG açıkken önceki kare beklemesi gizlice 16 ms; aşılınca NR/kılavuz atlanıyor, XeFG/ANR duruyordu | Ortak 100 ms son tarih |
| 1.1.7.2 | Tek SetEnabled hatası XeMFG'yi oturum boyu kapatıyordu | `TryRecoverAdmission` |
| 1.1.7.1 | Kalıcı hata almış Daniel arka ucu NR motor geçişini oyun kapanana kadar kilitliyordu | `NrHandover.h` park durumu |
| 1.1.7.1 | NGX `CreateFeature` çağıranın serbest bıraktığı tutamağa yazıyordu (use-after-free) | Upstream `03ef7fe8` + çağıran adresinin ayrılmaması |
| 1.1.7.1 | Runtime "1.1.7.1" gibi dört parçalı sürümü reddederdi (Mochi kullanılamaz olurdu); CI yakaladı | `ProductVersionAccepted` |
| 1.1.7 | `BUILD-INFO.json` `binary_source_revision_scope` 1.1.6 metnini taşıyordu (yalnız meta veri) | 1.1.7.1'de düzeltildi |
| 1.1.x | Unity (DX11) oyunlarında sorun, CoH3 çökmesi | Kullanıcı raporu; kök neden doğrulanmadı |

## 11. Dokunulmaması gereken kritik kod yolları

Bu yollar testsiz değiştirilmez:
- **`installer/h024/transaction.ps1`:** Snapshot, rollback, generation ve `H200-PreserveUserFiles` burada. Hata, kullanıcının oyun dosyalarını bozar. Her değişiklik için 4 Windows yolu ve model sahipliği testleri zorunludur.
- **`mochi110-assets.ps1` pin listesi:** Model SHA-256 değerleri runtime'ın beklentisiyle eşleşmelidir.
- **`dlssnr/submission/*` ve `dlssnr/amd/AmdBridge.*`:** Komut listesi bölme ve kaynak durumu takibi. Hata oyun çökmesi ya da GPU askıda kalması (TDR) olarak görünür.
- **x86 host IPC ve paylaşılan fence:** `proxies/D3D9_Proxy.*`, `opennr/x86`.
- **`dlssnr/backend/Kind.h`:** Bilinmeyen değerin Off'a düşmesi (fail-closed) davranışı korunmalıdır.
- **NR çağrı noktaları:** Yükseltme sonrası sıra değişmemelidir.

## 12. Bilinen sınırlamalar

- Hiçbir sürüm fiziksel GPU ve oyun testinden geçmiş olarak CI'da kayıtlı değildir. Oyun sonuçları yalnız kullanıcı raporlarıdır.
- Daniel NR, NeuralHub 0.10.0-pre.1 gerektirir; 0.9.0-pre3 yalnız FG destekler.
- OpenSR yalnız DX12 ve RDNA4'te çalışır ve `nvngx_dlss.dll` 310.5.3 veya üstü gerekir.
- Çevrim içi ve hile korumalı oyunlar desteklenmez.

## 13. 1.1.7.2 kaynak kaydı

- Sabit dal: `kaynak/1.1.7.2`.
- Commit: `ea3f4cb3966242bea87a2a82ae680a77571aac33`.
- Tree: `0bc530d38c4f10332a7af558b2a2495329cc314b`.
- Taban: `kaynak/1.1.7.1` (`a3f52507`), üstüne 7 commit (Claude 4, ChatGPT 3). Not: `a66a2e59` tek başına derlenmez (sayaçlar `d8669372`'de eklendi); son commit derlenir.
- Paket SHA-256 değerleri (taslaktan indirildi; SHA256SUMS, ZIP CRC, mühür 4316 dosya, dosya listesi 4318 satır, kaynak ZIP = git ağacı 13565 dosya, PE sürümleri, MFG/FFX pinleri ile doğrulandı):

| Dosya | SHA-256 |
|---|---|
| `Lemmylevni-1.1.7.2-Tam.zip` | `ee4777bb7657dad3972e442d9a9e6b9936f0189768a9885e348abf6ae2fd562a` |
| `Lemmylevni-1.1.7.2-Kaynak.zip` | `a06cb4f1ea8afbff5a0c6039f2d5e06043eb70535305048f8096b9622257afa5` |
| `1.1.7.2-OKU.md` | `006fa94917c7fcfd7e7961bc1832b1425c5b284e050b4d2aeb08476d4707227f` |
| `Lemmylevni-1.1.7.2-DOSYA-LISTESI.tsv` | `8bf093a35864135e1d0055ef2b81f5f40d9cf374d26ce05127dac55fd1a620ec` |

- Etiket `lemmylevni-1.1.7.2` yok; taslak `ea3f4cb3`'i hedefler, yayımlanınca GitHub oluşturur.
- CI kanıtı (hepsi bu commit'te): ana boru hattı `47166568326`, köprü ve RED/GREEN `47166567672`, birim testleri `47166567704` ve `47166567798`.

### 1.1.7.1 (önceki)

- Dal `kaynak/1.1.7.1`, commit `a3f52507fe59c2525579ab1c5d38b19e4163c910`, tree `3bcaca85ceef48cd9ed0a44c542c0db24b536964`, CI `47144226866`.
- `Lemmylevni-1.1.7.1-Tam.zip` `c3c220dd6182010248ad126725a8d6ce796eeb6d468e011205a4923fe88388a6`.

### 1.1.7 (önceki)

- Dal `kaynak/1.1.7`, commit `cc654188094b8a3e995bb6cb77f25e6bbf8b73cd`, tree `89a3448fdac9dba99a05fe056f77f7797884b811`, CI run `47011881119`.
- `Lemmylevni-1.1.7-Tam.zip` `f26fb7ce7a43b3c1b470e7ce2e53d607650bb9af56cee0a8236eb9e632eb7ec8`, `-Kaynak.zip` `bea5308bfbc7b8ae32a374a8273f0c5f3eade7d89a7bb9a9229710ed89364912`.

## 14. Sürüm geçmişi

| Sürüm | Tarih | Özet |
|---|---|---|
| 1.5 / 1.5.6 | Kasım 2026 ortası | Eski numaralandırma (`v1.5*`) |
| 1.1.2 | | Taslak |
| 1.1.3 | 30 Kas 2026 | Tam paket ve kaynak (kısmi kapsam) |
| 1.1.4 | 30 Kas 2026 | NR bekleme sınırı, ölçüm, renk sadakati |
| 1.1.5 | 30 Kas 2026 | Deneysel; 102 kurucu işlemi kabulü |
| 1.1.6 | 1 Ara 2026 | Stabilite ve performans |
| 1.1.7 RC1/RC2 | 2 Ara 2026 | Adaylar |
| 1.1.7 | 3 Ara 2026 | OpenSR, XeFG tanılama, optik akış ve FSR4 düzeltmeleri, kurucu geri alma düzeltmesi |
| 1.1.7.2 | 3 Ara 2026 | FG açıkken gizli 16 ms bekleme düzeltmesi (NR/F5/XeMFG/ANR kesintileri), XeMFG kalıcı kopma kurtarması, GUIDE-HEALTH tanılaması |
| 1.1.7.1 | 3 Ara 2026 | NR geçiş kilidi, NGX use-after-free, MFG Unlocker 1.7.3, FSR-FG 4.0.2, upstream oyun ve Vulkan düzeltmeleri, kurucu kurtarma testi |

## 15. Gelecekteki ajanların kuralları

`AGENTS.md` dosyasına bakın. Özet:
- Tek dal, tek ajan.
- Force-push ve onaysız silme yok.
- Önce RED, sonra GREEN.
- CPU testi GPU testi sayılmaz.
- Özellik kaldırmak ve yeni sürüm yayımlamak depo sahibinin onayına bağlıdır.

## 16. Hafıza kaynakları ve çelişkiler

- Claude projesi "Mochi İyileştirme": `claude/*.md` teslim ve iş emri belgeleri.
- Notion: "BAŞLANGIÇ — Lemmylevni güncel durum", "Agent Operating Guide". Notion 1.1.6 durumunda kalmış olabilir. Çelişki varsa öncelik sırası: bu dosya ve git dalları, sonra release notları.

</details>
