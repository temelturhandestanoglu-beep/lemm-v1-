# NeuralHub v0.9.0-pre3: FG ve Present sınırı

## İncelenen binary ve kapsam

Bu kayıt salt okunur statik incelemedir. Windows üzerinde çalıştırma yapılmadı. Ürün kaynak kodu değiştirilmedi.

- Host: `/workspace/scratch/a8c2a2ff414f/runtime-inputs/neuralhub_host.dll`
- SHA256: `5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b`
- Boyut: 12.127.744 bayt.
- ImageBase: `0x180000000`. Aşağıdaki adresler RVA'dır.
- Kanıt: `fg-present-chain.asm`, `fg-present-callback.asm`, `fg-present-strings.json`.

## Sonuç

İncelenen DXGI Present detour'ları **her girişte bir orijinal Present/Present1 çağrısı** yapıyor. Bu doğrudan akışta generated-frame sayısı kadar ek Present çağıran döngü, interpolated output'u alıp swapchain'e yazan kod veya değiştirilmiş SyncInterval/Flags görülmüyor. FG'nin Present callback'i `0x5be40`; `0x5b840` değil. `0x5be40` sadece Present öncesindeki stage 3, event 1'i kabul ediyor.

Bu bulgu, "NGX Evaluate yalnız pending input bırakır, asıl üretim Present callback'inde olur" iddiasını desteklemiyor. Bu incelemenin kapsamındaki Present kodu ayar, runtime/GPU hazırlığı, sayaçlar, ekran yenileme hızı, Streamline seçeneklerini yeniden uygulama ve kaynak temizleme işlerini yapıyor. Evaluate içindeki gerçek compute/output yolunu ayrı değerlendirmek gerekir.

**Present tarafını gereksiz saymak da yanlış:** bu callback, `0x8e880` üzerinden GPU/runtime hazırlığına giriyor. Başarılı hazırlık `0xb8a9e0 = 1` değerini `0x8e9ad` adresinde yazıyor. Evaluate bu hazır durumuna bağımlıysa, public Init/Create/Evaluate çağrılarıyla çalışan köprünün bu hazırlığı doğal yaşam döngüsü içinde tamamlaması gerekir. Private RVA çağırmak veya bu bayrağı elle yazmak bu rapordan çıkan bir öneri değildir.

"Binary'nin hiçbir yerinde başka presenter yok" şeklinde tüm programa ait negatif kanıt kurulmadı. Kesin sınır: aşağıda verilen detour'ların doğrudan akışı ve FG stage callback'inde gözlenen davranış.

## 1. Ön/son Present çağrı zinciri

| Katman | Kanıt | Gözlenen davranış |
|---|---|---|
| Present detour | `0xa060` | Gelen swapchain, SyncInterval, Flags saklanır. |
| Ön Present | `0xa0d3` veya `0xa1cb` | `0x9b30(swapchain)` çağrılır. İki yol zaman ölçümü seçeneğidir. |
| Orijinal Present | `0xa0fa` veya `0xa1d8` | `0xb76980` işlev işaretçisi aynı swapchain, SyncInterval, Flags ile **bir defa** çağrılır. |
| Son Present olayı | `0xa24e` | `0x7dc00(3, 2, context)` çağrılır; context orijinal HRESULT içerir. |
| Dönüş | detour sonu | Orijinal HRESULT döndürülür. |
| Present1 detour | `0xa300` | Aynı yapı; ek R9 PresentParameters saklanır ve iletilir. |
| Ön Present1 | `0xa376` veya `0xa471` | Aynı `0x9b30(swapchain)`. |
| Orijinal Present1 | `0xa3a0` veya `0xa481` | `0xb76988` aynı dört argümanla **bir defa** çağrılır. |
| Son Present1 olayı | `0xa4f7` | `0x7dc00(3, 2, context)`; sonra orijinal HRESULT. |

Timing branch'leri tek çağrının alternatif yollarıdır; iki original Present'i peş peşe çağırmaz.

