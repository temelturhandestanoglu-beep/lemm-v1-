# Vulkan FFX Query Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this one approved task. Commit/integration/full gates are owned by root.

**Goal:** Vulkan SDK sürüm keşfinde çağıranın canlı bağlamını kullanmak, driver-only yolu ve gerçek kullanıcı tercihini korumak.

**Architecture:** Dört Vulkan dosyasında stack descriptor, senkron count/fill sorgusu ve metadata-only menü; beşinci üretim dosyası Config.h'ta yalnız salt okunur volatile accessor. Global cihaz takibi veya SDK/proxy yükseltmesi yok.

**Tech Stack:** C++20, yerel Vulkan ve FFX başlıkları, Python test sürücüsü, GCC ASan/UBSan; Windows başlıklarıyla çapraz derleme root akışına bağlı.

**Spec:** `docs/superpowers/specs/2026-11-20-vulkan-query-design.md`

## Global Constraints

- Başlangıç `a7629f2a347b798b859a03c217f78bda9efd4131`; dal `stabilization/vulkan-query-20`.
- Yalnız `FFXFeature.cpp/.h`, `FFXFeature_Vk.cpp`, `FSRFG_Vk.cpp` ve salt okunur `has_volatile_value() const noexcept` accessor'ı için `Config.h` üretim dosyaları.
- İmza `static bool QueryVersionsVulkan(ffxCreateBackendVKDesc* backendDesc);`.
- Null descriptor: SDK sürüm keşfi ertelenir; driver listelemesi korunur.
- Açık tercih denetimi `value_as_chosen().has_value()`; unset ve volatile-only varsayılan açık tercih değildir.
- Hâlâ bulunan version ID'sinin yeni index'i, önceki etkin değer non-volatile açık tercih ise normal atamayla kaydedilir. Önceki etkin değer volatile ise yeni eşleme de volatile kalır; kaydedilmiş ve etkin sayıların eşitliği bu ayrımın yerine kullanılmaz. Missing-ID fallback ve ilk sınırlandırma volatile kalır. Bu, sayısal INI sözleşmesidir; değişen süreçler arası katalog sırası için ID kalıcılığı değildir.
- Üretim gövdeleri testte değiştirilmeden derlenir. İmza/derleme hatası RED kanıtı sayılmaz.
- Son commit ve doğrusal birleştirmeyi root yapar. Binary/release/host/model değişikliği yok.

## Review Focus

- Driver-only önbellek varsayılan index 0'ı gerçek kullanıcı seçimi gibi yorumlamamalı.
- SDK count/fill başarısızlığı boş veya yanlış eşleşen ID/name girdisi bırakmamalı.
- Kaybolan eski version ID'si yeni index'teki başka sürüme sessizce eşlenmemeli.
- Başarısız yenileme context yaratmadan son tam kataloğu geri getirmeli; ters sıradaki retry ve aradaki yeni kullanıcı seçimi doğru ID'yi kullanmalı.
- Negatif menu keşfi genel spoof kapsamını her çizimde açmamalı; ilk provider yükleme/sorgu koruması ve gerçek InitFFX yenilemesi sürmeli.
- İkinci feature başlangıcı temporary fallback'i kalıcılaştırmamalı; açık 0 ve volatile 0 aynı sayıda olsa da farklı kaynak bilgisi korunmalı.
- İkinci feature/cihaz ilk descriptor veya cihaz pointer'ını kullanmamalı.
- SDK DLL yokken mevcut driver-only yolu yeni zorunlu SDK bağımlılığıyla kapanmamalı.

## Task 1: Çağıran bağlamı, menü ve tercih sürekliliği

**Files**

- Modify: `OptiScaler/upscalers/ffx/FFXFeature.h`
- Modify: `OptiScaler/upscalers/ffx/FFXFeature.cpp`
- Modify: `OptiScaler/upscalers/ffx/FFXFeature_Vk.cpp`
- Modify: `OptiScaler/framegen/ffx/FSRFG_Vk.cpp`
- Modify: `OptiScaler/Config.h` — yalnız onaylanan salt okunur accessor; alan, constructor, serialization veya yerleşim değişikliği yok.
- Create: `tests/test_ffx_vulkan_query20.py`
- Create: `tests/ffx_vulkan_query20.cpp.in`
- Modify: `.github/workflows/birim-testleri.yml` — ayrı Vulkan sorgusu adımı; bu dalda toplam 12, storage eklendikten sonra 13 run adımı.

**Interfaces**

- Consumes: yerel `ffxCreateBackendVKDesc`, `ffxQueryDescGetVersions`, gerçek `CustomOptional`, SDK `PfnFfxQuery`, mevcut driver provider.
- Produces: çağıran descriptor'ıyla senkron SDK count/fill; version ID üzerinden açık tercih koruma; mevcut State metadata katalogları.

