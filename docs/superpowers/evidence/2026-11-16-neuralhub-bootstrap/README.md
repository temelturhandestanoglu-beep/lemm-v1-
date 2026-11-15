# NeuralHub v0.9.0-pre3: bootstrap ve FG izolasyonu kanıtı

Bu inceleme kullanıcıdan gelen eşleşen ikililerin statik çözümlemesidir. DLL yüklenmedi, DLL kodu çalıştırılmadı, oyun/GPU testi yapılmadı. Ürün kodu değiştirilmedi. Bütün adresler **RVA** olarak verilmiştir; `.asm` dosyalarında görülen sanal adresten `0x180000000` çıkartılır.

## Sonuç

**Güncel uygulama kararı:** hash'e sabitlenmiş, eşleşen stub'dan kanıtlanan HostStart ABI-1 bootstrap'ı ve yalnız public FG Create/Evaluate yolu, kontrollü bir Windows derleme/çalıştırma denemesine adaydır. İncelemede bu çağrıların yapılmasını doğrudan engelleyen bir imza çelişkisi bulunmadı. Fakat başarılı oyun entegrasyonu veya pasif, başka backend'leri etkilemeyen kütüphane modu kanıtlanmadı. En önemli düzeltme: **FG Evaluate gerçekten caller kaynakları üzerinde GPU işi kaydeder ve OutputInterpolated'a yazar; yalnız Present'e bekleyen istek bırakmaz.** Ayrıntı: `fg-evaluate-analysis.md`.

1. Gerçek adıyla `neuralhub_host.dll` yüklemek, NeuralHub bootstrap'ını çalıştırmaz. DllMain host modunu tanır ve bootstrap'ı atlar. Public `NVSDK_NGX_D3D12_Init`, kaydedilmemiş NGX frontend durumunda `0xBAD00002` döndürür. Dolayısıyla yalnız `LoadLibrary(host)` + public Init kullanan adapter, önceden ayrı bir NeuralHub bootstrap'ı yapılmamışsa bu kapıda kalır.
2. Eşleşen resmî `version.dll`, gerçek HostStart çağrısını içerir. ABI-1, 80 baytlık tek bir struct işaretçisi, caller ve callee birlikte incelenerek yeniden kurulabilir. Bu nedenle bootstrap için argüman tahmini gerekmez. Ancak bu **FG-only başlangıç sözleşmesi değildir**.
3. HostStart'ın kullandığı bootstrap, NGX registrar'ını çağırır. Registrar yalnız işlev tablosu doldurmaz: `kernelbase!LoadLibraryExW`, `GetModuleHandleW` ve `GetModuleHandleA` için NGX modül yönlendirme hooklarının kurulmasını ister. `GpuSpoof` kapalı olması bu NGX kolunu kapatmaz.
4. `Enhancement=Off` ve `Upscaling=Passthrough`, erken FSR/XeSS interception thread'lerinin koşulunu kapatabilir. Bu, NGX modül yönlendirmesini kaldırmaz. Ayrıca FG addon'unun Present aşaması gereksinimi nedeniyle Present/Present1 hook başlangıcı ayrı olarak tetiklenir; bunun kanıtı `schema-present-overlay-chain.asm` / `schema-analysis.md` dosyalarındadır.
5. Public API'den yalnız feature 11 çağırmak, host bootstrap'ının global etkilerini sınırlamaz. Mevcut kapalı ikili ve yayımlanmış ayar şemasıyla, OptiScaler'ın SR/NR sahipliği korunarak bağımsız ve tamamen pasif bir FG kütüphanesi gibi başlangıç sağlayan destekli yol gösterilemedi. Bunun tüm oyunlarda mutlaka çatışacağı iddiası da bu statik incelemeden çıkmaz. Oyun içi uyumluluğu bilmiyorum.
6. Evaluate'in compute-ready kontrolü, bootstrap-ready kontrolünden ayrıdır. `0x6af20` global `b8a9e0 > 0` ister; başarılı compute init `0x8e9ad` bunu 1 yapar. Bulunan FG yolu, Present aşamasındaki `0x5c90a → 0x8e880` çağrısıdır. Public Init başarısı, compute/model hazır olduğu anlamına gelmez.
7. İncelenen Present/Present1 detourları bir kez original Present çağırır. FG Present callback'inde ayrıca üretilen kareleri sırayla sunan bir döngü bulunmadı. Dolayısıyla OptiScaler presenter'ını kapatıp NeuralHub'ın generated output'ları kendiliğinden göstereceğini varsaymak için kanıt yoktur.

