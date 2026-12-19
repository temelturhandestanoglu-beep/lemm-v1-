# DX9 aktarımı ve ayrı Vulkan hesaplama kuyruğu

19 Aralık 2026 · Lemmylevni 2.1.16 · İncelenen temel `25cfd314` · P2 araştırması

**Karar.** Düz D3D9’da işlemci kopyasını kaldıran öneri, hedef aygıt türüyle yapılan Windows yoklamasında reddedildi. Vulkan’da mevcut komutların tamamı yalnız hesaplama destekleyen bir kuyrukta çalışamaz. İki öneriyi de ürün yoluna taşımadan önce aşağıdaki kanıtlar gerekli. Bu araştırma çalışma zamanını, gecikme ayarlarını ve kuyrukları değiştirmez.

## Performans için ne kadar yer var?

[18 Aralık oyun kayıtlarında](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/7c217caf/evidence/2.1.15/oyun-analizi/README.md) 144 Hz ve XeFG 2× için hedef 72 kaynak kare/sn. World at War’da 600 karelik aralıkların medyanı 70,55. 72’ye kadar fark **1,45 kaynak kare/sn (%2,06)**. Karşılık gelen süre farkı `1000/70,55 − 1000/72 = 0,285 ms`. Call of Duty 2’de medyan 71,99. Burada en anlamlı hedef uzun kareleri ve beklemeyi azaltmak. Bu aritmetik, iki optimizasyondan gelecek kazancı veya giriş gecikmesini ölçmüyor.

[Önceki araştırmada](README.md) öngörülen kopya başına 1–3 ms ile ayrı kuyruktan 0,5–2 ms kazanç için oyun içi kanıt yok. Farklı aşamalar örtüşebilir. Kare hızı yalnız kritik yol kısalırsa ve mevcut tavan izin verirse artar.

### Görüntüyü, modeli ve gecikme ayarlarını koruyarak hedefler

| Oyun ve önceki oturum | Ölçülebilecek en yararlı değişim | Sınır |
|---|---|---|
| World at War, 1440p, 2× | Kaynak karede ortalama 0,285 ms kısalma 72 hedefine yeter. Önce okumada ne kadar bekleme olduğuna ve CPU kopyasının çizimle örtüşüp örtüşmediğine bakılır. | 70,55 değeri 600 karelik pencerelerin medyanı. Tek tek karelerin dağılımını vermez. |
| Call of Duty 2, 1440p, 2× | 71,99 → 72 arası yalnız 0,01 kaynak kare/sn. Hedef uzun karelerin sıklığını ve harcanan GPU süresini azaltmak. | Daha yüksek kaynak kare hızı mevcut tavanla sürdürülemez. |
| Cronos, 1708×960 iç görüntü, 3× | 29 biçim geçişindeki tahsislerin 28'i yeniden kullanılsa ve eski 6–8,5 ms maliyetin tamamı kalksa toplam 168–238 ms eder. 21.668 NR karesine bölünce **kare başına 0,008–0,011 ms**. | Bu iyimser bir örnek. Olası fayda geçiş anlarında yoğunlaşır. Ağ, oyun çizimi, yeni sete ilk kopya ve beklemeler sürer. [Saklama koşulları](../../evidence/2.1.16/cronos.md). |
| Space Marine, DX12, 1440p, FG kapalı | Bir 15 saniyelik pencerede 13,2 ms'nin 6,47 ms'si NR. Aynı yükte toplam kare süresinden 0,5 ms kazanmak için NR bölümünün yaklaşık %7,7 kısalması gerekir. | Bu bir hedef hesabı. Sahneler ve Frame Reuse modu değişiyor. Kopya ve grafik işinden bağımsız örtüşme bulunana kadar süre kazancı bilinmiyor. |

Ölçüm sırası önce aynı girdide çıktısı birebir eşleşen kopyalar, sonra tekrarlanan tahsisler, en son kuyruklar arası paralellik. Modeli küçültmek, işlenen piksel sayısını azaltmak veya daha eski bir görüntüyü göstermek bu hesabın dışında kalıyor.

## 1. Düz D3D9 ve D3D9Ex

[Stage::Make ve Capture](../../tools/dx9-x86/proxy.cpp) önce paylaşılabilen bir hedef dener. Paylaşım zorla kapatıldığında veya oluşturma aşamasında paylaşılan doku alınamadığında ortak sistem belleğine geçer. [64 bit host](../../tools/dx9-x86/host.cpp) iki yolu farklı işler.