`0x9b30` içinden `0x9e12` adresindeki ön olay `0x7dc00(3, 1, context)` olur. FG requirement `0x5be20`, stage=3 için event mask=1, diğer stage'ler için 0 yazıyor. Ayrıca FG callback'in kendi giriş koruması `0x5be75..0x5be7f`, `(stage XOR 3) OR (event XOR 1)` sıfır değilse çıkıyor. Dolayısıyla stage 3, event 2 olan son Present olayını FG callback işlemiyor.

## 2. Descriptor ve dispatcher sözleşmesi

FG registrar `0x564e0`, descriptor'ın requirement işaretçisine `0x5be20` (`0x566bf`) ve stage callback işaretçisine `0x5be40` (`0x566ca`) yazıyor.

`0x7dc00` dispatcher:

1. Context +0x8'e stage, +0xc'ye event yazar (`0x7dc29`, `0x7dc2d`).
2. Kayıtlı descriptor'ın +0x20 requirement işlevini çağırır (`0x7de81`).
3. Requirement event mask ile gerçek event'i karşılaştırır (`0x7de83`).
4. Gereksinimler karşılanırsa descriptor +0x28 callback'i çağırır (`0x7ded6` veya `0x7df13`).

Çağrı argümanları bu noktada RCX=descriptor +0x18, EDX=stage, R8D=event, R9=context. Bunlar binary'de gözlenen iç kullanım biçimidir; public ABI ilanı değildir.

`0xb97530 = 0x5b840` kaydı bu stage callback'iyle karıştırılmamalı. `0x5b840` feature/state kapanış yolunda FG mutex'i alıyor ve `0xb78fe8`, `0xb79008` state'lerini temizliyor; Present descriptor callback'i değildir.

## 3. D3D12 device ve queue bağımlılığı

Ön Present helper'ı ilk cihazı swapchain GetDevice üzerinden `IID_ID3D12Device` ile arıyor (`0x9c6e`), başarıda `0xb8a928` globaline yazıyor (`0x9c7d`). Alternatif yol swapchain'den `IID_ID3D12CommandQueue`, ardından queue'dan D3D12 device alıyor (`0x9f04` sonrası). İlk device olayı `0x7dc00(stage 0, event 1, context)` üzerinden dispatch ediliyor (`0x9d21`).

Queue çözümleyici `0x9790`:

- Swapchain'i IUnknown kimliğine normalize eder.
- `0xb769a0` map'inde bu kimliği arar; bulunan node +0x28 queue değerini kullanır.
- Map'te yoksa swapchain `GetDevice(IID_ID3D12CommandQueue)` denemesine geçer (`0x9869`).
- Queue'nun device'ını sorgular (`0x98c2`) ve `0xb8a928` ile karşılaştırır (`0x98de`). Eşleşmezse queue sonucunu sıfırlar (`0x98e3`).

Embedded GUID'ler:

| RVA | GUID | SDK arayüzü |
|---|---|---|
| `0x21b320` | `00000000-0000-0000-c000-000000000046` | IUnknown |
| `0x21b330` | `0ec870a6-5d7e-4c22-8cfc-5baae07616ed` | ID3D12CommandQueue |
| `0x21b340` | `189819f1-1db6-4b57-be54-1821339b85f7` | ID3D12Device |

Queue bulunduğunda helper onu `0xb8a930` içine koyar (`0x9da2`) ve 0x58 baytlık stage 3 context'ini kurar:

| Context offset | Gözlenen değer |
|---|---|
| +0x0 / +0x4 | boyut 0x58 / sürüm 1 |
| +0x30 | swapchain pointer |
| +0x38 / +0x3c | 1 / 4 typed-handle etiketleri |
| +0x40 | command queue pointer |
| +0x48 / +0x4c | 1 / 2 typed-handle etiketleri |
| +0x54 | Ön Present'te 1 |
| +0x50 | Son Present'te orijinal HRESULT |

Queue yoksa stage 3, event 1 dispatch'i atlanıyor. Uygun olmayan renderer için `0xb1c4b2` string'i şu açıklamayı yapıyor: `ignoring a swapchain that is not on our device (another renderer in the process, e.g. an overlay)`.

