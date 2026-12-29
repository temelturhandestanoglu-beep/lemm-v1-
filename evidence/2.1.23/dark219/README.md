# dark219 için Vulkan biçim denetimi

`tests/dark219.sh` aynı terminale hem `before` (`5dba0cd5`) hem `now` motorunun kayıtlarını yazar. Sondaki denetim, eski motorda yalnız `VUID-vkCmdDispatch-format-07753` için istisna tanır ve güncel motorda tüm Vulkan hatalarını reddeder. Bu ek deney, hatayı hangi motorun ürettiğini ayrı süreçlerde sınar. Asıl betik ve eşikleri değişmedi.

## Sonuç

Her hücredeki sayılar Vulkan doğrulama katmanının yazdığı **hata / uyarı** sayısıdır. Aynı ileti tekrarlandığında katman kayıt sayısını sınırlayabilir. Bu sayılardan hatalı kare sayısı çıkarılamaz.

| Motor | Sade, tam boy (2) | Sade, ağ 2/3 (3) | Sade, gölgeler 1,5 (4) | SYNC-HAZARD |
|---|---:|---:|---:|---:|
| Eski karşı örnek `5dba0cd5` | 0 / 0 | 10 / 10 | 10 / 10 | 0 |
| Yayımlanmış 2.1.22 `63312fbb` | 0 / 0 | 0 / 0 | 0 / 0 | 0 |
| Aday kaynak `9564f7a` | 0 / 0 | 0 / 0 | 0 / 0 | 0 |

Üç RGB dizisinde de 2.1.22 ve aday çıktıları bayt düzeyinde eşleşti. Her dizide 8 kare ve 1.990.656 bayt var. [Ham günlükler](logs/) her motor ve örnek için ayrı tutuldu. [checks.json](checks.json) girdi, derlenmiş program, gölgelendirici, günlük ve RGB verilerinin SHA-256 özetlerini içerir. Eski motorun hatalı bağlamalar içeren çıktısı başarı ölçütü olarak kullanılmadı.

## Kaynak

- Eski motorda `third_party/mochizuki/windows/src/core/nr_renodx.cpp` satır 1394–1404'te görünüm aşaması çalışırken zamansal geçmiş kapalı kalabiliyor. Satır 1451–1464 bu durumda 14–17 numaralı yuvalara `VK_FORMAT_R16G16B16A16_SFLOAT` biçimindeki `look_out.view` renk görüntüsünü bağlıyor.
- `third_party/mochizuki/windows/shaders/renodx/look_common.hlsli` satır 45–48 bu yuvalar için sırayla `uint2`, `uint2`, `uint`, `uint` istiyor. `renodx_look_compose.spv` üç motorda da aynı. Hata iletileri 14–17 numaralı dört yuvayı da gösteriyor. Eşlik eden uyarı `Undefined-Value-StorageImage-FormatMismatch-ImageView`.
- `4515dab901201fc85403987745900bad8c485797` düzeltmesi 2.1.22'ye zaten girmiş. 2.1.22 ve adayda `nr_renodx.cpp` satır 1461–1464, 1614–1615 ve 1701 doğru biçimde iki 1×1 yer tutucu kullanıyor. `no_history` için `R32G32_UINT`, `no_history_z` için `R32_UINT` seçiliyor. Bu inceleme için ürün değişikliği gerekmedi.

## Yeniden çalıştırma

Depo kökünde, üç Git nesnesiyle, boşta bir çıktı yolu seçin. Çalıştırılan ortamda GCC 14.2, Slang 2026.19, glslang 15.2, Mesa lavapipe (Vulkan 1.4.305, LLVM 19.1.7) ve Khronos doğrulama katmanı 1.4.309 kullanıldı. Vulkan başlıkları özel konumdaysa `LEMMYLEVNI_VULKAN_HEADERS` ayarlanır. `VK_DRIVER_FILES` lavapipe ICD tanımına, gerekiyorsa `VK_LAYER_PATH` katman dizinine yönlendirilir.

```sh
export VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation
export VK_LAYER_ENABLES=VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT
export LP_NUM_THREADS=3
bash evidence/2.1.23/dark219/replay.sh /tmp/dark219-isolated
```

[replay.sh](replay.sh) sabit kaynakları açar ve yayınla adayın ilgili kaynaklarının birebir aynı olduğunu doğrular. Her motoru kendi çekirdek koduyla derler. Betik `tests/dark219.cpp` içindeki `play` işlevini `Cases[2..4]`, `Off` ve `direct=false` ile çağırır. SDR siyah düzeyi geri yükleme kapalıdır. `detail_stability` varsayılan 1 (kapalı), `NR_RDX_SDR_INPLACE=1`. Görüntü 384×216 SDR, küçük ağ 256×144. Yazılım Vulkan sürücüsü gerçek RenoDX aşamasını yürütür. Ağ yerine testin kendi `dark219.comp` modeli kullanılır. Bu deney yalnızca bağlama biçimlerini ve bu üç örneğin çıktısını doğrular. Oyun içi hale kalitesi, gerçek ağ ağırlıkları veya fiziksel GPU performansı hakkında sonuç vermez.