## İkili kimliği

| Dosya | Boyut | SHA-256 |
|---|---:|---|
| `neuralhub_host.dll` | 12,127,744 | `5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b` |
| `version.dll` | 96,768 | `530a782626d82c1015b5eb76faefe08c182b1f5daf5ea4cb66c9365cda7f88e2` |

Host hash'i sağlanan `.nh_payload` satırıyla aynıdır. Stub, daha önce setup manager içinden çıkarılmış `embedded/2.dll` ile byte byte aynıdır. `binary-identity.json` bunu kayıt altına alır. İki DLL AMD64 PE32+ biçimindedir. ZIP doğrudan gevşek runtime ağacı değildir; içinde `NeuralHub_v0.9.0-pre3_setup.exe` bulunur.

`.nh_payload`, host dışında iki FFX DLL'ini ve AMD lisansını da listeler. Host dosyasının bulunması tam runtime payload doğrulaması sayılmaz. NVIDIA model DLL/store varlığı ayrı koşuldur.

## 1. Public Init neden yeterli değil?

Kanıt: `host-dllmain-gating.asm`, `host-init-gate.asm`, `referenced-strings.json`.

| Nokta | Doğrudan gözlenen işlem |
|---|---|
| DllMain `0x61320`; attach kontrolü `0x61346` | Yalnız DLL_PROCESS_ATTACH başlangıcı işler. |
| `0x61416` | Normalize edilmiş modül adı, `neuralhub_host.dll` metniyle karşılaştırılır. |
| `0x614c1` | Karşılaştırma eşit ise host-mode bayrağı `b79664=1`. |
| `0x614c8` | Eşitse `0x62050` başarı dönüşüne atlar; common bootstrap'a girmez. |
| Proxy yolu `0x6204b` | Host adı olmayan yol, common bootstrap `0x5e7e0` çağırır. Bu, sadece FG için güvenli yeniden adlandırma önerisi değildir. |
| Public D3D12 Init export `0x33870` | Ortak Init uygulaması `0x2f9b0` çağrısına gider. |
| `0x2f9fc` | `b77378` frontend-ready bayrağını kontrol eder. |
| `0x2fa78` | Bayrak sıfırsa sonuç `0xBAD00002`. |
| Mesaj `b12e63` | `NGX %s called while the NGX front end is not registered: refused` |
| Registrar `0x335f8` | `b77378=1` yazar. |
| Common bootstrap `0x60924` | Registrar `0x335f0` çağrısını yapar. |

`b77378`, PE `.data` bölümünün dosyada başlatılmamış/zero-fill kısmındadır. Disassembly'de bulunan doğrudan 1 yazımı registrar içindedir. Başka bir bileşenin önceden HostStart çağırdığı süreç, bu “yalnız LoadLibrary + Init” senaryosunun dışındadır.

FG Create export `0x34b70`, `0x2fd60`'a gider. Feature `0x0b` kolu ayrı FG callback pointer'ı `b97520` gerektirir. Bu pointer FG registrar `0x564e0` tarafından `0x56650`'de ayarlanır. Dolayısıyla yalnız Init kapısını aşmış görünmek de FG addon kaydının yerine geçmez.

## 2. Eşleşen stub'ın gerçek HostStart ABI'si

Kanıt: `stub-hoststart-call.asm`, `stub-path-and-identity.asm`, `stub-store-discovery.asm`, `host-start-bootstrap.asm`.

Stub `GetProcAddress` ile sırasıyla üç export'u çözer:

- `NeuralHub_HostAbi`: call `0x5b72`, argüman yüklemesi yok; EAX sonucu 1 ile `0x5be5`'te karşılaştırılır. Host export `0x5e720`, EAX=1 döndürür.
- `NeuralHub_HostVersion`: call `0x5b8b`, argüman yüklemesi yok; RAX sıfırla kontrol edilir, ASCII string UTF-16'e çevrilir ve kayıtlı `RuntimeVersion` ile karşılaştırılır. Host export `0x5e730`, `v0.9.0-pre3` ASCII pointer döndürür.
- `NeuralHub_HostStart`: call `0x697c`; RCX, stub statik depolamasındaki `1fb40` adresidir. EAX sıfırsa başlangıç hatası dalına gidilir.

Caller `0x68bb–0x6907` aralığında 80 baytı sıfırlar. `0x6913`, ilk sekiz bayta `0x00000001_00000050` yazar. Devamında aşağıdaki işaretçileri yerleştirir. Alan isimleri orijinal header isimleri değil, caller'daki gerçek değerlerden türetilmiş açıklamalardır.

