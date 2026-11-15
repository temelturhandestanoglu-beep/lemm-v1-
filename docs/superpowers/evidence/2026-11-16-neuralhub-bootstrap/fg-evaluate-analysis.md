# NeuralHub pre3: FG Evaluate, compute açılışı ve sunum sınırı

## Teknik karar

**Eşleşen pre3 ABI ile otomatik HostStart ve public NGX feature 11 adapter'ı, derlenip gerçek Windows/D3D12 koşullarında denenebilecek bir uygulama adayıdır.** Bu incelemede public FG yolunu kavramsal olarak geçersiz kılan bir imza veya çıktı çelişkisi bulunmadı. Özellikle “Evaluate yalnız host Present için pending state bırakıyor” varsayımı yanlıştır: **Evaluate caller'ın command list'ine GPU işi kaydeder ve caller'ın `DLSSG.OutputInterpolated` kaynağına yazar.**

Bu, stabil ürün kabulü değildir. HostStart bütün bootstrap'ı çalıştırır; NGX modül yönlendirmesini ve Present aşamasını da kurar. Feature 11 ile sınırlı public çağrılar bunları kapatmaz. OptiScaler SR/Mochi/diğer FG backend'lerinin bu süreçte korunabildiği çalıştırılarak doğrulanmadı. Bu uyumluluğu bilmiyorum.

**OptiScaler'ın generated-frame presenter'ını kapatmak için kanıt yoktur.** İncelenen NeuralHub Present detourları bir original Present çağırır; FG callback'inde çoklu çıktı sunan döngü görülmedi. NeuralHub'ın Present aşaması runtime açılışı, model hazırlığı ve politika/ölçüm işleri için kullanılır. Bu aşama, caller'ın üretilen kareleri gerçekten sırayla sunmasıyla aynı görev değildir.

## Kapsam ve kaynak

Bu belge yalnız sağlanan `neuralhub_host.dll` SHA-256 `5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b` ve eşleşen loader çözümlemesine dayanır. Bütün adresler **RVA**; image base `0x180000000`. DLL çalıştırılmadı ve ürün kaynaklarına yazılmadı. `extract_evidence.py`, hash kontrolü ve disassembly parçalarını yeniden üretir.

## 1. Public Evaluate gerçek çağrı zinciri

| RVA | Doğrudan gözlenen işlem |
|---|---|
| `0x34ba0` | Public `NVSDK_NGX_D3D12_EvaluateFeature`, ortak dispatcher `0x31450` yoluna girer. |
| `0x3171c` | Kayıtlı feature türünü `0x0b` ile karşılaştırır. |
| `0x31722–0x3173b` | FG callback slot `b97528` okunur; RCX=caller command list, EDX=feature ID, R8=parametre map ile çağrılır. |
| `0x5665e` | FG registrar, `b97528` slotuna `0x58360` callback'ini kaydeder. |
| `0x58399` | Callback caller command list'ini yerel depolamaya alır. |
| `0x58841–0x58929` | Provider seçimi; DLSS-FG yolu caller command list + parametre map ile `0x6a730` çağrısına gider. |
| `0x6a76d–0x6a770` | Gerçek DLSS-FG Evaluate içinde RBX=parametre map, RDI=caller command list. |
| `0x6afc4` | Caller command list `[rbp+0x1f8]` içine saklanır. |
| `0x6d458 / 0x6d47f` | Bu aynı command list RBX'e geri yüklenir. |

Kanıt: `fg-evaluate-dispatch.asm`, `fg-dlss-evaluate.asm`.

Evaluate; `DLSSG.Backbuffer`, `MVecs`, `Depth`, `HUDLess`, `UI`, `UIAlpha`, `OutputInterpolated`, `OutputReal` ve interpolation-disable parametrelerini map'ten okur. Ayrıca çoklu kare sayısı/index, reset ve kamera dönüşüm parametrelerini okuyan yollar bulunur. Sadece fonksiyon pointer'ının çözülmesi veya feature handle elde edilmesi bu kaynakların ve zamanlama bilgisinin sağlandığı anlamına gelmez.

## 2. Aynı Evaluate çağrısı içinde gerçek GPU çıktı işi