Bu nedenle sadece rastgele bir swapchain pointer'ı yeterli değil: hostun izlediği device ile eşleşen gerçek queue ve swapchain ilişkisi kurulmuş olmalı. COM AddRef/Release sahipliği ve çoklu swapchain yaşam döngüsünün tamamı bu sınırlı incelemede ispatlanmadı.

## 4. FG Present callback'inin gözlenen işleri

| Bölüm | Kanıt | İş |
|---|---|---|
| Ayar yenileme | `0x5beb8 → 0x569b0` | Periyodik/değişiklik temelli FG ayar güncellemesi. |
| FG Present sayacı | `0x5bec8` | `0xb792b0` artırılır. Bu tek başına "üretilmiş kare" sayısı değildir. |
| DLL/availability kontrolü | `0x5befb..0x5c086` | DLSS-G availability / `nvngx_dlssg.dll` durumu yenilenir. |
| Provider / multiplier policy | `0x5c08c → 0x9fc40` | FG provider, mode ve multiplier politikası. |
| Streamline seçenekleri | `0x5c0d3 → 0xf0480` | Gerekiyorsa oyunun DLSS-G seçenekleri yeniden uygulanır. |
| Ekran yenileme hızı | `0x5c13e..0x5c2e2`, devamı `0x5dc3c..0x5dcf5` | Swapchain GetContainingOutput, output GetDesc ve ekran modu bilgisi. |
| 30 saniye idle cleanup | `0x5c2e2..0x5c439` | DLSS-FG ve FSR FG kullanılmayan context'lerini temizler. |
| Çarpan/istatistik | `0x5c43b..0x5c5f5` | Süre/sayaç/FPS/refresh ile dinamik çarpan ve rapor bilgisi. |
| Gecikmiş kaynak salımı | `0x5c5fe → 0x1c6860 → 0x1c9a20` | Fence/counter koşulları sağlanan listelerden kaynak çıkarma; COM Release (+0x10) ve bellek free. |
| Runtime/GPU hazırlığı | `0x5c870..0x5c946` | Typed swapchain ve frontend runtime üzerinden `0x8e880`, `0x19b170`, `0x90060` çağrıları. |
| GPU/HAGS durumu | `0x5db3c..0x5dc18` | GPU destek durumu ve HAGS bilgisini raporlar. |

`0xf0480` işlevi generated frame'i Present eden bir işlev değildir. `0x4d2b9` adresindeki isim `slDLSSGSetOptions`; orijinal pointer `0x4d318` adresinde `0xb97878` globaline saklanır. `0xf066f` bu pointer'ı yeniden kurulan options struct'ı ile çağırır. İlgili error string'leri `0xb03e7f`, `0xb03ece`; chained extension uyarısı `0xb0cab2`. `slDLSSGGetState` için ayrı pointer `0xb97880` saklanır.

`0x1c9a20` içinde `0x1c9d06`, `0x1c9d34` vtable +0x10 çağrıları Release ve çevresindeki listeler/bellek temizlemedir; bunları Present veya inference dispatch olarak etiketlemek için dayanak yoktur.

### GPU hazırlığına giriş koşulları

`0x5c870` adresindeki `0xb97eec` kontrolünü bütün GPU hazırlığı için zorunlu saymak yanlış olur: ona girmeyen bir dal vardır.

