# pre3 FG capability ve CurrentSettings callback ek kanıtı

Salt okunur inceleme. Aynı host SHA-256: `5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b`. Adresler RVA; base `0x180000000`. Ürün kodu değiştirilmedi, DLL çalıştırılmadı.

## Sonuç

- Mevcut köprünün **GetI ile MultiFrameCountMax** ve **GetVoidPointer ile callback** okuması bu pre3 hostun uygulamasıyla uyumlu.
- CurrentSettings callback'i **RVA `0x6a080`**. İkinci x64 argüman RDX, `NVSDK_NGX_Parameter*`; ilk argüman RCX kullanılmıyor. Mevcut `(nativeHandle, parameters)` çağrı düzeni ABI bakımından uyumlu. Callee ilk argümanı hiç okumadığı için onun C++ türünü sadece bu fonksiyondan yeniden çıkaramayız.
- Callback yalnız `DLSSG.MustCallEval=1u`, `DLSSG.BurstCaptureRunning=0u` yazar. **Gerçek üretilen kare sayısını, MultiFrameCountMax'i veya GPU başarı durumunu döndürmez.**
- `MultiFrameCountMax`, bir gerçek kare başına **üretilen kare sayısıdır**. `1 = 2x`; DLSS-FG `Auto/6x = 5`.
- HostStart modunda içe aktarılmış `nvngx_dlssg.dll` ağırlıkları yoksa, GPU/Present aşamasını beklemeden FG availability başarısız olabilir. Public GetCapabilityParameters çağrısı yine Success döndürür; map'te Available=0, Max/callback alanları yoktur. Köprünün eksik alanları unknown sayması doğru.

## 1. Callback pointer ve x64 çağrı sözleşmesi

FG registrar `0x56642`, capability writer slot `b97518` içine `0x57360` adresini yazar. Writer:

| RVA | İşlem |
|---|---|
| `0x5742b` | Key `DLSSG.GetCurrentSettingsCallback` (`b0d08d`). |
| `0x57432` | R8 = `base + 0x6a080`. |
| `0x5743c` | Parametre vtable `+0x38` üzerinden callback adresinin 64 bit değerini yazar. |
| `0x6a086` | Callback RDX'i null kontrol eder. |
| `0x6a08b` | RDX parametre nesnesini RDI'ye alır; gelen RCX hiç okunmamıştır. |
| `0x6a0a6` | `DLSSG.MustCallEval = 1u`, vtable `+0x20` SetUI. |
| `0x6a0b9` | `DLSSG.BurstCaptureRunning = 0u`, aynı SetUI. |
| `0x6a0c3` | Geçerli parametrede EAX=1 (`Success`); null parametrede EAX=`0xBAD00005`. |

Bu callback feature handle doğrulaması yapmaz. Köprünün kendi native-handle kontrolünü koruması uygundur; callback Success'i handle veya gerçek MFG doğrulaması olarak kullanılmamalı.

### Pointer'ın GetVoidPointer ile okunması neden çalışır?

C export implementasyonları türleri kesinleştirir; C++ overload declaration sırasından vtable slotları tahmin edilmedi:

| C export RVA | Vtable slot | Anlam |
|---|---:|---|
| SetI `0x34c90` | `+0x18` | signed int |
| SetUI `0x34c80` | `+0x20` | unsigned int |
| SetULL `0x34c50` | `+0x38` | unsigned long long |
| GetI `0x34d50` | `+0x58` | signed int output |
| GetVoidPointer `0x34db0` | `+0x40` | void pointer output |

Host-owned parameter vtable RVA `0x21bfe8`: `+0x38 → 0xdc810`, `+0x40 → 0xdc830`.

- `0xdc814` SetULL için internal type tag 0 yazar ve tüm R8 bitlerini saklar.
- `0xdc851–0xdc85d` GetVoidPointer **tag 0 veya tag 5** kabul eder.
- `0xdc85f–0xdc867` 64 bit değeri caller output'una kopyalar ve Success döndürür.

Dolayısıyla writer callback'i ULL olarak kaydetse de köprünün GetVoidPointer okuması bu hostta doğrudan desteklenir. Capability map'i yok edildikten sonra callback adresi host modülü içinde kalır; modül lifetime'ı yine owner'ın sorumluluğudur.

Kanıt: `fg-current-settings-abi.asm`, `host-parameter-vtable.json`.

## 2. Capability başarı alanları ve türleri

Availability kapısı geçilince `0x57360` aşağıdaki alanları yazar:

| Key | Tür | Değer |
|---|---|---|
| `FrameGeneration.Available` | int | 1 |
| `FrameInterpolation.Available` | int | 1 |
| `FrameInterpolation.NeedsUpdatedDriver` | int | 0 |
| `FrameInterpolation.MinDriverVersionMajor` | int | 0 |
| `FrameInterpolation.MinDriverVersionMinor` | int | 0 |
| `FrameInterpolation.FeatureInitResult` | int | 1 (`Success`) |
| `DLSSG.MultiFrameCountMax` | int | Aşağıdaki politika değeri |
| `DLSSG.ReflexWarp.Available` | unsigned int | 0 |
| `DLSSG.GetCurrentSettingsCallback` | 64 bit adres; GetVoidPointer kabul edilir | `base+0x6a080` |
| `DLSSG.EstimateVRAMCallback` | 64 bit adres; GetVoidPointer kabul edilir | `base+0x6a0d0` |

