# 2.1.16 · GPU kopyaları ve geç kamera düzeltmesi

19 Aralık 2026, `bee6ab3d` sonrasındaki geliştirme. Paket veya donanım onayı yok.

## Hangi karelerde ne azalıyor?

| Yol | Uygun karede kaldırılan iş | 2560×1440 | 3840×2160 |
|---|---|---:|---:|
| Mochizuki NR, RenoDX ve 32 bit renk | İki tam görüntü kopyası | 56,25 MiB | 126,56 MiB |
| Mochizuki NR, RenoDX ve RGBA16F | İki tam görüntü kopyası | 112,50 MiB | 253,13 MiB |
| DX9, paylaşımlı RAM ve A8R8G8B8 | Bir tam ekran StretchRect | 28,13 MiB | 63,28 MiB |

Sayılar kare başına mantıksal okuma ve yazmanın toplamı. Hesap genişlik × yükseklik × piksel baytı × 2 × kopya sayısı. Önbellek, sürücü ve sıkıştırma fiziksel trafiği değiştirir. Bunlardan doğrudan VRAM, FPS veya süre kazancı çıkarılamaz. Üç satır farklı durumları anlatıyor.

### Mochizuki NR

[RenoDX](../../third_party/mochizuki/windows/src/core/nr_renodx.cpp) ilk geçişte uygun tam görüntüyü doğrudan örnekliyor. [Köprü](../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp) son sonucu ara renk görüntüsüne taşımadan mevcut çıkış tamponuna yazıyor. Son tampon aktarımı sürüyor. Model, geçiş sayısı ve shader sırası korunuyor. Etkin Frame Reuse, desteklenmeyen biçim dönüşümleri ve modeli uygulamama yolları eski davranışı koruyor. İlk görüntü görünümü oluşturulamazsa giriş kopyasına dönülüyor. Kayıt başarısız olduğunda gönderilmemiş geçişlerin durumu sonraki kareye taşınmıyor.

[Cronos kaydındaki](../../arastirma/performans/dx9-compute-216.md) 1708×960 girişte ağın RGBA16F yüzeyinde iki kopyanın kaldırılması **50,04 MiB/kare** eder. R11G11B10 → RGBA16F → R11G11B10 dönüşümü gerekiyorsa iki dönüşüm de korunur. Son dönüşüm doğrudan sonucun bulunduğu yüzeyden okur. 4K ekran çıkışı 4K NR girişi anlamına gelmez.

- Doğrudan yol uygun karelerde varsayılan açık. Süreç başında `NR_RDX_DIRECT_READBACK=0` eski yolu, `1` yeni yolu seçer. `NR_RDX_SDR_INPLACE=0` SDR'da eski yolu korur.
- [Komut testi](../../tests/lemmylevni2/nrgpu216.py) gerçek aşamayı sahte Vulkan ile iki durumda da 1.800 kez kaydetti. Beş biçim, bir ila dört geçiş, 4K yüzey, kırpma ve hata durumları denendi. Yeni yolda 3.600 kopya eksildi. Ayrı 360 çiftlik Cronos dönüşüm testinde her iki NEAREST işlemi korunurken 720 RGBA16F kopyası kalktı. Komut testi pikselleri hesaplamıyor.
- [Vulkan piksel testi](../../tests/reno_gpu216_vk.cpp) aynı girişte eski ve yeni aşamanın çıktısını bayt bayt karşılaştırır. Ürünün RenoDX shader'larını çalıştırır. Testte 257×145 renk dizileri, 1708×960 RGBA16F ve tam 4K RGBA8 giriş bulunur. İki yönlü aktarım ayrıca 1708×960 RGBA8 ↔ RGBA16F kontrolüyle sınanır. Bu kontrol üretim profili değildir. Sürücü gerçek R11G11B10 dönüşümünü desteklemiyorsa bu satır açıkça atlanır. Bu biçimin piksel eşitliği için çift yönlü aktarımı destekleyen aygıt gerekir. Gerçek modelin yerine kodlanmış görüntüyü birkaç sütun kaydıran aynı sentetik işlem kullanılır. Linux iş akışı Mesa lavapipe ve doğrulama katmanıyla çalışır. [Karşılaştırma komutuna](../../tests/lemmylevni2/reno_gpu216_vk.sh) eklenen `--timing` yalnız fiziksel GPU kabul eder. Bu kip iki ısınmadan sonra 12 A/B ve B/A çiftinde yükleme, RenoDX, sentetik işlem ve çıkışın toplam GPU süresini ölçer. Oyun performansını göstermez.
- `NR_RENODX_PROF=1` yalnız RenoDX bölümünü ölçer. Atlanan kopyalar ortalamanın paydasını değiştirmiyor. Son tampon aktarımı için bütün NR zaman çiftleri de karşılaştırılmalı. Aynı sahne ve ayarlarda ısınma sonrası A/B ve B/A sırası, p50 ve p95, başarısız kareler, VRAM tepe değeri ve [görüntü karşılaştırması](README.md) birlikte değerlendirilmeli. Yeni yol giriş için görüntü görünümü ve descriptor kullanıyor. Fiziksel Radeon'da net süre ve kararlılık doğrulaması açık.

### DX9

[Doğrudan okuma](../../tools/dx9-x86/proxy.cpp) varsayılan kapalı. Geliştirme derlemesinde `OptiScaler64/OptiScaler.ini` dosyasının `[Dx9X86]` bölümünde `DirectReadback=1` ile seçilir. Tam boy, tek örnekli, aynı biçimli arka tampon ve paylaşımlı RAM gerekir. Sürücü kaynağı reddederse o karede eski yola dönülür. Kısmi hedefe geçerken önceki kareden korunacak alanlar geri yüklenir. GPU paylaşımlı yol, GetRenderTargetData, LockRect ve RAM kopyası değişmez. Bir kare erteleme yok.