- `0x5c77b` adresinde `0xb78e48 != 0` veya `0x5c784` adresinde `0xb78c89 & 1 != 0` ise akış `0x5c791` üzerinden, `0xb78f48 == 0` koşuluyla doğrudan `0x5c891` adresine gider. `0xb97eec` kontrolünü atlar.
- `0xb78e48`, `0x56517` ile okunan **FrameGeneration.Provider** (`0xb09b3f`) değerinin **DLSS-FG** (`0xb17a15`) ile eşitliğidir. Karşılaştırma `0x56534`, bayrak yazımı `0x5657c`.
- `0xb78c89`, `sl.interposer.dll!slGetFeatureFunction` interception kurulumu başarılı olduktan sonra `0xa057a` adresinde 1 yapılır. İlgili modül/işlev string'leri `0xb0c818`, `0xb0af75`; başarı log'u `0xb24643`.
- `0xb97eec`, `0xf3450` FSR context tanıma callback'inin `0xf3505` adresinde 1 yaptığı bayraktır. Bu callback context ve descriptor alır, descriptor ilk QWORD'u `0x20001` ile karşılaştırır, context'i `0xb979e8` içine kaydeder. Log `0xb2212d` oyunun FSR frame generation yolunu ve AMD swapchain'in 2x sunum yaptığını açıklar. Bu bir schema anahtarı değildir.
- `0xb78f48`, GPU/FG hazırlığı denemesinin tamamlanması latch'i olarak kullanılır. `0x5daea` adresinde 1 yapılır; komşu `0xb78f49`, `0x5dac2` adresinde denemenin sonucunu alır. Bu bir kullanıcı ayarı değildir.
- `0xb7a5f8`, `0x5c8c5` adresinde atomik değiştirilen tek seferlik giriş latch'idir. Önceki değer 1 ise hazırlık atlanır. Bu bir schema anahtarı değildir.

Sonuç: **FrameGeneration.Provider=DLSS-FG** seçilmişken, geçerli frontend ve native swapchain/device/queue ile doğal ön Present akışı GPU hazırlığına girebilir; FSR context bayrağının önceden kurulması bu dal için gerekli değildir. Hazırlık başarısı yine runtime/model/backend sonucuna bağlıdır. Bir kez başarısız hazırlık sonrasındaki latch/reset davranışı ayrıca test edilmelidir.

## 5. Sayaçlar ve generated-frame kanıt sınırı

Ön Present helper'ı stage dispatch sonrasında `0xb7a980` sayacını atomik artırır (`0x9e4c`). Bazı state koşullarında `0xb7a978` da artırılır (`0x9e99`). FG callback ayrıca `0xb792b0` sayacını artırır. Bu üç sayacın hiçbirini sadece bu incelemeyle "ekranda gösterilen interpolated kare sayısı" diye adlandıramayız.

Detour original çağrıya gelen SyncInterval/Flags'ı iletir. Birden fazla interpolated çıktı üretildiğini, bunların farklı Present çağrılarıyla gösterildiğini veya hedef multiplier'ın ekranda gerçekleştiğini kanıtlayan runtime ölçüm bu raporda yok.

## 6. Entegrasyon ve test sınırı

Statik bulgular mevcut dış presenter'ın generated output'u kullanabileceği ihtimalini dışlamıyor. Uyum için iki ayrı şart gerekir:

1. **Compute:** NGX Evaluate gerçekten caller command list üzerinde caller output'a yazmalı; bu soru Evaluate zincirinin ayrıca izlenmesini gerektirir.
2. **Yaşam döngüsü:** Hostun device/queue keşfi ve GPU/runtime hazırlığı tamamlanmalı. Ready bayrağına ulaşılmadan Evaluate çağrılmasının başarısız olması beklenebilir; gerçek dönüş kodu Windows denemesinde ölçülmeli.

Hedefli runtime doğrulama:

- Aynı D3D12 device ve direct queue ile swapchain oluştur; hostun doğal ön Present callback'inin bu swapchain'i kabul ettiğini logla.
- İlk Present öncesi ve sonrası public FG Create/Evaluate dönüşlerini karşılaştır; ready-state farkını gözle.
- Distinct iki input frame ve açık sentinel output texture ile Evaluate çağır; GPU tamamlanınca output'u geri oku. Sadece API success yeterli değildir.
- Queue, command list ve output fence sıralamasını doğrula; sentinel'in değişmesi ve gerçek interpolated içerik ayrı ölçülmeli.
- Dış presenter'da gerçek ve generated frame Present adetlerini, frame ID'lerini ve timestamp'lerini ayrı kaydet. Hostun book-keeping sayaçlarını görsel MFG doğrulaması sayma.
- Host ile dış presenter'ın hook zincirinde aynı original Present'e tekrar giriş/double-present oluşturmadığını izleyerek doğrula.

Bu rapor compile sonucunu veya oyun içi başarıyı ilan etmez. Kanıt, doğru producer/presenter sınırını seçmek ve ilk runtime deneyini daraltmak içindir.
