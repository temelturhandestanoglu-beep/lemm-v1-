# XeFG ile her ara kareye güncel fare hareketi uygulanabilir mi?

**Arşiv** · Frame Warp deneyi moddan çıkarıldı. Aşağıdaki inceleme [önceki çalışma dalı kaydına](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/eb936bcae0d339159018857d303898932d40a5c8) aittir.

**19 Aralık 2026 • Karar** — XeFG 2× ve çoklu kare üretiminde (3–6×) geç kamera düzeltmesini kapalı tut. Intel'in bu sürümdeki genel API'si, her çıktı için yazılabilir görüntü ve komut listesi vermiyor. Girdi karesine bir kez düzeltme uygulamak, sonraki ara kareler için yeni fare hareketi sağlamaz. Burada değerlendirilen yöntem modun kendi yeniden izdüşümü. [NVIDIA'nın Frame Warp sayfası](https://developer.nvidia.com/performance-rendering-tools/reflex) genel entegrasyon için hâlâ bildirim kaydı sunuyor.

## Kaynakta doğrulanan sınırlar

- [Deneysel DX12 kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/eb936bcae0d339159018857d303898932d40a5c8/OptiScaler/shaders/reproject/Reproject_Dx12.cpp) başlatılırken `LEMMY_FRAME_WARP=1`, `DLSSG` girişi ve `Reprojection` çıkışı birlikte aranıyor. Giriş ile çıkış her karede yeniden denetleniyor. Üretilmiş kare veya eksik hareket vektörü de işlemi durduruyor. DX9 köprüsündeki son görüntü bu koşulları karşılamıyor.
- [Intel XeSS-FG 1.3](https://github.com/intel/xess/blob/8fe81bdbbaf00b3c1b733fd0d830c333dc84e6f0/doc/xess_fg_developer_guide_english.md#execution) tek uygulama `Present` çağrısından birden çok sunum üretiyor. [XeFG_Dx12.cpp](../../OptiScaler/framegen/xefg/XeFG_Dx12.cpp) sabitleri ve kimliği aynı kaynak kareye bağlıyor. [FG_Hooks.cpp](../../OptiScaler/hooks/FG_Hooks.cpp) sonradan kuyruğa verilen toplamı okuyor. `framesPresented` tek tek çıkışların kimliğini, dokusunu veya gösterim anını vermiyor. Geçişte üretim atlanırsa sabit çarpana göre sıra saymak da kayıyor.
- Sabit sürümün [genel](https://github.com/intel/xess/blob/8fe81bdbbaf00b3c1b733fd0d830c333dc84e6f0/inc/xess_fg/xefg_swapchain.h), [DX12](https://github.com/intel/xess/blob/8fe81bdbbaf00b3c1b733fd0d830c333dc84e6f0/inc/xess_fg/xefg_swapchain_d3d12.h) ve [hata ayıklama](https://github.com/intel/xess/blob/8fe81bdbbaf00b3c1b733fd0d830c333dc84e6f0/inc/xess_fg/xefg_swapchain_debug.h) başlıklarında 24 işlev var. Tek geri çağrı günlük kaydı için. Intel [XeLL'i zorunlu tutuyor](https://github.com/intel/xess/blob/8fe81bdbbaf00b3c1b733fd0d830c333dc84e6f0/doc/xess_fg_developer_guide_english.md#requirements). Intel dışındaki GPU'larda resmî sınır bir ara kare (2×). Moddaki daha yüksek çarpanlar bu kapsamın dışında.
- [XeFGPacing.h](../../OptiScaler/proxies/XeFGPacing.h) sunum aralıklarını düzenliyor. [PresentObserver.h](../akis/PresentObserver.h) kontrollü testte tamponu okuyup GPU'yu bekliyor. [Önceki 2× deneyi](../akis/SONUCLAR-213.md) Windows'un yazılımsal WARP aygıtında ara kareleri gözlemledi. Bu deney her çıktıya güvenli ve zamanında yazılabildiğini göstermiyor. Intel [sunum zincirinin başka kitaplıklarla paylaşımını desteklemiyor](https://github.com/intel/xess/blob/8fe81bdbbaf00b3c1b733fd0d830c333dc84e6f0/doc/xess_fg_developer_guide_english.md#compatibility-with-third-party-frame-generation-software).

## 144 Hz'de tek fare örneği kullanılırsa

Çıkışlar eşit aralıklı ve ekran tam 144 Hz varsayıldı. İlk çıktıda alınan örneği sonraki çıktılarda da kullanırsak örneğin ek yaşı her adımda 1000/144 ms artar. N çıktı için son değer (N−1) × 1000/144 ms, ortalama bunun yarısı. Bu hesap yalnızca örnek yaşını gösterir. Gecikme kazancı, ölçülmüş FPS veya Intel'in garanti ettiği bir sunum sırası vermez.

| Çarpan | Gerçek kare/sn | Ortalama ek yaş | Son çıktıda ek yaş |
|---|---:|---:|---:|
| 2× | 72 | 3,47 ms | 6,94 ms |
| 3× | 48 | 6,94 ms | 13,89 ms |
| 4× | 36 | 10,42 ms | 20,83 ms |
| 5× | 28,8 | 13,89 ms | 27,78 ms |
| 6× | 24 | 17,36 ms | 34,72 ms |

## Ayrı bir DX12 deneyi için seçenek

[AMD FidelityFX](https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/blob/7539ae8b6568ad29ed78a753404351daf3b5cca7/Kits/FidelityFX/docs/techniques/frame-interpolation-api.md#L220) her gerçek ve üretilmiş kare için `presentCallback` sağlıyor. [Projede kullanılan başlık](https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/blob/c6efa6bf7f2027b3ec94f28578bb5965eabb9e55/ffx-api/include/ffx_api/ffx_framegeneration.h#L77) giriş, çıkış, komut listesi ve kare türünü içeriyor. [FSRFG_Dx12.cpp](../../OptiScaler/framegen/ffx/FSRFG_Dx12.cpp) içinde bu yol kapalı. Kod tek ara kareyi tam ortada varsayıyor. Peş peşe gelen çağrılarda henüz alınmamış fare hareketini tahmin ediyor. Derinlik veya HUD'suz görüntü eksikse ya da yeniden izdüşüm başlatılamazsa çıkışa yazmadan başarı dönebiliyor.

İlk aday ayrı bir FSR-FG 2× deneyi. Önce eksik veride özgün görüntünün çıktıya kopyalanmasını, her iki karede bağımsız girdi zamanını, HUD bütünlüğünü ve GPU kaynak ömrünü kanıtlamak gerekir. Geri çağrının gelmesi tek başına son anda yeni bir fare örneği alınabildiğini kanıtlamaz.

## Yeniden denetleme

[warp_xemfg216.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/eb936bcae0d339159018857d303898932d40a5c8/tests/lemmylevni2/warp_xemfg216.py) kaynakları değiştirmeden iki gerçek C++ koşulunu geçici dizinde derler. 8 giriş × 6 çıkış × 8 ortam değişkeni durumunda **384 başlatma**, aynı giriş ve çıkışlarla gerçek veya üretilmiş kare ve hareket verisi durumlarında **192 çalışma zamanı** kararı geçti. Ortam değişkeni ve DX12 kaynak tanımları testte taklit edildi. Bu kapsam GPU, oyun veya gecikme testi içermiyor.

Python 3 ve C++17 destekli `g++` gerekir. Uyumlu başka bir derleyici için `CXX` ayarlanabilir. Git kaydı veya Intel başlıkları yoksa betik hangi doğrulamaların atlandığını bildirir. Bu çalışmada üç başlık sabit Git sürümünden ayrıca verilerek denetlendi. Geçici kopyalar üzerinde dört kasıtlı değişiklik de yakalandı. Bunlar SDK'ya yeni geri çağrı eklemek, başlatmada veya çalışma sırasında XeFG'ye izin vermek ve üretilmiş kare kontrolünü kaldırmaktı.

```sh
python3 tests/lemmylevni2/warp_xemfg216.py --hz 144
python3 tests/lemmylevni2/warp_xemfg216.py --sdk-root external/xess
```
