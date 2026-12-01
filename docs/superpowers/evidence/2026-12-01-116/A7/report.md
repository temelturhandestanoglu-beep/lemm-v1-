# A7 — DLL keşfinde kurucu yedeğinin dışlanması

İlk üretim denemesi hedefli Linux CPU doğrulamasını geçti. Kabul edilmiş uygulama tabanı `cb750740f312a6b867a264fc03c9e1dbbc536fe0`, ağaç `649cb22cd7d58b2ff0bd8ae1ccd185435ee4cd81`. Sabit 1.1.5 RED tabanı `b885f390ef6a8266ad364555c2e809855eb46ef7`, ağaç `b937e4c86efee330409c3d29990e09e9afa860a1`. İlk RED çalışmadan önce ürün dizininde `git diff --exit-code -- OptiScaler` sonucu 0 idi.

## Uygulama

- `OptiScaler/Util.cpp:601–615` satırlarındaki `isInstallerHistory`, `isDanielData` yanında yol bileşenlerini mevcut wide casefold ile ayrı ayrı karşılaştırır. Tam `lemmylevni-h024-history` bileşeni doğrudan adayı eler. Bileşenler karşılaştırmadan önce normalleştirilmez.
- Ortak BFS `:622–625` satırlarında başlangıç ve fallback köklerinin tüm bileşenlerini denetler. `:642–650` satırlarında daha önce denetlenmiş bir dizinin alt öğesi için yeni bileşeni denetler. Yedek dizini kuyruğa eklenmez. Aranan dosyanın adı da tam eşleşirse aday elenir. History içindeki ilk kök elense bile dışarıdaki meşru fallback kökü aranabilir.
- İşletim yolunun varsayılanında dışlama etkindir. Dört fallback seçimi, ilk mevcut marker sonrası durma, doğrudan aday önceliği, BFS'nin sığlık önceliği, Streamline kapısı ve Daniel indeks dışlaması aynıdır.

## RED ve GREEN

İlk işlevsel RED, ürün kaynakları değişmeden önce sabit `git show` nesnelerini derledi. Son iki senaryo ilk GREEN sonrasında eklendi. İkisi de üçüncü argümanı atlar ve XeFG ile DLSSG varsayılan çağrılarını kullanır. İkinci ölçümde ilk üretim yaması aynı kaldı.

| Çalıştırma | Derleme / betik çıkışı | Geçen senaryo | Geçen kontrol | History dizini açma girişimi |
| --- | --- | --- | --- | --- |
| İlk 1.1.5 RED | 0 / 1 | 12/36 | 107/180 | 35 |
| İlk üretim denemesi | 0 / 0 | 36/36 | 180/180 | 0 |
| Genişletilmiş 1.1.5 RED | 0 / 1 | 12/38 | 110/190 | 41 |
| Genişletilmiş ilk üretim denemesi | 0 / 0 | 38/38 | 190/190 | 0 |

| Senaryo | Sabit 1.1.5 | İlk üretim denemesi |
| --- | --- | --- |
| Yalnız transaction/rollback yedeği, gerçek günlükteki dizin şekli | Yedek DLL, 5 yasak açma | `nullopt`, 0 yasak açma |
| Sığ yedek ve meşru Streamline yolu | Yedek DLL, 1 yasak açma | `OptiScaler/streamline/nvngx_dlss.dll`, 0 yasak açma |
| Derin rollback yedeği ve meşru Streamline yolu | Streamline DLL, 1 yasak açma | Aynı Streamline DLL, 0 yasak açma |
| Yedeğin altında dizinler var, aranan DLL yok | `nullopt`, 3 yasak açma | `nullopt`, 0 yasak açma |
| Başlangıç kökü history veya history torunu | Yedek aday döner veya history açılır | `nullopt`, 0 yasak açma |
| Dört fallback kökünde yalnız yedek veya yedek ve meşru SDK | Yedek DLL seçilir | Sırasıyla `nullopt` ve tam meşru SDK yolu, 0 yasak açma |
| History bileşeni dışında kalan fallback | İçerideki doğrudan yedek kazanır | Dışarıdaki meşru SDK kazanır |
| Benzer ön ek, son ek ve içeren dizin adları | Bulunur | Altı senaryoda aynı tam yol ve dosya kimliği |
| Doğrudan ve sığ aday önceliği, üç Streamline kapısı ve doğrudan XeFG Streamline | Beklenen sonuçlar | Aynı |

