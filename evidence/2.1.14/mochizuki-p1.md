# Lemmylevni 2.1.14 · P1: Mochizuki NR çalışma motoru incelemesi

**17 Aralık 2026 · Claude · kaynak: `work/lemmylevni-mochizuki-only`**

Bu belge, NR'nin bir karesinin Present yolundan Vulkan ağına ve geri dönüşüne kadar izlediği yolu ve her aşamanın maliyetini kaynak koddan çıkarır. Fiziksel ekran kartı yok. Süreler ölçüm değil, bant genişliğinden hesaplanmış tavanlardır (RX 9070 XT için kuramsal 640 GB/s). `F` bir karenin bayt sayısıdır: 1080p'de 7,91 MiB, 1440p'de 14,06 MiB, 4K'da 31,64 MiB (4 bayt/piksel; hareket R16G16F de 4 bayt).

## Bir karenin yolu (ürün yapılandırması)

Lemmylevni ağı her zaman RenoDX aşamasında çalıştırır (`MochizukiBackend.cpp`, `FillMochizukiControls`: `c.renodx = 1u`). Varsayılan ayarlarda kararlılaştırıcı, foveation ve görüntü koruması kapalıdır (`Config.h`; paketteki INI'de `MochizukiStabilizerStrength=auto`, yani 0).

| # | Yer | İş | Trafik |
|---|---|---|---|
| 1 | `PresentExperimental.h` `Frame` | Arka tampon → `input` (CopyResource) | 2F |
| 2 | `Frame` (B1/B2, 2.1.14) | Kılavuz temizlikleri yalnız gerektiğinde | kararlı karede 0 |
| 3 | `RecordFlow` | RGB10A2'de `input` → `flowInput` dönüşümü; 8 bit karede yok (B3) | 0 veya 2F |
| 4 | FidelityFX Optical Flow | 1/8 çözünürlükte vektör + densify (tam çözünürlük hareket) | — |
| 5 | `MochizukiNrRuntime.cpp` `RecordInputs` | Renk dokusu → paylaşılan arabellek; hareket → arabellek | 4F |
| 6 | `RunNetwork` (Vulkan) | Arabellek → `colourImage`; arabellek → `motionImage` | 4F |
| 7 | RenoDX aşaması (`nr_renodx.cpp`) | Ağ; rengi ve hareketi uygunsa yerinde okur (`read_in_place`, `borrow->motion`) | — |
| 8 | `RunNetwork` | `colourImage` → çıkış arabelleği | 2F |
| 9 | `RecordOutputs` | Çıkış arabelleği → `result` dokusu | 2F |
| 10 | `Compose` (D, 2.1.14) | `result` → arka tampon; RGBA8/RGB10A2'de tek kopya, BGRA8'de çizim | 2F |

D3D12 ile Vulkan arasındaki aktarım (5, 6, 8, 9) karede **12F** eder: 1080p'de 94,9 MiB, 1440p'de 168,8 MiB, 4K'da 379,7 MiB. 640 GB/s'de kuramsal tavanları 0,16 ms, 0,28 ms ve 0,62 ms'dir. Bu, 2.1.14'ün Present yolunda kaldırdığı işin (1440p RGBA8'de 84,4 MiB) iki katıdır. Kalan en büyük kayıpsız aday buradadır.

Derinlik: RenoDX aşaması derinlik okumaz, köprü de onu kopyalamaz (`PrepareFrame`: "The RenoDX stage's network reads the vectors at the pixel: no depth is copied for it"). Yerel yolda da `Motion Without Depth = 1` varsayılandır. Gereksiz derinlik kopyası yok.

## Adaylar

| Aday | Mevcut maliyet ve çağrı zinciri | Kazanç (kuramsal) | Görüntü eşitliği | Karar ve gerekçe |
|---|---|---|---|---|
| **P1-1** B3'ü BGRA8'e genişletmek | `RecordFlow` → `PresentCompose(input → flowInput)` → FidelityFX `flowInput`'u okur. World at War BGRA8 olduğu için 2.1.14'ün ilk hâlinde her karede çalışıyordu | WaW 1440p: karede −1 dağıtım, −28,1 MiB trafik, −14,06 MiB VRAM (`flowInput` yapılmıyor) | FidelityFX SDK v2 (`60f4ea81`) `RegisterResourceDX12` dokuyu kendi biçiminde görür (`convertFormatSrv` BGRA8'i değiştirmez); prepare-luma `.rgb` okur. WARP'ta her 8 bit kodda BGRA8 görünümü ile `flowInput` görünümü aynı float4'ü yükler (`present214_warp.cpp`, `FlowColour`). RGB10A2 farklı çıkıyor (kontrol), orada dönüşüm sürüyor | **Uygulandı.** WaW'a gelen tek ek kazanç bu |
| **P1-2** Paylaşılan arabellek yerine paylaşılan görüntü | 5, 6, 8, 9: her yönde doku → arabellek → görüntü | 1440p'de en çok 12F = 168,8 MiB, ≤0,28 ms | Görüntü aynı olur (kopyalar baytı değiştirmiyor) ama D3D12 ve Vulkan'ın aynı belleği optimal döşeme ve sıkıştırma (DCC) ile görmesi sürücüye bağlı | **Uygulanmadı, yalıtıldı.** WARP ve lavapipe D3D12–Vulkan paylaşımını çalıştıramaz. Gerçek RX 9070 XT'de varsayılan kapalı bir anahtarla A/B ölçümü gerektirir |
| **P1-3** `result` dokusunu atlamak (arabellek → arka tampon) | 9 ve 10: arabellek → `result` → arka tampon | 2F = 28,1 MiB (1440p), ≈0,05 ms | Aynı olur | **Uygulanmadı.** Çalışma zamanı ile ana bilgisayar arasındaki eşli API'nin değişmesi gerekir. Pasif ölçüm, kararlılaştırıcı ve koruma `result`'u okur. Kazanç küçük, risk API'de |
| **P1-4** Descriptor hazırlığı | RenoDX aşaması `S()` ile kümeleri program+görünüm anahtarıyla önbelleğe alıyor. Karede yaklaşık 29 arama, her biri bir dize anahtarı kuruyor. Yerinde okunan görüntülerin kümeleri her kayıtta yeniden yazılıyor | İşlemcide karede onlarca mikrosaniye tahmini | İşlemci tarafı; GPU işi aynı | **Değiştirilmedi.** Kazanç ölçüm gürültüsünün altında; çekirdek dosyalar `run.py`'nin sabit kontrollerinde |
| **P1-5** Bariyerler | Köprü yüklemede `UNDEFINED → TRANSFER_DST` (ALL_COMMANDS kaynak aşaması) ve `TRANSFER_DST → GENERAL` kullanıyor. RDNA4 ağı yalnız geçersiz kılan hesaplama bariyerleri kullanıyor (`compute_barrier`, `kSyncReleased`) | Bilinmiyor | Değişiklik doğruluğu bozabilir (yarış) | **Değiştirilmedi.** Bariyer maliyeti sürücünün önbellek işlemlerine bağlı; profil olmadan daraltmak risk |
| **P1-6** İşlemci–GPU eşitlemesi | Kararlı karede: Present'in başında önceki kareyi bekleme (gecikme politikası, `Pipelined`); köprüde yuva çiti yalnız yuva hâlâ uçuştaysa; D3D12 kuyruğu Vulkan çitini GPU üzerinde bekliyor. `vkDeviceWaitIdle` yalnız araştırma dökümlerinde (`stage_write`, `kcap_write`, `seq_run`), kapalıyken erken dönüyor | — | — | **Değiştirilmedi.** Gereksiz bir eşitleme bulunmadı. Present beklemesi gecikme ayarıdır, iş emri gereği dokunulmadı |
| **P1-7** ACO ve RDNA4 | Ağ gfx1201 için hazır kod nesneleri (NRPAL001), FP8 WMMA ve kalıcı çalıştırmalarla çalışıyor; küçük modelin RDNA4/ACO varyantı var | — | — | **Değiştirilmedi.** Mustafa'nın kartında ACO yolunun gerçekten seçildiği oyun günlüğünden görülür |
| **P1-8** Aynı karede tekrar | Ağın girişine giden renk iki kez kopyalanıyor (1 ve 5): `input` FidelityFX, koruma ve ölçüm için de gerekli. Netlik için tekrar hesaplanan bir ağ geçişi bulunmadı | — | — | 1'in kaldırılması kılavuzları bozar. P1-2 ile birlikte düşünülmeli |

## Gerçek kartta ölçülmesi gerekenler

1. **P1-2 deneyi:** `colourImage` ve `motionImage` için D3D12 dokusunun Vulkan'a doğrudan alınması (VK_EXTERNAL_MEMORY_HANDLE_TYPE_D3D12_RESOURCE_BIT), varsayılan kapalı bir anahtarla; aynı sahnede A/B kare süresi ve ekran görüntüsü karşılaştırması.
2. Oyun günlüğünde ağın GPU süresi (`LemmyFrame213` satırları) ve isteğe bağlı `NR_STEP_TIMES=20` ile ilk geçişin dağıtım süreleri.
3. ACO yolunun seçildiğini gösteren günlük satırı.