| RVA | Doğrudan gözlenen işlem |
|---|---|
| `0x6d553–0x6d556` | Caller command list, compute runtime işlevi `0x1c5fa0`'a verilir. İşlevin özgün adı bilinmiyor. |
| `0x6d58d` | Engine Evaluate wrapper `0x19bda0` çağrılır. |
| `0x19bda0–0x19be23` | Global engine pointer `b9d8c8` kontrol edilir; mevcutsa `0x1a7120` engine yoluna girilir. |
| `0x6d63a` | `0x6f2d0` çıktı alt dikdörtgeni hesaplayan yardımcıdır; bu çağrı GPU çıktı kopyası değildir. |
| `0x6d68f` | Asıl output-store yordamı `0xa1bc0`: RCX=caller command list, RDX=`b79200` engine sonucu, R8=caller `OutputInterpolated`, R9d=8. |
| `0xa1bf4–0xa1bf7` | Store yordamı caller output resource ve caller command list'i saklar. |
| `0xa1d1d–0xa1d20` | Caller output üzerinde device vtable `+0x98` üzerinden UAV oluşturur. |
| `0xa1ee0–0xa1ef2` | Caller command list vtable `+0x70` ile `Dispatch(ceil(width/8), ceil(height/8), 1)` kaydeder. |
| `0xa1f08–0xa1f33` | Output üzerinde UAV barrier kaydeder. |
| `0x6d69b` sonrası | Opsiyonel `OutputReal` için ayrı copy/conversion yolu da bulunur. |

`ID3D12GraphicsCommandList` vtable `+0x70` slotunun `Dispatch` olduğu, mevcut Windows SDK `d3d12.h` C vtable sırasıyla kontrol edildi. Aynı header `D3D12_RESOURCE_STATE_UNORDERED_ACCESS = 0x8` tanımlar. İncelenen çağrıda store yordamına output state değeri 8 veriliyor. Store `R9d==8` olduğunda başlangıç transition'ını atlıyor; adapter bu caller output'un geçerli UAV durumu, kaynak bayrağı ve format gereksinimlerini sağlamalıdır. Bu statik gözlem bütün diğer input state'lerinin doğrulandığı anlamına gelmez.

Bu kanıt **GPU komutunun Evaluate sırasında kaydedildiğini** gösterir. GPU'nun işi bitirmesi, command queue submission, fence ve sonucun ekrana gelmesi ayrı aşamalardır. CPU tarafında Evaluate'in dönmesi GPU completion sayılmaz.

Host metinleri de bu yolu doğrular:

- `b06a8e`: `FG: OutputInterpolated dxgi %d%s: the engine writes %s`
- `b008be`: `FG: real frame %llu: %u generated (MultiFrameCount %u), %dx%d, CPU %.2f ms per evaluate; host frame %llu at present %llu`

Kanıt: `fg-output-store.asm`, `fg-dlss-evaluate.asm`, `referenced-strings.json`.

## 3. Bootstrap-ready, compute-ready ve engine-ready farklıdır

Public Init'in NGX-registered kontrolü, `README.md` içinde belgelenen `b77378` bayrağıdır. Evaluate başka bir önkoşul daha ister:

| RVA | İşlem |
|---|---|
| `0x6af20–0x6af28` | `b8a9e0` int değeri okunur; <=0 ise compute-not-open hata yoluna gider. |
| `0x6b952` ve devamı | Hata sayaç/log yolu; mesaj `b261a8`: `FG: the D3D12 compute runtime is not open (%s) (%llu time(s))`. |
| `0x8e880` | Ortak compute-open yordamı; kendi durum kilidi ve önceden başarı/başarısızlık kontrolleri var. |
| `0x8e965–0x8e973` | Context `+8` değeri 1 ve global D3D12 device `b8a928` dolu olmalı. |
| `0x8e994–0x8e9a2` | `b8a928` device pointer + hata metni ile `0xceee0` runtime açılışını çağırır. |
| `0x8e9ad` | Başarılı açılışta `b8a9e0=1`. |
| `0x8ea5c` | Başarısız açılışta `b8a9e0=-1`; hata metni saklanır. |
| `0x5c90a` | FG Present callback `0x5be40` içinden compute-open `0x8e880` çağrılır. |
| `0x5c917–0x5c93a` | Başarının ardından `0x19b170` ve `0x90060`/`0x19b660` model hazırlığı yolu işlenir. |

Bulunan doğrudan `0x8e880` çağrıları `0x1e52e`, `0x2741b`, `0x493bb`, `0x5c90a` noktalarındadır; FG yolu sonuncusudur. Public D3D12 Init veya FG Evaluate içinde doğrudan compute-open çağrısı bulunmadı. Bu bir bütün-program dolaylı-caller yokluğu kanıtı değildir; bulunan ve izlenebilen FG başlangıç yoludur.

`0x5c870` sonrası Present başlangıç kolunda ayrıca runtime/config bayrakları, frontend kullanılabilirliği ve once-only kontrolü bulunur. Bu yüzden yalnız “bir Present oldu” gözlemi de model/GPU açılışını garanti etmez. İlk başarısız Evaluate'i başarı olarak gizlemek yerine public return/error sonucu izlenmeli; gerçek compute/engine hazır olduktan sonra başarılı çıktı aranmalıdır.

