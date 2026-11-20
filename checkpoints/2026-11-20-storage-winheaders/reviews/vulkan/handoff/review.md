# Vulkan FFX değişikliği — bağımsız inceleme paketi

Çalışma ağacı: `/workspace/scratch/6421d6e9d4e7/lemmylevni-vulkan-query`.
Başlangıç/HEAD: `a7629f2a347b798b859a03c217f78bda9efd4131`; commit henüz oluşturulmadı. İncelenecek fark çalışma ağacı diff'idir. Root, incelemeden sonra ayrı commit ve storage dalıyla doğrusal birleştirmeyi yapar.

## İnceleme sınırı

Salt okunur. Çalışma ağacı/index/HEAD/branch durumunu değiştirmeyin. Başka agent başlatmayın. Gerekli test yeniden yürütülecekse yalnız kendi `continuation20/vulkan-query-review` çıktı dizinine yazın.

Üretim: `FFXFeature.cpp/.h`, `FFXFeature_Vk.cpp`, `FSRFG_Vk.cpp`. Ayrı CPU workflow adımı, gerçek üretim gövdelerini derleyen iki test dosyası ve tasarım/plan eklendi.

Spec: `docs/superpowers/specs/2026-11-20-vulkan-query-design.md`.
Plan: `docs/superpowers/plans/2026-11-20-vulkan-query.md`.
Kararlar: bu dizindeki `progress.md`.
Tam fark: `production.patch`.
İncelenen dosya hash'leri: `review-manifest.json`.

## Beklenen davranış

SDK version query iki aşaması çağırana ait stack descriptor'ın header sonrası logical device / physical device / get-proc alanlarını almalı; hiçbir cihaz adresi saklanmamalı. Menü cihaz ömrünü sahiplenmeden driver metadata'sıyla yetinmeli; daha sonra gerçek InitFFX, dolu driver cache'e rağmen SDK sorgusunu çalıştırmalı. Açık seçilmiş version ID yenilenen listeye taşınmalı; unset veya volatile-only default 0 driver seçimi sayılmamalı. SDK yok veya başarısız olduğunda driver-only yol korunmalı. Count/fill hatası veya kısa dönüş hayalî ID/name bırakmamalı. D3D12 değişmemeli.

## Review Focus

- Driver-only önbellek varsayılan index 0'ı gerçek kullanıcı seçimi gibi yorumlamamalı.
- SDK count/fill başarısızlığı boş veya yanlış eşleşen ID/name girdisi bırakmamalı.
- Kaybolan eski version ID'si yeni index'teki başka sürüme sessizce eşlenmemeli.
- İkinci feature/cihaz ilk descriptor veya cihaz pointer'ını kullanmamalı.
- SDK DLL yokken mevcut driver-only yolu yeni zorunlu SDK bağımlılığıyla kapanmamalı.

## Kanıt

- `continuation20/vulkan-query-red/results.json`: aynı test ve frozen a762; compile exit 0, 7/34 PASS, 27 davranış assertion FAIL.
- `continuation20/vulkan-query-green/results.json`: 34/34 PASS, ASan/UBSan.
- `continuation20/vulkan-query-upstream-regression/results.json`: 30/30 PASS.
- Test gövdeleri production'dan değiştirilmeden çıkarılmıştır; gerçek CustomOptional ve gerçek yerel FFX/Vulkan başlıkları kullanılır. Windows/driver/SDK yükleme dış sınır olarak kontrollüdür.
- Tam kaynak kimliği isteyen CPU workflow ve temiz ürün derlemeleri root'un birleştirilmiş commit gate'idir; henüz bu branch için PASS iddiası yoktur.

## Birincil sözleşme kanıtı

`continuation20/upstream-audit/UPSTREAM_9287be.json` exact upstream commit diff'ini; `SDK_CONTRACT.json` AMD SDK 7539ae8b başlık sözleşmesini içerir. Kaynak:
https://github.com/optiscaler/OptiScaler/commit/9287be1032bae136f9d242f949b80594feba5abd
https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/blob/7539ae8b6568ad29ed78a753404351daf3b5cca7/Kits/FidelityFX/api/include/ffx_api.h

Kritik/önemli/minör bulguları dosya/satır ve somut kullanıcı etkisiyle verin. Kapsam dışında bırakılan davranışları gerekçesiyle ayrı listeleyin. İmplementer ve root'un ek varsayımları yerine gerçek çağıran ve Config/menu yazıcılarını okuyun. Sonuç “birleştirmeye hazır / düzeltmeyle hazır / hazır değil” olmalı; fiziksel GPU kararlılığı hükmü vermeyin.