[4.096 karelik model testi](../../tests/lemmylevni2/bridge_wait216.py) değişen veriyi, dolgu baytlarını, kısmi hedefi ve başarısızlıkları sınar. [Windows x86 testi](../../tests/bridge_wait216_win.cpp) aynı yükü dönüşümlü sırayla her iki yola verir. Her çözünürlükte 12 ısınma çiftinden sonra 120 eşleşmenin CPU Capture süresini ve tüm pikselleri karşılaştırır. Bu süre bekleme, sürücü ve RAM işlemlerini de içerir.

[İlk Windows karşılaştırmasında](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50511503984/job/155856603198) kullanılan aygıt Microsoft Basic Render Driver. Süreler ms cinsinden ve tüm yakalama çağrısını kapsıyor. Aynı işte bağımsız Frame Warp testi geçersiz açı durumunu yakaladı. Aşağıdaki satırlar yalnız DX9 ölçümüne ait.

| Boyut | Eski p50 → doğrudan p50 | Eski p95 → doğrudan p95 | Eşleşmiş farkların medyanı |
|---|---:|---:|---:|
| 2560×1440 | 4,943 → 2,834 | 5,209 → 3,151 | 2,115 |
| 3840×2160 | 7,920 → 6,135 | 8,464 → 6,577 | 1,799 |

## Kaldırılan Frame Warp deneyi

**19 Aralık 2026** · Deneysel Frame Warp kodu ve derleme adımları moddan çıkarıldı. Aşağıdaki açıklama ve çalıştırma koşulları [yalnızca önceki araştırma sürümü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/eb936bcae0d339159018857d303898932d40a5c8) için geçerli. Güncel sürümde bu seçenek bulunmuyor.

Deney varsayılan kapalı. Mevcut DX12 Reprojection (WIP) çıkışı ve DLSSG via Streamline girişi seçiliyken süreçte `LEMMY_FRAME_WARP=1` gerekiyor. Ortam değişkeni tek başına görüntü yolunu değiştirmez. Özel NVIDIA SDK çağrısı yok. Mevcut düşük gecikme ayarları, XeLL, VSync, kuyruklar ve çarpan aynı. [XeFG ve XeMFG araştırması](../../arastirma/performans/frame-warp-xemfg-216.md) ayrı.

1. [Kamera takibi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/eb936bcae0d339159018857d303898932d40a5c8/OptiScaler/shaders/reproject/FrameWarp216.h) fare hareketini kameranın kendi sağ ve yukarı eksenleriyle eşleştirir. Eksen başına en az 20 hareket örneği ve 0,90 uyum eşiği gerekir. Aynı simülasyonla ilişkisi zayıf girdide düzeltme bastırılır. Eski veya atlanmış simülasyon işareti, kesme, geçersiz kamera, yakınlaştırma ya da boyut değişimi kalibrasyonu yeniden başlatır.
2. [GPU örneklemesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/eb936bcae0d339159018857d303898932d40a5c8/OptiScaler/shaders/reproject/precompile/frame_warp.hlsl) geç örnekleme açıksa o anda ulaşan son fare hareketini bir kez okur. Her iki eksende üst sınır 0,04 radyan ve merkezde yaklaşık yüzde iki kaymadan küçük olanıdır. Aşırı dönüşte ve sıfır harekette özgün kare korunur.
3. [Görüntü düzeltmesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/eb936bcae0d339159018857d303898932d40a5c8/OptiScaler/shaders/reproject/precompile/frame_warp_compose.hlsl) HUD'suz sahneden örnek alır. Arayüz farkını ve derinlik maskesini denetler. Kenarlarda son yüzde sekizde etkiyi azaltır. Hareket verisi güvenilmezken veya üçüncü şahıs algılandığında yalnız istatistikleri günceller. Varsayılan yola yeni bir kuyruk, kare beklemesi ya da görüntü işlemi eklenmez.

İlk hedef fareyle oynanan birinci şahıs oyunlar. Oyun mantığı, ateş etme zamanı, kontrolcü ve ağ gecikmesi değişmez. Eski DX9 oyunlarında güvenilir kamera ve HUD'suz görüntü yok. Bu deneyi oraya veya XeFG zincirine bağlamadık. Yarı saydam arayüzler, hızlı dönüşler ve sahne geçişleri gerçek oyun görüntüsünde denetlenmeli.

[CPU sınamaları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/eb936bcae0d339159018857d303898932d40a5c8/tests/lemmylevni2/frame_warp216.py) iki derleme kipinde aynı 216.000 örneği ve 1.656 kesintiyi dener. [Windows WARP testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/eb936bcae0d339159018857d303898932d40a5c8/tests/frame_warp216_win.cpp) üründeki iki shader'ı yazılımsal D3D11 ile yürütür. Test DX12 oyun içi zamanlamasını veya ekran gecikmesini ölçmez.

İlk WARP koşusunda geçersiz dikey sınır ile kimlik matrisi yerine dönüş üretildi. Sınır ve kalibrasyon denetimi artık kayan noktalı sonluluk karşılaştırması yerine doğrudan IEEE 754 bitlerini denetliyor. Testin kimlik matrisi için sıfır hata şartı korunuyor. [Düzeltme sonrasında Windows Frame Warp testi geçti.](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50512994505/job/155861214291)