Bu başlangıç için FSR frame-generation context'i zorunlu değildir: `0x5c77b` noktasında `b78e48` (DLSS-FG provider seçimi) sıfır değilse `0x5c791 → 0x5c891` doğrudan başlangıç koluna gider; `b97eec` FSR-context kontrolü bypass edilir. `b78e48`, `0x5657c`'de `FrameGeneration.Provider == DLSS-FG` karşılaştırmasından atanır. `b78f48` ayrı hazırlık-tamamlandı latch'i, `b7a5f8` girişte once-only latch'idir. Bunlar belgelenmiş kapatma seçenekleri değildir.

Host, CreateFeature'ın ilk Present'ten önce gelebileceğini açıkça tanır. `b0e8df` metni: `FG: the D3D12 compute runtime is not open at CreateFeature (before the first present): the engine and its pipelines are made at the first evaluate`. Bu metin `0x6a401` yolundadır. Dolayısıyla ilk Create anında engine hazır değil diye public adapter yaklaşımı baştan geçersiz sayılmaz; sonraki Present/compute ve Evaluate başlangıcı ayrı doğrulanır.

## 4. Present neyi yapıyor, neyi kanıtlamıyor?

Frontend Present detourları `0xa060` ve `0xa300`, önce `0x9b30` üzerinden stage 3/event 1 dispatch eder; original Present/Present1'i bir kez çağırır; sonra event 2 dispatch eder. FG requirement `0x5be20` stage 3 için event mask 1 verir. Dolayısıyla incelenen FG callback `0x5be40` pre-Present aşamasını alır.

Pre-Present yolu swapchain'den D3D12 device'ı ve kaydedilen command queue eşleşmesini bulur. FG callback compute/model hazırlığı yanında refresh/multiplier politikası ve idle cleanup içerir. İçindeki `0xf0480` yolu Streamline DLSS-G seçeneklerini yeniden uygular; yalnız bunun görülmesi generated-frame sunum döngüsü anlamına gelmez.

İncelenen callback'te pending `OutputInterpolated` tüketip ek Present çağıran döngü bulunmadı. Tüm binary içinde başka hiçbir presenter olmadığı gibi daha geniş negatif bir iddia kurulmuyor. Ancak mevcut kanıt, **“Opti presenter'ını kapat; NeuralHub kendi output'unu zaten sunar” planını doğrulamıyor**. Resource adapter, Evaluate çıktısı ile mevcut owning presenter arasında gerçek submission, lifetime ve ordering bağını kurmalı.

Kanıt: `schema-present-overlay-chain.asm` ve çocuk incelemenin `fg-present-*` çıktıları.

## 5. Aday entegrasyon için somut sınırlar

1. **Bootstrap:** yalnız bilinen hash/ABI/sürüm, tam yol ve kalıcı modül/path lifetime ile eşleşen HostStart sözleşmesi kullanılabilir. Bu, kullanıcıdan ayrı uygulama çalıştırmasını istemeyi teknik olarak zorunlu kılmaz. Private callback RVA'ları çağırmak veya readiness byte'ı yazmak bu planın parçası değildir.
2. **FG-only seçim:** NR Off, RR Passthrough, SR Passthrough ve GpuSpoof Off ayarları hangi modellerin çalışacağını sınırlayabilir. Bunlar NGX loader redirect'lerini kapatmaz. `Overlay.ToggleKey=255` geçerli sayısal key atamasıdır; resmi overlay-disable olarak sunulamaz.
3. **Compute başlangıcı:** HostStart/Init/Create başarıları tek tek kaydedilmeli; gerçek Present aşaması sonrası compute/model açılışı ve ilk başarılı Evaluate doğrulanmalı. LoadLibrary handle veya HostStart=1 yeterli değildir.
4. **Gerçek kaynak köprüsü:** caller renk, depth, motion vectors, kamera/reset/time ve output resource'ları; doğru D3D12 state/format, command list, queue, fence ve lifetime ile bağlanmalı. Çoklu kare index/count akışı ve çıkışların sunum sırası ölçülmeli.
5. **Sahiplik:** generated output'ları tüketen presenter açık ve tek olmalı. Host'un hook kurması otomatik olarak çatışma kanıtı değildir; ancak Opti'nin NGX/SR yolunun yönlendirme sırası değişerek host'a gitmediği, modül ve çağrı zinciriyle test edilmelidir.
6. **Kabul ölçütü:** Opti menüsündeki Daniel seçimiyle gerçek generated frame oluşumu/sunumu, Mochi NR ve mevcut SR'nin korunması, kapatma/resize/alt-tab/device-loss davranışı. Tek bir mock veya başarılı çapraz derleme bunu kanıtlamaz.

**Son karar:** Public adapter yönünü terk etmek için “pending-only Evaluate” gerekçesi yoktur. Bootstrapsız adapter'ın çalıştığı iddiası yanlıştır. Hash'e sabitlenmiş ve bootstrap/Present sahipliğini açıkça ele alan kompakt aday uygulanabilir; oyunda çalışır/stabil sürüm kabulü henüz kanıtlanmış değildir.
