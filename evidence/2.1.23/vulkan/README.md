# Vulkan kaynak ömrü ve geçişler

**GEÇTİ** · İki bağımsız derlemenin her birinde 20 ısınma döngüsü, 100 ölçülen döngü ve 8.192 sabit sahne karesi tamamlandı. 9.632 karede gönderim, çit tamamlanması ve güncel geri okuma sayıları eşit. İzlenen 529 Vulkan bellek tahsisinin tamamı bırakıldı. **ÖLÇÜLMEDİ** · 30 dakikalık fiziksel yük, yerleşik VRAM, Windows D3D12 ve COM, çoklu oyun kuyruğu, x86 yardımcı süreç ve gerçek oyun.

[Ham 2.1.22](reference/measured.csv) · [Ham geliştirme](candidate/measured.csv) · [Özet](summary.json) · [Kaynak ve çıktı kimlikleri](reference/identities.sha256) · [Geliştirme kimlikleri](candidate/identities.sha256) · [Araç kimlikleri](tools.sha256)

## Koşullar

Her kol kendi Git arşivinden, kendi C++ kaynağı ve shader dosyalarıyla derlendi. 2.1.22 `63312fbb6eed0e4ce8f803119dc171c88f5ac9be`, geliştirme `a3450277e93e2dac44de3e3a7050d3bc60272aad`. Yüklenen RenoDX kodu ve bu deneyde kullanılan shader’lar değişmedi. İki çalıştırılabilir dosyanın, üretilen SPIR-V programlarının ve sonuç RGB baytlarının özetleri ayrı ayrı eşit. Bu deney, K2 değişikliklerinin yapıldığı ayar veya OpenFG kodunu çalıştırmıyor.

[Gerçek Vulkan kayıtları](reference/runtime.txt) ve [ikinci koşu](candidate/runtime.txt) Linux x64, Debian 13, glibc 2.41, GCC 14.2, Python 3.12.14, Slang 2026.19, glslangValidator 15.2, SPIRV-Tools 2025.1 ve Mesa 25.0.7 llvmpipe ile alındı. Vulkan 1.4.305, Khronos doğrulama 1.4.309, LLVM 19.1.7. İki süreçte de doğrulama kitaplığı yüklü ve eşzamanlama denetimi istendi. Vulkan hata veya uyarısı saptanmadı.

[Derleme günlüğünde](build.txt) iki kol toplam 166 Slang E30056 ve 12 E39001 uyarısı verdi. İlki kısa devresiz koşullu ifadelerle, ikincisi v6 pedestal betiğindeki `BlockMean` ve ortak başlıktaki `Output` bildirimlerinin aynı bağlama noktasını kullanmasıyla ilgili. [İlk](reference/modules.txt) ve [ikinci](candidate/modules.txt) derlemede 43’er SPIR-V dosyası Vulkan 1.3 hedefiyle doğrulandı. Üç pedestal programının her birinde `Binding 4` için yalnız `BlockMean` kaldı. Derleme günlüğünde satır sonu boşlukları çıkarıldı.

## Yük ve bit eşliği

[Deney](../../../tests/lab222/vulkan_life223.cpp) mevcut fast217 ve reno_gpu216_vk düzeneklerinin aygıt, yüzey, ağ ve sahnelerini kullanır. Üretimin RenoDX Stage ve GPU tamamlama kodu gerçek Vulkan komutları kaydeder. Ağ fast217 ikamesidir. Silver Optimized, FG, Black Flag ve oyun sürücüsünde Present çalıştırılmadı. Yazma, geri okuma ve kare başına çit bekleme yalnız deneyde yer alır. Uygulama tek komut tamponunda çalışır. Birden çok bekleyen oyun listesiyle kaynak sahipliğini sınamaz.

* Giriş ve ağ 128×72, SDR RGBA8, RG16F hareket, derinlik bağlı değil. Rastgele tohum yok. İlk 240 kare ısınma. Sonraki 1.200 kare 100 döngü. Her döngüde `object` sahnesinin 12 karesi ve üçer karelik dört blok var. Her blok ilk karesinde geçmişi sıfırlar.
* Sırasıyla Sade V3 2,00 → Sade V3 3,00 ve gölgeler 1,50 → Ekstrapolasyon 2,00 → Sade V3 2,00. İkinci bloğun ilk karesinde ayrıntı kararlılığı 2, diğerlerinde 1. Her döngünün 12 farklı RGB çıktısı ilk döngünün karşılıklarıyla eşleşti. Son 8.192 karede `static` sahnesinin aynı girdisi, Sade V3 2,00 ve başta bir sıfırlama var.
* Her kolda 9.993 ikame ağ çağrısı, 481 sıfırlama, tüm piksellerde alfa 255. 9.632 karenin tamamında 266.305.536 RGB baytı birebir eşit. SHA-256 `938f69b0d76c02026af8b21af66a8c4bd35313add60ee8d29c1166aef21e6a36`. Görüntü dosyaları tekrar komutuyla geçici klasörde üretilir.

## Sayaçlar

Derleyicinin bağlama aşamasındaki `--wrap` ile yalnız test uygulamasının ve Stage’in doğrudan Vulkan çağrıları sayılır. Bayt sayısı canlı `VkMemoryAllocateInfo::allocationSize` toplamıdır. Bellek tepe değeri her tahsiste güncellenir. Sürücü içi tahsisler ve fiziksel yerleşiklik kapsam dışı. İşlemci tarafında /proc ile RSS, tepe RSS, iş parçacıkları ve açık dosya tanıtıcıları örneklenir. Çıktı dosyaları da tanıtıcılara dahildir. Her komut gönderildikten sonra henüz kapatılmamış kaydın tamamlandı sayılmadığı sınanır. Gerçek VkFence tamamlandığında komut tamponu sıfırlanır ve bekleyen kayıt kalmadığı doğrulanır.