Ek vakalar tam history adlı BFS dosyasını, çok bileşenli doğrudan adayı ve `..` öncesindeki history bileşenini kapsar. Ağaç derinlikleri 1, 3 ve 12, küçük, karışık ve büyük harf varyantları kullanır. Eski NGX yaprağındaki dört vaka tüm çalıştırmalarda aynı çıktıyla geçti. İndeksin explicit, registry, repaired, aliased ve managed-alias kaynakları ile canlı FG ve NR retarget senaryoları gerçek Daniel gövdesiyle 7/7 karşılaştırıldı. Tüm kayıtlar iki sürümde eşit.

## Komutlar

Çalışma dizini `/workspace/lemmylevni-src`. `$proof` değeri `/tmp/lemmylevni116-evidence/A7`. Python çağrılarında `PYTHONDONTWRITEBYTECODE=1` kullanıldı. NGX betiği GCC 14.2.0 ile `c++ -std=c++23 -fsanitize=undefined -fno-sanitize-recover=all "$out/ngx-bootstrap.cpp" -o "$out/ngx-bootstrap"` çalıştırdı. Kesin derleme ve probe argümanları ilgili `results.json` dosyalarında kayıtlı.

| Komut | Çıkış |
| --- | --- |
| `git diff --exit-code -- OptiScaler` ilk RED öncesi | 0 |
| `python3 tests/test_ngx_bootstrap_payload.py --baseline --out "$proof/pinned-functional-red"` | 1, işlevsel RED |
| `python3 tests/test_ngx_bootstrap_payload.py --out "$proof/production-attempt-1-green"` | 0 |
| `python3 tests/test_ngx_bootstrap_payload.py --baseline --out "$proof/pinned-final-red"` | 1, işlevsel RED |
| `python3 tests/test_ngx_bootstrap_payload.py --out "$proof/production-attempt-1-final-green"` | 0 |
| `python3 tests/test_daniel_bootstrap.py --out "$proof/daniel-current"` ve aşağıdaki yedi `--case` argümanı | 0 |
| `python3 "$pinned/tests/test_daniel_bootstrap.py" --repo "$pinned" --out "$proof/daniel-pinned"` ve aynı yedi `--case` argümanı | 0 |
| `git diff --check`, yeni dosyaların satır sonu denetimi ve compact JSON üyelerinin ham dosya bayt/SHA doğrulaması | 0 |

Daniel koşularının ortak argümanları

```text
--case new-ngx-explicit-indexed-models
--case new-ngx-registry-indexed-models
--case new-ngx-repaired-indexed-models
--case new-ngx-aliased-indexed-models
--case new-ngx-managed-alias
--case new-shared-ngx-live-index-retarget-fg
--case new-shared-ngx-live-index-retarget-nr
```

Sabit Daniel kaynakları `pinned=$(mktemp -d /tmp/lemmylevni-a7-daniel-pinned.XXXXXX)` ile açılan dizine, seçilmiş git nesnelerinden `git archive` ve `tar -xf` ile çıkarıldı. Kökün gerçek adı `daniel-pinned/source-root.log` içinde. Çıkarılan dosyalar `OptiScaler/Util.cpp`, `Config.cpp`, `DllNames.h`, `hooks/LibraryLoad_Hooks.cpp`, `menu/menu_common.cpp`, `diagnostics/FaultEvidenceOperations.h`, `diagnostics/FaultEvidence.h`, `diagnostics/FaultEvidenceState.h`, `diagnostics/FaultEvidenceSites.def`, `framegen/nvngx/DanielRuntime.cpp`, `framegen/nvngx/DanielNrAssets.h`, `framegen/nvngx/DanielHostContract.h`, `framegen/nvngx/DanielSharedSettings.h`, `framegen/nvngx/DanielRuntimePaths.h`, `dlssnr/backend/Kind.h`, `dlssnr/backend/NrAssetValidity.h` ve `tests/{daniel_runtime_bootstrap.cpp.in,daniel_runtime_win32_fake.h,test_daniel_bootstrap.py}`. Dal ve ref işlemi yapılmadı. Daniel betiği C++20 ASan/UBSan kullandı. İki derlemede de aynı mevcut fixture uyarıları görüldü, ana dosyaya yerleştirilen `#pragma once` ve fake loader çağrılarının sayısal argümanındaki iki `NULL`.

## Kanıt sınırları ve öz denetim