| Yol | İşlem | Sonuç |
|---|---|---|
| Paylaşılan doku, tipik D3D9Ex | `StretchRect` → `Wait9` → D3D11 `OpenSharedResource` (kuruluşta) ve `CopyResource` | Kare CPU belleğine inmez. GPU kopyaları ve sahiplik beklemeleri sürer. |
| Ortak bellek, WaW ve CoD2 | `StretchRect` → `GetRenderTargetData` → `LockRect` → `CopyPackedRows` → `UnlockRect` → D3D11 `UpdateSubresource` | 1440p BGRA8’de 14.745.600 bayt/kare. 72 kaynak kare/sn için her yönde 1,062 GB/s görüntü verisi. |

[CopyPackedRows](../../tools/dx9-x86/GpuCopy213.h) satır adımı uygunsa zaten tek `memcpy` yapıyor. Satır sonunda dolgu varsa yalnız gerçek pikselleri taşıyor. [UpdateSubresource](https://learn.microsoft.com/en-us/windows/win32/api/d3d11/nf-d3d11-id3d11devicecontext-updatesubresource) dönüşünde kaynak bellek tekrar kullanılabilir. Sürücünün geçici kopya kullanımı hedefin o an meşgul olmasına ve donanıma bağlı. [Köprü](../../tools/dx9-x86/bridge.h) varsayılan `Pipelined=true` ile oyunun sonraki kareyi çizmesine izin verir, ortak belleğe yeni yazıdan önce önceki yanıtı toplar.

### Doğrudan okuma sınaması

[Windows x86 CI, 19 Aralık](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50426621173/job/155589668715) içindeki [dx9_sysmem214](../../tests/dx9_sysmem214.cpp) çıktısı Microsoft Basic Render Driver üzerinde aşağıdaki sonuçları verdi. Bu yoklama her sonuçta 0 ile çıktığı için karar `RESULT` satırlarından verilir.

| 2560×1440 | Kullanıcı belleğini saran doku | Gözlem |
|---|---|---|
| Düz D3D9 | `CreateTexture` → `D3DERR_INVALIDCALL` (0x8876086C) | Mevcut yol çalıştı. Adayın süre ölçümü yok. |
| D3D9Ex | Kabul edildi. Adres ve satır adımı eşleşti. Çıktı aynı. | 60 tur ortalaması 1,274 → 0,597 ms. Karşılaştırma iki sistem belleği yöntemi arasında. Üründeki paylaşılan GPU dokusu bu ölçümde yok. |

[Yeni adayla tekrar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50502256284/job/155827971102) aynı sürücüde düz D3D9 için yine `0x8876086C` verdi. D3D9Ex'te baytlar eşleşti ve ortalamalar 0,940 → 0,393 ms çıktı. Koşuların farkı, paylaşımlı test makinesinin zamanlarını oyun performansına taşımamak için ek bir gerekçe.

[Microsoft’un doku koşulları](https://learn.microsoft.com/en-us/windows/win32/api/d3d9/nf-d3d9-idirect3ddevice9-createtexture) tek seviye, `SYSTEMMEM`, sıkı satır düzeni ve doğru boyutta bellek gerektirir. [GetRenderTargetData](https://learn.microsoft.com/en-us/windows/win32/api/d3d9/nf-d3d9-idirect3ddevice9-getrendertargetdata) aynı biçim ve boyutu, çoklu örnekleme kullanmayan kaynak yüzeyi ister. RX 9070 XT’de düz D3D9’un bunu kabul ettiği bilinmiyor. Başarılı olursa yalnız `CopyPackedRows` aşaması kalkabilir. GPU’dan okuma ve host’a yükleme devam eder.

- **Ex’e zorlamayı ele.** Eski oyunların kullanabildiği [D3DPOOL_MANAGED](https://learn.microsoft.com/en-us/windows/win32/direct3d9/d3dpool) Ex’te geçersiz. Mevcut başarılı [paylaşım](https://learn.microsoft.com/en-us/windows/win32/direct3darticles/surface-sharing-between-windows-graphics-apis) yolunu koru.
- **Host’a doğrudan D3D12 yığını eklemeyi ertele.** [OpenExistingHeapFromFileMapping](https://learn.microsoft.com/en-us/windows/win32/api/d3d12/nf-d3d12-id3d12device3-openexistingheapfromfilemapping) tanılama amaçlı. Host’un arka tamponu D3D11. D3D12 aktarımı yeni bir aygıtlar arası bağlantı, tamamlanma sinyali ve [satır hizası](https://learn.microsoft.com/en-us/windows/win32/direct3d12/upload-and-readback-of-texture-data) denetimi gerektirir. Örneğin 1366×4 bayt 256’nın katı değil. İlk GPU okuması yine kalır.
- **Daha küçük deney.** Okuma baskınsa tam boy, MSAA kapalı, aynı biçimli arka tampondan doğrudan `GetRenderTargetData` ile yalnız `StretchRect` maliyetini sınamak mümkün. Bir sonraki kısmi Present önceki görüntünün geri kalanını kullanır. Bu geçmişin korunması kanıtlanana kadar mevcut ara yüzey kalmalı. Kopya pahalıysa doğrudan okuma yoklamasını hedef aygıtta tekrar değerlendir. Sürücü reddi, eşleşmeyen adres veya tek bayt farkı mevcut yolda kalmak için yeterli.

### Tek CPU kopyasının maliyeti

[Bağımsız deney](dx9-copy-bench.cpp) Linux x86-64, AMD EPYC 9V74, GCC 14.2 `-O2` ile üç kez çalıştı. Her çalışmada 12 düzen, düzen başına 12 ısınma ve 180 ölçüm var. Satırlar her düzen sonunda bayt bayt doğrulandı. Aşağıdaki değerler üç koşunun p50 medyanı. Üç tampon çifti sadece işlemci önbelleği etkisini sınar. Oyunda ek tampon önerilmez.

| BGRA8 | Bayt/kare | Tek çift, bitişik (ms) | Tek çift, 64 B dolgulu (ms) | Üç çift, bitişik (ms) |
|---|---:|---:|---:|---:|
| 1920×1080 | 8.294.400 | 0,233 | 0,258 | 0,507 |
| 2560×1440 | 14.745.600 | 0,704 | 0,791 | 1,238 |
| 3840×2160 | 33.177.600 | 2,507 | 2,504 | 3,091 |

1440p bitişik ve tek çiftte p50 koşudan koşuya 0,666–1,182 ms oldu. Bellek yerleşimi ve makine yükü sonucu değiştiriyor. Linux deneyi köprünün pozitif satır adımı durumlarını normal RAM’de modeller. Windows sürümü asıl yardımcıyı ve [QPC](https://learn.microsoft.com/en-us/windows/win32/sysinfo/acquiring-high-resolution-time-stamps) sayacını kullanır. Bu deneyde Windows sürümü çalıştırılmadı. Oyun, sürücü beklemesi, GPU, süreçler arası aktarım ve uçtan uca gecikme ölçülmedi.

Depo kökünde Linux için

```sh
g++ -O2 -std=c++17 -Wall -Wextra -Werror arastirma/performans/dx9-copy-bench.cpp -o /tmp/dx9copy216
/tmp/dx9copy216
```

Windows x86 MSVC geliştirici komut isteminde iki ayrı deney için

```bat
cl /nologo /std:c++20 /EHsc /O2 arastirma\performans\dx9-copy-bench.cpp /Fe:"%TEMP%\dx9copy216.exe" /Fo:"%TEMP%\dx9copy216.obj"
"%TEMP%\dx9copy216.exe"
cl /nologo /std:c++20 /EHsc /O2 tests\dx9_sysmem214.cpp /Fe:"%TEMP%\dx9probe216.exe" /Fo:"%TEMP%\dx9probe216.obj"
"%TEMP%\dx9probe216.exe"
```

## 2. Ayrı Vulkan hesaplama kuyruğu

[MochizukiNrRuntime.cpp](../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp) grafik ve hesaplama destekleyen ilk aileyi seçiyor. Ailede yeterli kuyruk varsa ikincisi model hazırlığına ayrılıyor. Bu işlem, kareleri ayrı bir donanım motoruna taşıma kanıtı sağlamaz. `Submit` D3D12 girdisi için `toVk` sinyalini bekler. `RunNetwork` çıkışında D3D12 üretici kuyruğu `fromVk` sinyalini bekler. Aynı karede NR sonucuna bağımlı iş bu sırayı korumalı.

Üç teknik engel var.

1. [vkCmdBlitImage](https://docs.vulkan.org/refpages/latest/refpages/source/vkCmdBlitImage.html) grafik kuyruğu ister. Sarmalayıcının `Blit` işlevi renk biçimi dönüşümünde ve hareket vektörlerini ölçeklerken çağrılıyor. [nr_runtime.cpp](../../third_party/mochizuki/windows/src/core/nr_runtime.cpp) içinde model hazırlığı, giriş/çıkış ve farklı ölçekler dahil dokuz doğrudan çağrı yeri daha var. [RenoDX](../../third_party/mochizuki/windows/src/core/nr_renodx.cpp) da doğrudan kullanıyor. Hepsi her karede çalışmıyor.
2. [nrvk.hpp](../../third_party/mochizuki/windows/src/core/nrvk.hpp) içinde `ComputeOnly` ve `runtime_blit` bulunuyor. Bunlar doğrudan çağrıları dönüştürmüyor. Sarmalayıcının `kImageUsage` alanı örnekleme ve aktarıma izin veriyor. Hesaplama ile yazma ayrıca [STORAGE kullanımı](https://docs.vulkan.org/refpages/latest/refpages/source/VkImageUsageFlagBits.html), biçim desteği, uygun bellek bariyerleri ve aynı yuvarlama sonucunu gerektirir.
3. Kuyruklar arası sıra [kendiliğinden kurulmaz](https://docs.vulkan.org/spec/latest/chapters/fundamentals.html). Ayrı ailede komut havuzları, [Frame Reuse ikincil komutları](../../third_party/mochizuki/windows/src/core/nr_frame_reuse.cpp), özel erişimli kaynaklar için [sahiplik devri](https://docs.vulkan.org/guide/latest/queues.html), zaman çizelgesi ve hata sonrası toparlanma birlikte sınanmalı.

**Daha düşük riskli sıra.** Önce mevcut yolda GPU zaman çizelgesinde NR ile örtüşebilecek bağımsız iş ara. Aday, oyun N+1 karesini hazırlarken host’un N karesini işlemesi. [AMD’nin RDNA kılavuzuna](https://gpuopen.com/learn/rdna-performance-guide/) göre aynı kaynakları zorlayan işlerin paralel yürütülmesi performansı düşürebilir. Örtüşme kazancının teorik üst sınırı, NR süresi ile henüz örtüşmeyen bağımsız iş süresinin küçüğüdür. Ek beklemeler ve bellek rekabeti bu sınırı azaltır. Bağımsız iş yoksa kuyruğu ayırmak için gerekçe yok.

## Karar verecek ölçümler

1. Düz D3D9’da [aktarım kaydının](../../tools/dx9-x86/Transfer216.h) `read_us`, `lock_us`, `copy_us` ve `submit_us` alanlarını aynı oyun, boyut ve zaman aralığına göre karşılaştır. Okuma GPU beklemesi içerebilir. Host çağrısının dönüş süresi GPU yüklemesinin bitişini göstermez. Özetlerin en yükseklerini toplama. Eksik pencereleri ve geçersiz örnekleri ayır.
2. Aynı model, sürücü, çözünürlük ve kare ayarlarıyla aynı rotada ısınma sonrası en az üç eşlenik A/B koşusu önerilir. Ayrı kare zaman çizelgesinden kaynak kare p50/p95/p99, beklemeler ve GPU kullanımındaki örtüşme ölçülür. Özet günlüklerden p99 türetilmez. Vulkan ailesinde [timestampValidBits](https://docs.vulkan.org/refpages/latest/refpages/source/VkQueueFamilyProperties.html) sıfırsa kuyruk zamanı bilinmiyor olarak kaydedilir.
3. Yalnız sabit girdide RGBA eşitliği, doğru kare sırası, temiz doğrulama katmanları, çözünürlük değişimi, cihaz kaybı ve alt-tab toparlanması doğrulanırsa aday ilerler. Gecikme, uzun kareler veya VRAM kötüleşirse ya da değişim koşular arası saçılmayı aşmazsa mevcut yol korunur. Gecikme ayarı, VSync, çarpan ve kuyruk derinliği sabit kalır.