Her iki kolda başlangıçta sıfır Vulkan nesnesi vardı. Canlı bellek tepesi 2.946.304 bayt. 100 döngü sonunun tamamında 69 tahsis, 2.725.120 bayt, 65 görüntü, 128 görünüm, 4 tampon, 68 tanımlayıcı havuzu ve 396 tanımlayıcı kümesi görüldü. Her döngüde dört yeni tahsis ve dört bırakma var. İzlenen canlı Vulkan sayaçlarının döngü başına eğimi sıfır. Sabit sahneye geçince kullanım düştü. İlk 256 sabit kareden sonraki 248 örnekte 42 tahsis, 1.520.896 bayt ve 335 küme sabit kaldı. İlk 256 karenin sekiz örneği de CSV ve özette bulunuyor.

| Ölçüm | 2.1.22 | Geliştirme |
|---|---:|---:|
| Isınma sonuna kadar ms | 43420,855 | 8349,629 |
| 100 döngü ms | 24998,321 | 14300,663 |
| Sabit yük ms | 147291,921 | 76792,338 |
| RSS başlangıç KiB | 2292 | 2372 |
| RSS gözlenen tepe KiB | 434148 | 298740 |
| RSS ilk → son döngü KiB | 434124 → 434124 | 298620 → 298620 |
| RSS eğimi KiB/döngü | 0 | 0 |
| RSS sabit 256 sonrası ilk → son KiB | 433312 → 433304 | 297808 → 298740 |
| RSS 256 sonrası eğim KiB/32 kare | -0,042295 | 1,822847 |
| RSS Stage bırakılınca KiB | 428096 | 293588 |
| RSS Vulkan kapanınca KiB | 349404 | 270752 |
| RSS ek malloc_trim sonrasında KiB | 72792 | 44140 |
| Döngülerde iş parçacığı / tanıtıcı | 14 / 6 | 11 / 6 |

Stage ve kare yüzeyleri bırakıldığında Vulkan bellek sayacı sıfıra indi. İkame ağdan birer tanımlayıcı kümesi, havuz, küme düzeni, işlem hattı ve düzeni ile aygıtın komut havuzu kaldı. Ağ bırakıldığında yalnız komut havuzu kaldı. Aygıt kapanınca izlenen nesne sayısı sıfır, iş parçacığı ve tanıtıcılar başlangıçtaki 1 ve 4 düzeyindeydi.

Geliştirme koşusunun sabit bölümünde 256. kare sonrasında RSS yalnız bir kez yükseldi. 992. kare örneğinde 932 KiB arttı ve 8.192. kareye kadar aynı düzeyde kaldı. Bu son 226 örnekte eğim sıfır. Aynı aralıkta Vulkan tahsisi yapılmadı. Referansta 2.848. kare örneğinde 8 KiB düşüş görüldü. Sabit yükün kalan 168 örneği aynıydı. Bu gözlem sınırsız büyümeyi göstermiyor. Artışın hangi işleve ait olduğu belirlenmedi.

RSS başlangıca dönmedi. glibc `malloc_trim(0)` gözlemi, asıl kapanış örneğinden **sonra** alındı. Bırakılabilen boş sayfa miktarı tüm kalan belleği açıklamaz. İki işlem aynı sürücü önbelleğini sırasıyla kullandı. RSS ve süre farklarından adayın daha hızlı olduğu veya daha az bellek kullandığı çıkarılamaz. Bu gözlem uzun oyunda kaçak bulunmadığını kanıtlamaz.

## Tekrar

[Kurulumdaki](../TEKRAR.md) Linux değişkenlerini ayarlayın. [Betik](../../../tests/lab222/vulkan_life223.sh) 2.1.22 ile çağrı anındaki Git HEAD kaydını ayrı arşivlerden derler. Her çalışma için yeni bir çıktı klasörü, glibc ve GNU bağlayıcısı gerekir. Bu komutlar depo kökünden çalışır.

```sh
export LP_NUM_THREADS=3
export VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation
export VK_LAYER_ENABLES=VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT
bash tests/lab222/vulkan_life223.sh "$OUT/vulkan"
for arm in reference candidate; do
  (
    cd "$OUT/vulkan/$arm" || exit 1
    sha256sum -c identities.sha256 || exit 1
    for file in net.spv spv/*.spv; do
      spirv-val --target-env vulkan1.3 "$file" || exit 1
    done
    for file in spv/*pedestal_reduce*.spv; do
      spirv-dis "$file" | grep -E 'OpDecorate [^ ]+ Binding 4$'
    done
  ) || exit 1
done
python3 -IB tests/lab222/vulkan_life223.py evidence/2.1.23/vulkan
```

[Son komut](../../../tests/lab222/vulkan_life223.py) derlemesiz olarak bu dizindeki ham kayıtları ve araç özetlerini doğrular. Her kolda 383 örnek, on bozuk kontrol var. Eksik satır, tamamlanmamış iş, yinelenen sıra, NaN, kalan komut kaydı, döngüde artan tahsis boyutu, sabit sahnede artan tanımlayıcı, eksik ağ çağrısı, kapanışta çit veya çıkışta görüntü bırakılması ayrı ayrı reddedilmelidir. Başarı 0, derleme, yürütme veya veri hatası sıfırdan farklıdır.