- [x] Test sürücüsü ve fixture yaz. Gerçek beş query/ensure/init gövdesi, gerçek CustomOptional ve yerel SDK başlıkları derlensin.
- [x] Frozen a762 kaynağını `--source-ref` ile çalıştır. Başarılı derleme sonrası 27 davranış assertion'ı FAIL; 7 mevcut kontrol PASS.
- [x] Dört dosyada tasarlanan minimal değişikliği uygula. SDK sorgusu iki aşamasına aynı stack bağlamını ilet; count/fill hata kayıtlarını temizle.
- [x] Unset/default, explicit 0, volatile-only 0, config-loaded index, missing-ID, driver-only, ikinci cihaz ve D3D12 kontrol testlerini yeşil doğrula: 34/34.
- [x] Odaklı testleri mevcut upstream uyumluluk gate'iyle birlikte çalıştır: 34/34 + 30/30. Kaynak hash'leri ve sanitizer sonuçları saklandı.
- [x] Root kararı: ayrı translation unit derlemesi tekrarlanmayacak; root, storage ile birleştirilmiş committen temiz tam core/NR/host/proxy derlemesi ve 13 adımlık CPU workflow çalıştıracak. Bu gate henüz bu alt task tarafından PASS sayılmaz.
- [x] Yeni bağlamlı bağımsız reviewer dört üretim dosyası + testleri inceledi. İlk karar: 1 önemli retry bulgusu, 2 minör bulgu; kaydetme sınırı ayrıca doğrulandı. İlk inceleme ve hash manifesti korundu.
- [x] Root kararına göre tek dar düzeltme turu: snapshot/başarısız refresh→retry, başarılı açık ID eşlemesinin kalıcı index'i, negatif menü kapsamı ve kesin efekt oracle'ı. Yeni RED başarılı derlemede 30/38 PASS ve 8 FAIL; GREEN 38/38 PASS; upstream regresyonu 30/30 PASS.
- [x] Gerçek `value_for_config → set_from_config` round-trip, retry öncesi yeni seçim ve unset/volatile/missing-ID ayrımı doğrulandı.
- [x] Dokuz dosyalık ilk closure incelemesi yapıldı: önceki üç bulgu kapandı, fakat ikinci InitFFX'in volatile fallback'i kalıcılaştırdığı yeni önemli regresyon bulundu. Karar approved=false; FINAL review, identity, manifest ve patch/handoff round1 adlarıyla korundu.
- [x] Root beşinci üretim dosyası Config.h için salt okunur accessor'ı onayladı. İkinci init/Save, aynı-zero fallback→reorder ve yeni açık kullanıcı ataması testleri eklendi. Davranış RED: 39/42 PASS, 3 FAIL; son GREEN: 42/42 PASS. Gerçek CustomOptional H026 pending/current regresyonu compile/run 0.
- [ ] Son on dosyanın hash manifesti üzerinden bağımsız closure incelemesi. Slot planına göre implementer turunu bitirdikten sonra reviewer'ı root yeniden başlatır.
- [ ] Root son incelemeyi ve hash eşleşmesini kabul ettikten sonra commit/integration yapar; tam gate ve Windows/GPU kabulü ayrı kalır.

### Komutlar

RED:
```sh
python tests/test_ffx_vulkan_query20.py --repo . --source-ref a7629f2a347b798b859a03c217f78bda9efd4131 --out ../continuation20/vulkan-query-red
```
Expected: compile 0; davranış assertion'larında FAIL.

GREEN:
```sh
python tests/test_ffx_vulkan_query20.py --repo . --out ../continuation20/vulkan-query-green
python tests/test_upstream_20.py --repo . --out ../continuation20/vulkan-query-upstream-regression
```
Expected: bütün vakalar PASS, ASan/UBSan temiz.

İnceleme düzeltmesinin korunmuş kanıt dizinleri:

- `continuation20/vulkan-query-review-red` — düzeltme öncesi, derleme 0; 30/38 PASS.
- `continuation20/vulkan-query-review-green` — düzeltme sonrası, derleme 0; 38/38 PASS.
- `continuation20/vulkan-query-review-upstream-regression` — mevcut upstream paketi 30/30 PASS.
- `continuation20/vulkan-query-review/REVIEW.md` — ilk bağımsız inceleme; yeniden yazılmaz.
- `continuation20/vulkan-query-review/FINAL-REVIEW-round1.md` ve `final-review-identity-round1.json` — ilk closure bulgusu; approved=false, tarihsel kayıt.
- `continuation20/vulkan-query-provenance-red` — ikinci düzeltme öncesi, derleme 0; 39/42 PASS ve 3 FAIL.
- `continuation20/vulkan-query-provenance-green` — son kaynak, derleme 0; 42/42 PASS, ASan/UBSan.
- `continuation20/vulkan-query-provenance-h026` — gerçek CustomOptional mevcut pending/current regresyonu compile/run 0.

### Yetki ve kayıt

Bu planın ilerleme kaydı `continuation20/vulkan-query-workflow/progress.md` içinde tutulur. Root'un commit sahipliği nedeniyle alt agent commit oluşturmaz. Onaylanan beş dosya dışındaki üretim dosyalarına dokunulmaz; beşinci dosya Config.h yalnız salt okunur accessor ile sınırlıdır.