Bu writer, `FrameGeneration.NeedsUpdatedDriver/MinDriverVersion*/FeatureInitResult` varyantlarını ayrıca yazmıyor. Köprünün bunları zorunlu kabul etmemesi ve yalnız mevcut olanları aktarması doğru. EstimateVRAM callback ABI'sini bu görev kapsamında çağırmak veya yeniden ilan etmek önerilmiyor.

## 3. MultiFrameCountMax semantiği

`0x56b69` `[DLSS-FG] MaxMultiplier` okur; `0x56cad–0x56cef` global `b78e4c` değerini oluşturur:

| Ayar | İlan edilen generated count | Toplam çarpan |
|---|---:|---:|
| 2x | 1 | 2x |
| 3x | 2 | 3x |
| 4x | 3 | 4x |
| 5x | 4 | 5x |
| 6x / Auto | 5 | 6x |

Şema da Auto için “up to 6x” der. Writer `0x573e6–0x57412`, normal DLSS-FG yolunda bu değeri **SetI** ile yazar. FSR-FG seçili ve Streamline interception bayrağı kapalıysa 1 ilan eder. FSR Create yolu `0x57c8d–0x57ca2` de 1 yazar; DLSS-FG Create `0x57f3d–0x57f51`, `b78e4c` yazar.

Doğrudan host log'u (`b060c2`) `MultiFrameCountMax 1 = 2x` eşlemesini açıkça içerir. Dolayısıyla köprüdeki `MaxGeneratedFrames` adı semantik olarak doğru.

Bu sayı **gerçek zamanlı performans veya o anda üretilmiş kare sayısı değildir**. Ayarla oyuna ilan edilen üst sınırdır. Hostun `0x6ed9d–0x6eddc` yolu, oyunun daha fazlasını istemesi durumunda şu mesajı verir: `the game asks for ... generated frames, more than the MultiFrameCountMax ... we answered ... served as asked`. Bu nedenle tüm koşullarda hard execution clamp gibi yorumlanmamalıdır.

DLSS Evaluate `0x6a870` sonrası `DLSSG.MultiFrameCount` için önce unsigned GetUI, sonra signed GetI dener; ikisi de başarısızsa 1 kullanır. `DLSSG.MultiFrameIndex` için aynı iki tip yolu vardır. Bunlar Evaluate girdileridir; CurrentSettings callback'inin raporladığı çıktılar değildir.

Kanıt: `fg-multiframe-cap.asm`, `schema-embedded.json`, `referenced-strings.json`.

## 4. NVIDIA model yokken erken availability

Public GetCapabilityParameters `0x34900 → 0x2fb10` yeni host-owned map yaratır ve `0x2fc69 → 0x2c1d0` ile doldurur. FG kısmı:

1. `0x2c406–0x2c414`: availability callback `b97508` (`0x56de0`) çağrılır.
2. DLSS-FG provider seçiliyse `0x56ef3–0x56f16 → 0x697b0`.
3. `0x697d0 → 0x4da90`, model/weights durumunu hazırlar.
4. HostStart context'i mevcutsa `0x5e99b` global `b7a940=1` yapar.
5. `0x4db1b`, discovery checked=1 ve weights-ready=0 durumunu başlatır.
6. `0x4db75 → 0x8a190("fg", ...)`, managed import'u arar. Bulunmaz ve HostStart modu açıksa `0x4db7e–0x4dbc3` erken çıkar; mesaj `nvngx_dlssg.dll not imported (import it in NeuralHub: Settings)`.
7. Weights-ready `b78ec1` sıfır kaldığında `0x697d5 → 0x69859` false availability yoluna gider.
8. `0x2c416–0x2c425`, successful writer `0x57360` çağrısını atlar; `FrameGeneration.Available=0`, `FrameInterpolation.Available=0`, `FrameInterpolation.NeedsUpdatedDriver=0` yazar. **Max ve callback alanları eklenmez.**

GetCapabilityParameters'ın kendi sonucu `0x2fca2` EAX=1 olabilir. Bu nedenle **query Success + eksik Max**, gerçek ve beklenen bir model-eksikliği durumudur; 2x varsayımıyla doldurulmamalıdır.

Ağırlıklar mevcutsa ilk Present öncesi availability ayrıca `0x19a7d0` GPU ön kontrolünü kullanabilir; log RDNA4/RDNA3/RDNA2 aygıt ön tespiti ile ilk Present'te doğrulamayı ayırıyor. Erken capability başarı sonucu, compute runtime/engine veya oyun içi çıktı başarısı değildir.

Kanıt: `fg-capability-gates.asm`, `fg-model-import-gate.asm`.

## Uygulama için sınırlı sonuç

Mevcut köprünün callback çağrı sırası ve okuyucu türleri için statik ABI engeli bulunmadı. `MaxGeneratedFrames` eksikse unknown/failure korunmalı; CurrentSettings'in iki sabit bayrağından aktif MFG sonucu çıkarılmamalı. Model importu başarılı capability'nin bağımsız önkoşuludur. API success, gerçek generated-output ve presentation kabulünün yerine geçmez.