- NGX fixture tam `FindFilePath`, `IsSubpath` ve `SysUtils.h` içindeki dar ve geniş casefold gövdelerini derler. Tek `directory_iterator` constructor çağrısı gözlemciye yönlendirilir. Gözlemci yolu kaydeder ve aynı yolu, seçenekleri ve `error_code` referansını gerçek Linux filesystem iterator'ına aktarır. Ayrı doğrulama, bu tek çağrı adı dışında gövdenin bire bir aynı olduğunu dört çalıştırmada denetledi. Oracle, geçici ağaç kurulurken verilen yasak yolları kullanır. Meşru başlangıç ve fallback açmaları pozitif kontrol olarak ölçülür.
- Config, State, mod/exe yolu, boş Daniel indeks sınırı, günlükler ve mevcut Windows loader/file-attribute ile D3D nesne sınırları fixture'a aittir. Nereden döndüğü gerçek dosya yolu ve küçük yer tutucu dosyanın içeriğinden ölçülür. Ayrı Daniel koşusu gerçek Daniel gövdesini, mevcut Win32/loader/hash/host export fakes ile çalıştırır.
- `source-equality.json` 20/20 kaynak eşitliği içerir. İmza, `IsSubpath`, Daniel dışlama gövdesi, Streamline kapısı, fallback bölümü, `FindFilePath` dışındaki bütün Util.cpp metni, dört eski NGX vakasının assertion gövdeleri ve mevcut Daniel fixture kaynakları kontrol edildi. Üretim değişikliği tek `FindFilePath` gövdesindedir. 53 canonical CPU grup kimliği aynı, A7 mevcut 42. grubun NGX yaprağına eklendi.
- Kural leksik yol bileşenini inceler. Linux fixture native Windows drive/UNC ve yeniden ayrıştırma davranışını, fiziksel GPU'yu, NGX DLL yüklemesini ve CoH3 oyununun çalışmasını yürütmedi. Herhangi bir yapı engeli veya hedefli test hatası açık kalmadı. Tam 53 grup CPU kabulü, commit ve yayın ayrı denetleyici adımlarıdır.
- Upstream portu, Daniel kaynak değişikliği, yeni ilerleme sarmalayıcısı ve dağıtılan ikili eklemesi yok.

| Değişen kaynak veya fixture | SHA-256 |
| --- | --- |
| `OptiScaler/Util.cpp` | `2d7a9bdb73b1b0ed11f6d3690360a845e3d85060cafc16c0b3513057d3b1261e` |
| `tests/test_ngx_bootstrap_payload.py` | `3aff9b34651874f4b9f8ee41f8abec30fcf5cb26733fa801f343773f79f97655` |
| `tests/ngx_history_discovery_cases.py` | `454bc7c9574a83c1530e2e2907ed5ef1a68cb1d9977f4f6e48d77da131e80445` |

Kabul edilen taban ve 1.1.5 `Util.cpp` SHA-256 değeri `b5bafd4e2155cac66d85e7568d1908b43c9fb2de076cd790b298c1ba9510e936`. Ham kanıt 40 dosyada 596.592 bayt, en büyük dosya 138.144 bayt. Altı üretilen test ikilisi kaldırıldı. Tüm ham günlükler, JSON ve derlenen kaynak türetimleri duruyor. İzlenecek `docs/superpowers/evidence/2026-12-01-116/A7/targeted.json` 44.928 bayt ve SHA-256 `be3a6f1edd3719371ea43828427794cbf8f2e7e6c2a94658e094d4e9667c36da`. Ham dosyaların her biri için boyut ve SHA-256 bu kayıtta yer alır.

## I1 — Türkçe karakter yereli ve ikinci üretim denemesi

İlk aday `0773bdd1697b1a32ed86c5214ffcea5dd899efa8` Türkçe karakter yerelinde A7 kuralını ihlal etti. `::towlower(L'I')` etkin `tr_TR.utf8` yerelinde U+0131 (`ı`) döndürdüğü için büyük harfli yedek dizini tanınmadı. İncelemecinin gerçek dosya sistemi izi `review-locale/` altında korunuyor. Aynı dizin C yerelinde elendi, Türkçe yerelde açıldı ve yedek DLL seçildi.

`OptiScaler/Util.cpp:601–615`, sabit history bileşenini karşılaştırırken yalnızca ASCII `A–Z` karakterlerini `a–z` aralığına dönüştürüyor. Tam bileşen eşleşmesi ve bütün arama noktaları aynı. İki adayın yardımcı fonksiyon dışındaki `Util.cpp` baytları eşit. `SysUtils.h` ve Daniel/Streamline casefold gövdeleri aynı, derlenen diğer sekiz üretim parçasının SHA-256 değerleri eşit.