| Offset | Genişlik / temsil | Eşleşen caller'ın yerleştirdiği değer |
|---|---|---|
| `0x00` | 32 bit | `0x50` struct boyutu |
| `0x04` | 32 bit | ABI sürümü `1` |
| `0x08` | 64 bit pointer, UTF-16 | Normalize edilmiş `StorePath` (`1ab18`) |
| `0x10` | 64 bit pointer, UTF-16 | Normalize edilmiş `RuntimePath` (`1b31c`) |
| `0x18` | 64 bit pointer, UTF-16 | `<StorePath>data\` (`1d32c`) |
| `0x20` | 64 bit pointer, UTF-16 | `<stub-directory>neuralhub.ini` (`1eb38`) |
| `0x28` | 64 bit pointer, UTF-16 | `<stub-directory>dlssnr_on_amd.log` (`1f33c`) |
| `0x30` | 64 bit pointer, UTF-16 | Stub dizini (`1db30`) |
| `0x38` | 64 bit pointer, UTF-16 | İşlem exe'sinden oluşturulan oyun kimliği (`1fb90`) |
| `0x40` | 64 bit pointer, ASCII | Proxy adı, bu dosyada `version` (`18000`) |
| `0x48` | 64 bit pointer, ASCII | Stub sürümü `v0.9.0-pre3` (`11008`) |

HostStart `0x5e740` şunları doğrular: RCX sıfır değil; size >= `0x50`; ABI==1; `+0x10,+0x18,+0x20,+0x28,+0x30` pointer'ları sıfır değil; DLL gerçek host adıyla yüklenmiş; one-shot flag daha önce set edilmemiş. Ardından `+0x40` proxy adını kopyalar ve `0x5e7ca`'da common bootstrap `0x5e7e0` çağırır. Bootstrap döndüğünde EAX=1 yapar. Bu 1 değeri, FG feature/model/evaluate/present başarısının sonucu değildir.

Bu tablo **tam bu hash'lerle eşleşen caller/callee için geri çıkarılmış ABI kanıtıdır**. Yayımlanmış ve sürümler arasında desteklenen bir SDK header'ı olduğu anlamına gelmez. Bu ABI'nin hash'e sabitlenmiş bir test adapter'ında kullanılmasını engelleyen statik bir imza çelişkisi bulunmadı; başarılı ve çatışmasız bir ürün entegrasyonu sonucuna ancak bootstrap yan etkileri de ölçüldükten sonra varılabilir.

## 3. Resmî stub'ı tam yoldan yükleme alternatifi

Stub PE entry point'i doğrudan `0x46d0`'dır. `0x46e3` DLL_PROCESS_ATTACH kontrolünden, `0x697c` HostStart çağrısına aynı senkron DllMain akışı içinde gidilir. Stub importlarında CreateThread yoktur. Host kendi bootstrap'ında thread açar.

Tam yoldan LoadLibrary, stub'ın özgün loader davranışını tetikleyebilir. Ama sonuç ölçütü olarak LoadLibrary handle'ı kullanılamaz: runtime eksikliği, ABI uyuşmazlığı ve HostStart hatası gibi dallar loglayıp ortak DllMain TRUE dönüşüne gider. Her durumda ayrıca exact host identity + public Init/Create/Evaluate sonuçları gerekir.

Normal keşif `HKCU\Software\Danielblnc\NeuralHub` altındaki `StorePath`, `RuntimePath`, `RuntimeVersion`, `RuntimeAbi` alanlarını okur. `NEURALHUB_STORE` ortam değişkeni mevcutsa string'i açıkça “the test registry file” olarak etiketlenen yol kullanılır: `<StorePath>registry.ini`, `[NeuralHub]` bölümü. Bu, FG-only mod anahtarı değildir.

`GetModuleFileNameW(stub_handle)` sonucu `0x509f–0x5183` arasında dizine indirilir. Local INI ve log stub'ın yüklendiği dizine bağlanır. Oyun kimliği ise süreç exe'sinin canonical path/name verisinden türetilir. Stub'ı rastgele bir runtime alt klasöründen yüklemek, oyun dizinindeki beklenen INI'yi kendiliğinden okutmaz.

Bu alternatif orijinal caller'ı kullanarak private ABI çağrısını ortadan kaldırır; **global NGX/Present hooklarını ortadan kaldırmaz**.

## 4. NGX registrar aktif global yönlendirme ister

Kanıt: `host-ngx-global-redirects.asm` ve `host-init-gate.asm`.

| Call chain | Anlamı |
|---|---|
| `0x60924 → 0x335f0` | Bootstrap NGX frontend kayıt çağrısı. |
| `0x336a3–0x336ae` | `rcx=host_module`, `dl=1`, `r8b=0`, `r9b=0`; `0x97090` çağrılır. |
| `0x97095 → 0x97292` | `dl=1` nedeniyle NGX redirect flag `b8b430=1`. |
| `0x970b9–0x970dc` | NGX/NVAPI flag'lerinden biri açıksa, bir kez global redirect kurulumu yoluna girer. |
| `0x970e3–0x97102` | `kernelbase.dll!LoadLibraryExW`, detour `0x2aba0`, original slot `b77320`, hook helper `0x87a70`. |
| `0x97107–0x9711f` | `GetModuleHandleW`, detour `0x2af90`, original slot `b77328`. |
| `0x97124–0x9713c` | `GetModuleHandleA`, detour `0x2aff0`, original slot `b77330`. |
| `0x9715a–0x97173` | NGX redirect flag üzerinden `_nvngx.dll / nvngx.dll -> this DLL (NGX front end)` log parçası seçilir. |
| `0x87af1–0x87b05` | Hook helper modülü ve gerçek export adresini çözer. |
| `0x881e0` | Ortak attach helper `0x62380` çağrılır; başarı/başarısızlık durumu işlenir. |
| `0x90cd0` | Redirect sınıflandırıcı adın basename'ini çıkarıp NGX/NVAPI flag'lerine göre eşleştirir. |
| `0x2ad84–0x2add8` | Normal NGX LoadLibraryExW isteği, host modülüne referans döndüren yola girer. |

`GpuSpoof` kontrolü NGX flag'inden farklıdır: `r8b` NVAPI yönlendirmesini, `r9b` ek core signature handling yolunu açar. NGX registrar bu ikisini sıfırla çağırsa bile `dl=1` yolları etkinleşir. Dolayısıyla `GpuSpoof=Off`, NGX redirect'i devre dışı bırakma yöntemi değildir.

Burada kesin olarak kanıtlanan, kayıt sırasında gerçek API adreslerine hook kurulumunun **istendiği** ve detour davranışının NGX modüllerini host'a yönlendirdiğidir. Bu ortamda Windows hook attach başarı sonucu çalıştırılarak ölçülmedi. Attach başarısızlığını kasıtlı olarak beklemek, desteklenen pasif mod değildir.

Şemadaki `Upscaling.Provider=Passthrough` açıklaması, oyunun DLSS isteğinin FSR ile karşılandığını açıkça söyler. Böyle bir responder'ın yükleyiciye kurulması, mevcut OptiScaler SR yolunu hiç etkilemeyen salt FG kütüphanesi anlamına gelmez.

## 5. Uygulama kararına etkisi

- Önceki public NGX wrapper'ın parametre ownership kontrolleri tek başına ürün entegrasyonu değildir; runtime bootstrap ve hooking sahipliği ayrıca gerekir.
- “Yalnız feature 11 Create/Evaluate çağırıyoruz” koruması, global bootstrap yan etkilerini kapatmaz.
- Mevcut aşama ayarları NR/SR hesaplamasını ve kimi erken FSR/XeSS hooklarını durdurabilir; NGX global modül yönlendirmesini ve FG'nin Present gereksinimini kapatmaz.
- Global hookların OptiScaler hooklarıyla hangi sırada zincirlenebildiği, renderer/command queue/swapchain sahipliği ve resize/shutdown temizliği için gerçek Windows D3D12 test gerekir. Yalnız mock veya çapraz derleme bu sonucu ölçmez.
- Runtime içinde özel registrar adreslerini çağırmak, readiness bayrağı yazmak veya DLL byte'larını patchlemek bu incelemenin sonucu olarak önerilmez. Böyle bir çözüm desteklenen bir API sözleşmesi değildir.

## Yeniden üretim

`extract_evidence.py` yalnız dosya okur ve inceleme klasörüne JSON/objdump parçaları yazar. Hash uyuşmazlığında assertion ile durur. Kaynak disassembly komutları:

```sh
objdump -d -M intel /workspace/scratch/a8c2a2ff414f/runtime-inputs/neuralhub_host.dll > /tmp/daniel_upstream_host.asm
objdump -d -M intel /workspace/scratch/a8c2a2ff414f/runtime-inputs/version.dll > /tmp/daniel_upstream_stub.asm
python3 /workspace/scratch/a8c2a2ff414f/neuralhub-bootstrap-evidence/extract_evidence.py
```