Yeni probe isteğe bağlı karakter yerelini doğrudan `std::setlocale(LC_CTYPE, …)` çağrısıyla etkinleştirdi. Gerçek `std::towlower(L'I')` sonucu C için 105 (U+0069), beş Türkçe senaryonun her biri için 305 (U+0131) olarak kaydedildi. İki koşu sistemde kurulu `tr_TR.utf8` kullandı. Fixture, sistemde bulunmazsa geçici ve özel bir dizinde `localedef` ile kurmayı dener. Bu dal bu makinede çalışmadı. Yerel etkinleşmeden veya beklenen libc eşlemesi görülmeden Türkçe vaka geçemez. Yasak açma ölçümü, aynı dosya sistemi iterator gözlemcisinden geliyor.

| Kontrol | İlk adayın RED sonucu | İkinci adayın GREEN sonucu |
| --- | --- | --- |
| Derleme / test betiği çıkışı | 0 / 1 | 0 / 0 |
| Yeni yerel senaryoları | 1/6 | 6/6 |
| Yeni yerel assertion'ları | 18/36 | 36/36 |
| Yeni yerel senaryolarında yasak açma girişimi | 7 | 0 |
| Mevcut dosya sistemi senaryoları / assertion'ları | 38/38 ve 190/190 | 38/38 ve 190/190 |
| Mevcut NGX vakaları | 4/4 | 4/4 |

C yerelindeki kontrol iki adayda da `nullopt` döndürdü. İkinci aday Türkçe yerelde büyük harfli path içeren doğrudan adayı eliyor, history altındaki başlangıç ve fallback köklerini açmıyor, normal BFS içinde history çocuğuna inmiyor ve meşru fallback SDK'sını seçiyor. İlk aday bu beş senaryoda da yedeği seçti. Derleme günlükleri ve probe stderr çıktıları boştu.

Komutlar `/workspace/lemmylevni-src` altında çalıştı. `$proof` değeri `/tmp/lemmylevni116-evidence/A7`.

| Komut | Çıkış |
| --- | --- |
| `git diff --exit-code -- OptiScaler` ilk adayın yerel RED koşusundan önce | 0 |
| `PYTHONDONTWRITEBYTECODE=1 python3 tests/test_ngx_bootstrap_payload.py --out "$proof/locale-attempt-1-red"` | 1, işlevsel RED. Ürün düzeltmesi henüz uygulanmamıştı |
| `PYTHONDONTWRITEBYTECODE=1 python3 tests/test_ngx_bootstrap_payload.py --out "$proof/locale-attempt-2-green"` | 0 |
| `git diff --check` ve hedefli ham dosya bayt/SHA denetimi | 0 |

| İkinci adayda değişen kaynak veya fixture | SHA-256 |
| --- | --- |
| `OptiScaler/Util.cpp` | `5b784d4c222631efa16e2aedef5f1f8360dbe508571bd89b50c783aa3f42be6f` |
| `tests/test_ngx_bootstrap_payload.py` | `bcbb6e016483c16633ce8ff19c7b1f7d1bb09f3c485ec16c65fcac7a2bf65453` |
| `tests/ngx_history_discovery_cases.py` | `54379468d190e69d1f7daa309b40e69a222720972fec97e27580bc6470254256` |

`locale-fix.json` 26.275 bayt, SHA-256 `291db062cf87f7e69d0aff891ea2e0cea1455529c5af16708394978ef0973516`. Kayıt eski ve yeni aday kaynaklarının, türetilmiş derleme birimlerinin, locale probe ve iterator gözlemci gövdelerinin SHA-256 değerlerini içeriyor. İki alt koşunun komutları, çıkışları ve izleri ile 13 hedefli ham dosyanın boyut ve SHA-256 değerleri de kayıtlı. Yeni ham kapsam 189.771 bayt, en büyük dosya 64.918 bayt. Önceki 40 hedefli ham dosyanın bayt ve SHA-256 değerleri tekrar eşleşti. Yalnız iki yeni derleme ikilisi kaldırıldı. İncelemecinin kayıtları ve ilk denemenin rapor metni duruyor.

Yeni locale senaryoları mevcut 42. CPU grubu NGX yaprağında. İlk denemenin tam CPU koşusu inceleme ardından durduruldu. İkinci adayın tam CPU kabulü ve yayın denetleyiciye ait. Önceki üç Daniel fixture uyarısı ayrıca kaydedilmişti ve bu düzeltmede kapsam dışı kaldı. Windows, fiziksel GPU ve oyun yürütülmedi.
