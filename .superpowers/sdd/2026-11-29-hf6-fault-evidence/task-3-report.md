# HF6 · Görev 3 uygulama ve doğrulama raporu

Başlangıç revizyonu `09295c9776d79857a8f9140bdb51447e212fd9d8`. Ürün kimliği `1.1 base-r5-hf6`, sabit ürün sürümü `1,1,0,6` ve sabit upstream dosya sürümü `10,0,0,1`.

## Dosya denetiminin sahipliği ve kabulü

- Açık istekte GUI yalnız mevcut istek kimliğini, ayar neslini ve bellekteki bağımsız girdileri yakalar. Yapılandırma kilidi doluysa o kare yakalamayı erteler. Daniel bootstrap nesli sürerken geçici binding okunmaz. Başarıyla başlamış hostun release/acquire ile yayımladığı sabit dizinlerden ve sürümden kopya alınır. Model kaydı işçide yeni index üzerinden okunur. Senkron `VerifyNrAssets()` uyumluluk girişini çağıranlar bootstrap ve yapılandırmanın tamamlanmasını bekleyebilir.
- `NrAssetValidity.h` bilet, kaynak, durum, iki motor sonucu ve Daniel nedenini tek atomik kelimede taşır. Açık istek eski chooser yetkisini aynı karede kaldırır. Sonuç kendi Pending kelimesini CAS ile değiştirebilir. Bootstrap başlangıcı/sonu, yapılandırma, seçim nesli ve Mochi rota revizyonu kaynakta geçersiz kılınır. Son bilete erişildiğinde otorite Unchecked durumunda kalır. Menü, Daniel global dosya satırı ve seçilebilirlik bu kelimeyi okur. Hostun terminal hatası ve gerçek NR hazır bilgisi ayrı korunur.
- İşçinin Win32 modül referansı vardır. GUI disk/metadata sorgulamaz ve işçiyi beklemez. Bir atomik yuva etkin işçiyi ve en fazla bir sonraki kullanıcı isteğini taşır. Denetim sırasında tıklamaları birleştirir. Yoklama sürerken gelen yeni açık isteği aynı fiziksel işçi, panel kapansa bile tamamlar. İşçi sahipli girdileri ve recorder scope'unu bırakıp modül referansını `FreeLibraryAndExitThread` ile teslim eder. Başlatma hatası tekrar isteğe izin verir. Eski işçi yeni sahip adına yuvayı temizleyemez.
- Tam kontrol öncesi/sonrası Mochi kökleri ve tam ModelSelection ile Daniel runtime/data, index dosyası ve NR kaydı, host, seçilen model, taşıyıcı ve sidecar gözlenir. Normal dosyaların tür, boyut ve zaman damgası, Windows izin verdiğinde birim ve dosya kimliği, bağlantılarda hedef de karşılaştırılır. Gerçek doğrulayıcı önce gözlenen binding'i kullanır ve açık index'ten gelen model kaydını eşleştirir. Normalde geçerli hash sınırları, file-share kısıtları, split module/data kökleri ve SHA doğrulaması korunur.
- Görünür panelde en fazla saniyede bir metadata işi mevcut Checked biletini ödünç alır. Üç ardışık değişmeyen yoklamada bilet, chooser, Daniel availability, seçili motor ve SHA sayısı aynı kaldı. Değişen sonuç yalnız ödünç aldığı kelimeyi geçersiz kılabilir. Dışarıdan değişen dosyalar yeniden gözlendiklerinde anlaşılır.
- Recorder sitesine 105 numaralı `NrAssetWorker` eklendi. İstek nesli ve iş bileti queued/started ile gerçek DanielAssetProbe Boolean sonucunda doğrulandı. Mevcut 1–104 numaraları, HostProgress ABI, dış DLL ABI ve sağlayıcı sırası korundu.

## Ayar sahipliği ve model anahtarı

Config Reload ilgili tüm opsiyonları önce okur, bir kısa kritik bölgede mevcut `set_from_config` politikasıyla yayımlar. Yeni denetim işçisi mutable optional/path referansı taşımaz. Core mod dizini normal Config kuruluşunda, son normalize edilmiş legacy dizin DllMain'in zaten yaptığı normalizasyondan hemen sonra kopyalanır. Yeni DllMain disk işi veya bekleme veya join eklenmedi. Açık model seçimi, ResetMochizuki ve isimli profil Commit aynı sahipli setter'ı kullanır. Effective Original/pending INT4 ve kullanıcının explicit/auto seçimi atomik model anlık görüntüsündedir. Profil Capture seçilmiş optional'ı okur. SaveIni aynı korumadan `value_for_config()` alır. Mevcut WithDefault<bool>(false) politikasında explicit false profil için false olarak seçilidir, fakat INI'de auto yazılır. İki değer testte ayrıştırıldı.

MigrationHostSettings ve migration sonrasındaki PrepareNativeDocument her aşamada güncel, sahipli iki bayrağı okur. Başarısız migration ve önceden tüketilmiş bit, geçerli bileti silmez. Başarılı gerçek migration sonucu artık eski isteği kabul ettiremez. `LmxxfBackend::PrepareModelWorker`, işin sahipli ModelLayout'ını doğrudan `Prepare` çağrısına verir. ABI descriptor ve başarılı `readyModel` aynı flags/passes anahtarını kullanır. Native sonucu ve descriptor parametrelerinin kayıt sınırı değişmedi.

## Davranışsal RED

Çalışma dizini kaynak depo. Aşağıdaki komut üretim onarımlarından önce çalıştı.

```sh
python3 -B tests/test_nr_asset_check_hf6.py --out /workspace/library-files/lemmylevni-r5-hf6-20261129/validation/asset-check/red
```

Ana sonuç `passed=false`, çıkış 1. Üç bileşen ayrı ayrı çıkış 1 verdi. Derleme hatası bu RED'lerin nedeni değildi.

```text
blocked_draw 1 FAIL actual Draw executed the blocking asset probe inline
new-nr-stale-config -6  daniel_bootstrap: /tmp/hf6-assets-vn7p7xrx/probe/daniel_bootstrap.cpp:1718: int main(int, char**): Assertion `!accepted && !DanielRuntime::IsNrAvailable() && "old probe published after a path edit"' failed.
unchanged exit=0
phase=initial epoch=7 task.flags=6656 task.passes=2 parked=1 config.original_at_release=0 config.passes_at_release=2 runtime.flags=6659 runtime.passes=2 runtime.original=0 ready.flags=6656 ready.passes=2 ready.original=0 calls=1 match=1
final_admission=Ready workers=1 strict_calls=1
invariant=PASS case=unchanged
original-changed exit=1
phase=initial epoch=7 task.flags=6656 task.passes=2 parked=1 config.original_at_release=1 config.passes_at_release=2 runtime.flags=14851 runtime.passes=2 runtime.original=1 ready.flags=6656 ready.passes=2 ready.original=0 calls=1 match=0
phase=subsequent epoch=7 task.flags=14848 task.passes=2 parked=1 config.original_at_release=1 config.passes_at_release=2 runtime.flags=14851 runtime.passes=2 runtime.original=1 ready.flags=14848 ready.passes=2 ready.original=1 calls=2 match=1
final_admission=Ready workers=2 strict_calls=2
invariant=FAIL case=original-changed
passes-changed exit=1
phase=initial epoch=7 task.flags=6656 task.passes=2 parked=1 config.original_at_release=0 config.passes_at_release=3 runtime.flags=6659 runtime.passes=3 runtime.original=0 ready.flags=6656 ready.passes=2 ready.original=0 calls=1 match=0
phase=subsequent epoch=7 task.flags=6656 task.passes=3 parked=1 config.original_at_release=0 config.passes_at_release=3 runtime.flags=6659 runtime.passes=3 runtime.original=0 ready.flags=6656 ready.passes=3 ready.original=0 calls=2 match=1
final_admission=Ready workers=2 strict_calls=2
invariant=FAIL case=passes-changed
```

Önceden tutulan 57b5f55 model reproducer'ı ve `model-worker-preflight/results.json` geçmişteki exit değerleriyle duruyor. Yeni kalıcı fixture aynı gerçek PrepareAsync/PrepareModelWorker/Prepare gövdelerini, gerçek CustomOptional ve gerçek kayıt ABI'sini kullanır. Started semaforu yazmayı ve okumanın devamını sıralar.

## GREEN

```sh
python3 -B tests/test_nr_asset_check_hf6.py --out /workspace/library-files/lemmylevni-r5-hf6-20261129/validation/asset-check/green
```

Çıkış 0, `passed=true`. Alt komutların gerçek argv'leri, çıkışları, stdout/stderr ve SHA-256 değerleri `green/results.json`, iç derleme komutları ve vaka kayıtları `green/*-results.json` içindedir.

```text
blocked_draw 0 PASS blocked_draw actual_imgui=true windows=false
unchanged_polls 0 PASS unchanged_polls actual_imgui=true windows=false
stale_poll 0 PASS stale_poll actual_imgui=true windows=false
start_failures 0 PASS start_failures actual_imgui=true windows=false
exception 0 PASS exception actual_imgui=true windows=false
capture_contention 0 PASS capture_contention actual_imgui=true windows=false
same_draw_recheck 0 PASS same_draw_recheck actual_imgui=true windows=false
name 0 PASS name actual_imgui=true windows=false
explicit_validation 0 PASS explicit_validation actual_imgui=true windows=false
not_checked 0 PASS not_checked actual_imgui=true windows=false
choose_off 0 PASS choose_off actual_imgui=true windows=false
future_schema 0 PASS future_schema actual_imgui=true windows=false
choose_daniel 0 PASS choose_daniel actual_imgui=true windows=false
independent_availability 0 PASS independent_availability actual_imgui=true windows=false
unavailable_daniel 0 PASS unavailable_daniel actual_imgui=true windows=false
return_mochi 0 PASS return_mochi actual_imgui=true windows=false
actual_blocked_draw 0 PASS actual_blocked_draw actual_imgui=true windows=false
new-nr-stale-config 0 PASS new-nr-stale-config
new-nr-stale-accept 0 PASS new-nr-stale-accept
new-nr-stale-bootstrap 0 PASS new-nr-stale-bootstrap
new-nr-rejected-boot 0 PASS new-nr-rejected-boot
new-nr-metadata 0 PASS new-nr-metadata
new-nr-file-changed 0 PASS new-nr-file-changed
new-nr-bad-sha 0 PASS new-nr-bad-sha
new-nr-bad-sidecar 0 PASS new-nr-bad-sidecar
new-nr-state-contention 0 PASS new-nr-state-contention
unchanged exit=0
phase=initial epoch=7 task.flags=6656 task.passes=2 parked=1 config.original_at_release=0 config.passes_at_release=2 runtime.flags=6659 runtime.passes=2 runtime.original=0 ready.flags=6656 ready.passes=2 ready.original=0 calls=1 match=1
final_admission=Ready workers=1 strict_calls=1
invariant=PASS case=unchanged
original-changed exit=0
phase=initial epoch=7 task.flags=6656 task.passes=2 parked=1 config.original_at_release=1 config.passes_at_release=2 runtime.flags=6659 runtime.passes=2 runtime.original=0 ready.flags=6656 ready.passes=2 ready.original=0 calls=1 match=1
phase=subsequent epoch=7 task.flags=14848 task.passes=2 parked=1 config.original_at_release=1 config.passes_at_release=2 runtime.flags=14851 runtime.passes=2 runtime.original=1 ready.flags=14848 ready.passes=2 ready.original=1 calls=2 match=1
final_admission=Ready workers=2 strict_calls=2
invariant=PASS case=original-changed
passes-changed exit=0
phase=initial epoch=7 task.flags=6656 task.passes=2 parked=1 config.original_at_release=0 config.passes_at_release=3 runtime.flags=6659 runtime.passes=2 runtime.original=0 ready.flags=6656 ready.passes=2 ready.original=0 calls=1 match=1
phase=subsequent epoch=7 task.flags=6656 task.passes=3 parked=1 config.original_at_release=0 config.passes_at_release=3 runtime.flags=6659 runtime.passes=3 runtime.original=0 ready.flags=6656 ready.passes=3 ready.original=0 calls=2 match=1
final_admission=Ready workers=2 strict_calls=2
invariant=PASS case=passes-changed
PASS actual ResetMochizuki, named profile commit, grouped Reload, normalized path, migration consumption, optional SaveIni and contended capture
```

Birleşik Draw testinde gerçek Dear ImGui, üretim NrAssetCheck ve bütün DanielRuntime.cpp aynı uygulamada birbirine bağlıdır. Gerçek yürütüm CheckedAsset::Open platform sınırında durdurulurken kareler, Off ve tekrarlı düğme tıklamaları ilerler. Gerçek yol setter'ı eski isteği düşürür. İşçinin gerçek probe sonucu 1 olsa da global yayın eski sonucu kabul etmez. Ek Daniel testinde kabulü önkontrolden sonra ve CAS'tan önce durdurup hem yeni pozitif dosya sonucunu hem ayrı senaryoda bootstrap sonucunu yayımladık. Eski işin dönüşü ikisini de değiştiremedi. Ters yarışta bootstrap tamamlanmadan değişen yol, eski bootstrap yayınını düşürdü.

## Etkilenen komutlar

Kaynak deponun kökünden aşağıdaki komutlar çalıştırıldı. `affected/results.json` bu komutların sonuçlarına ve tam loglarına işaret eder. `anr_routes-obsolete-seam.json` eski fixture Config tipinin taşınamayan mutex üyesi nedeniyle oluşan geçici derleme hatasını da korur. İlgili Reload bölümü ayrı metoda taşınınca bu FG test tipindeki kullanılmayan alan kaldırıldı ve özgün rota vakaları geçti.

```sh
python3 -B tests/test_nr_asset_check_hf6.py --out /workspace/library-files/lemmylevni-r5-hf6-20261129/validation/asset-check/green
LD_LIBRARY_PATH=/workspace/library-files/lemmylevni-r4-resume-20261128/toolchain/tools/windows-cross/usr/lib/x86_64-linux-gnu python3 -B /tmp/hf6-task3-cross.py
python3 -B tests/test_daniel_integrated_paths238.py --out /tmp/hf6-t3-final-paths
python3 -B tests/test_daniel_bootstrap.py --out /tmp/hf6-t3-verified-bootstrap
python3 -B tests/test_daniel_live2381.py --out /tmp/hf6-t3-verified-live
python3 -B tests/test_daniel_nr_live_menu.py --out /tmp/hf6-t3-verified-live-menu
python3 -B tests/test_nr_prepare2381.py --out /tmp/hf6-t3-final-prepare
python3 -B tests/test_mochizuki_storage_roots20.py --out /tmp/hf6-t3-final-storage
python3 -B tests/test_mochizuki_model_alias20.py --out /tmp/hf6-t3-final-aliases
python3 -B tests/test_mochi110_model_writers.py --out /tmp/hf6-t3-final-writers
python3 -B tests/test_fault_evidence_integration_hf6.py --case stale_worker --case historical_dictionary --out /tmp/hf6-t3-final-fe
PYTHONPATH=packaging/v110 python3 -B -m unittest test_historical_contracts.CurrentVersionContract
python3 -B tests/test_fg_nr_combinations238.py --out /tmp/hf6-t3-verified-fg_nr_combinations238
python3 -B tests/test_anr_routes.py --out /tmp/hf6-t3-verified-anr_routes
python3 -B tests/test_nr_live_adapter2381.py --out /tmp/hf6-t3-extra-nr_live_adapter2381
python3 -B tests/test_daniel_swapchain_interop.py --out /tmp/hf6-t3-extra-daniel_swapchain_interop
python3 -B tests/test_daniel_binding_retry.py --out /tmp/hf6-t3-extra-daniel_binding_retry
python3 -B tests/test_mochi_live_settings.py --out /tmp/hf6-t3-extra-mochi_live_settings
python3 -B tests/test_mochi010_menu_replay.py --out /tmp/hf6-t3-extra-mochi010_menu_replay
```

Windows hedefinde 9 gerçek üretim birimi bağımsız `clang-cl /clang:-fsyntax-only` kontrolünden geçti. `cross-syntax/results.json` her birinin eksiksiz argv/cwd ve logunu içerir. Sabit LLVM shared-library dizini ile yürütüldü. İlk deneme bu LD_LIBRARY_PATH olmadan derleyiciyi yükleyemedi. Tam çekirdek derlemesi çalıştırılmadı. 48 workflow grubunun isim/sıralaması, özel 36/41 konumları ve HF4 runtime SHA-256 `2126769905d75623e48ff7f77bae0f5c59c64743bd4aec021486855fe6e88154` ayrı `identity.json` içinde doğrulandı.

## Dosyalar ve sınırlar

Aşağıdaki dosyalar bu çalışmada değişti. Ek fixture include'ları yalnız yeni gerçek bağımlılığı veya aynı gerçek gövdenin recorder bağımlılığını CPU derlemesine taşır.

- `OptiScaler/dlssnr/backend/NrAssetCheck.h`
- `OptiScaler/dlssnr/backend/NrAssetValidity.h`
- `OptiScaler/framegen/nvngx/DanielNrAssets.h`
- `tests/nr_asset_check_hf6.cpp.in`
- `tests/nr_asset_config_fixture.py`
- `tests/nr_asset_controller_fixture.py`
- `tests/nr_asset_settings_hf6.cpp.in`
- `tests/nr_model_worker_hf6.cpp.in`
- `tests/test_nr_asset_check_hf6.py`
- `tests/test_nr_model_worker_hf6.py`
- `.github/workflows/birim-testleri.yml`
- `OptiScaler/Config.cpp`
- `OptiScaler/Config.h`
- `OptiScaler/diagnostics/FaultEvidenceSites.def`
- `OptiScaler/dllmain.cpp`
- `OptiScaler/dlssnr/DlssNr_Menu.cpp`
- `OptiScaler/dlssnr/backend/LemmylevniControls.cpp`
- `OptiScaler/dlssnr/backend/LmxxfBackend.cpp`
- `OptiScaler/dlssnr/backend/LmxxfBackend.h`
- `OptiScaler/dlssnr/backend/MochizukiProfilesMenu.h`
- `OptiScaler/dlssnr/backend/MochizukiRouteController.cpp`
- `OptiScaler/dlssnr/backend/NrEngineMenu.h`
- `OptiScaler/dlssnr/backend/Selector.cpp`
- `OptiScaler/framegen/nvngx/DanielRuntime.cpp`
- `OptiScaler/framegen/nvngx/DanielRuntime.h`
- `OptiScaler/menu/RuntimeStatusMenu.h`
- `OptiScaler/resource.h`
- `docs/diagnostics/FAULT-EVIDENCE.md`
- `docs/superpowers/plans/2026-11-29-hf6-fault-evidence.md`
- `docs/superpowers/specs/2026-11-29-hf6-fault-evidence.md`
- `packaging/v110/test_historical_contracts.py`
- `provenance/mochi110-upstream.json`
- `tests/daniel_runtime_bootstrap.cpp.in`
- `tests/daniel_runtime_win32_fake.h`
- `tests/daniel_swapchain_interop.cpp.in`
- `tests/fault_evidence/historical_sites.py`
- `tests/fg_nr_combinations238.cpp.in`
- `tests/mochi110_model_writers.cpp.in`
- `tests/mochi_live_settings.cpp.in`
- `tests/mochizuki_model_alias20.cpp.in`
- `tests/mochizuki_storage_roots20.cpp.in`
- `tests/nr_engine_menu236.cpp`
- `tests/nr_live_adapter2381.cpp.in`
- `tests/nr_prepare2381.cpp.in`
- `tests/optimized_alias_menu_flags.cpp.in`
- `tests/test_anr_routes.py`
- `tests/test_daniel_binding_retry.py`
- `tests/test_daniel_bootstrap.py`
- `tests/test_mochi110_model_writers.py`
- `tests/test_mochizuki_model_alias20.py`
- `tests/test_mochizuki_storage_roots20.py`
- `tests/test_nr_engine_menu236.py`
- `tools/fault-evidence-schema-v1.json`

Kanıtlar CPU, kontrollü Win32/loader/hash ve D3D ABI sınırları, gerçek dosya sistemi ve çapraz derleyici üzerindendir. Windows DLL, fiziksel GPU ve oyun çalıştırılmadı. Gözlenen model anahtarı hatasının raporlanan oyun takılmasına neden olup olmadığı bilinmiyor. Temiz core build, tüm workflow, bağımsız inceleme ve paketleme denetleyicinin sonraki kapılarıdır.

## Bağımsız inceleme sonrası düzeltme turu 1

İnceleme tabanı `d10e9bc6e3b377d051236c5791ef5cc0eb1bab1b`, uygulama ve kalıcı test commit’i `1401c88e1a3fb2babf8973580813b6e9e6514201`. Beş Important bulgu için RED ve GREEN özetleri sırasıyla `validation/asset-check/fix1/red/results.json` (`passed: false`) ve `validation/asset-check/fix1/green/results.json` (`passed: true`) içindedir. Her özet grup komutuna, gerçek çıkış koduna, kaynak ve çıktı SHA-256 değerlerine bağlanır. Aşağıda `S` bu Git çalışma ağacını, `V` ise bu turun kanıt dizinini gösterir.

### Üretim değişiklikleri ve davranış

| Bulgu | Uygulama ve kalıcı kapsam |
|---|---|
| 1. Model hazırlığı | `LmxxfBackend.cpp/.h` ve `MochizukiControlOverrides.inc`. Kuyruğa giren görev host ayarlarını sahiplenir. Hostun belirlediği alanlar oturumun kendi ABI varsayılanlarının üzerine uygulanır. Aynı yakalanmış ham geçiş ve kilit açma değerleri hem efektif descriptor sayısını hem SetControls paketini belirler. Kabul edilmiş eşit pakette yeniden gönderim yapılmaz. Reddedilen pakette strict PrepareModel çağrısı ve hazır anahtar yayını yoktur. Aynı efektif layout ile kilit açma değişikliği yeni model işi üretmez. Normal kare SendControls çağrısı güncel host ayarlarını kullanmayı sürdürür. `passes_mode` host ABI’sinde ve hostun Reno alan listesinde yer almaz. |
| 2. Menü/kök çekişmesi | `LemmylevniControls.cpp/.h` ve `DlssNr_Menu.cpp`. Host, mevcut Resolve ile kilit dışında seçtiği ilk geçerli modül/veri çiftini CAS ile süreç ömrüne yayımlar. Erken başarısız çözüm seçim hakkını tüketmez. Devam eden başka bir başarılı seçim varsa tüm tüketiciler o çifti kullanır. RenderMenu henüz yayımlanmamış kökü gözlemlerken dosya sorgusu başlatmaz. NativeRouteRequest’in 250 ms önbelleği tüketici thread’ine aittir. Böylece bir tüketicinin INI okuması diğerini ortak bir kilitte bekletmez. Normal başlangıçta dllmain mevcut rota sahibini zaten başlatır. Korunan runtime Binding’e değişiklik yoktur. |
| 3. Dosya kimlikleri | `NrEngineAssets.h` ile `NrAssetCheck.h`. Her iki yol aynı seçili runtime, ağırlık ve maske kapsamındaki shader listesini dolaşır. Manifest ayrıca gözlenir. Hash doğrulayıcısı ve metadata gözlemi yükleyicinin aynı göreli dosya yolunu kullanır. Dosya tipi, göreli yol bileşenlerinin reparse durumu, boyut, mtime ve dosya kimliği doğrulama öncesi, Daniel probundan sonra ve yoklamada karşılaştırılır. Windows kolu volume serial/file index'i okur. Eksik metadata ile olumlu yayın yapılamaz. Değişmeyen yoklama bilet ve bitleri korur. |
| 4. Terminal durum | `DanielRuntime.cpp`. Host yükleme hakkını tüketmişse ve başlangıç başarısızsa bootstrap işçisi hata metnini durum mutex’lerini almadan önce süreç ömrüne bir kez yayımlar. Durum okuyucusu yayınlanmış hatayı acquire ile görür. Başlangıç henüz sonuçlanmamışsa ayrı host bekleme satırını gösterir. Eşzamanlı başarılı veya bekleyen dosya denetimi terminal hata satırını değiştirmez. NrReady koşulları aynı kalır. |
| 5. Birleşik doğrulama | Gerçek ImGui, EngineMenu::Draw, üretim callback’i, Config::QueueNrEngine, Profiles::Queue, RequestSelection, geçersizleştirme, DrawNativeSettings, DrawOfficialControls, NativeRouteRequest ve uyumluluk Read/OriginalModelInstalled gövdeleri aynı fixture içinde çalışır. İki motor aynı üretim CheckedAsset tanımını kullanır. DanielRuntime.cpp ile gerçek Open/okuma, hash güncelleme ve sonuç karşılaştırması tek C++ çeviri birimindedir. İşçi gerçek dosya baytlarını okurken menü Off kabul eder. |

Kalıcı test bağımlılıkları `nr_control_fixture.py`, `nr_prepare2381.cpp.in`, `test_nr_prepare2381.py`, `nr_model_worker_hf6.cpp.in`, `test_nr_model_worker_hf6.py`, `nr_real_asset_fixture.py`, `nr_menu_real_platform.cpp.in`, `nr_engine_menu236.cpp`, `test_nr_engine_menu236.py`, `nr_asset_check_hf6.cpp.in`, `test_nr_asset_check_hf6.py`, `daniel_runtime_bootstrap.cpp.in`, `nr_engine_assets.cpp`, `mochizuki_model_alias20.cpp.in`, `mochizuki_storage_roots20.cpp.in`, `test_mochizuki_storage_roots20.py` ve `test_mochizuki_idle_owner.py` altındadır. Spec ve planda yalnız ilgili Task 3 sözleşmesi güncellendi.

### RED komutları ve gözlenen çıktılar

```sh
S=/workspace/library-files/lemmylevni-r4-resume-20261128/source-r4-hotfix
V=/workspace/library-files/lemmylevni-r5-hf6-20261129/validation/asset-check/fix1
cd "$S"
python3 -B "$V/red/model/probe.py" "$S"
python3 -B "$V/red/root/probe.py" "$S"
python3 -B tests/test_daniel_bootstrap.py --out /tmp/t3f1-terminalred --case new-nr-terminal-host-refused
python3 -B "$V/red/legacy-hash/probe.py" "$S"
python3 -B tests/test_nr_engine_menu236.py --real-probe --production-base d10e9bc6e3b377d051236c5791ef5cc0eb1bab1b --vendor "$V/vendor-paths.json" --out /tmp/t3f1-final-red
```

İlk iki komut inceleme tabanında özgün bağımsız deneylerin kopyalarıyla yürütüldü. Terminal deneyi aynı üretim tabanında yeni çekişme kontrolüyle derlendi. Tam derlenmiş kaynak `red/status/baseline.cpp` içindedir. Son komut bağımsız deneydeki yeni, gerçek digest fixture’ını aynı eski üretim gövdeleriyle yürütür. Bu beş komutun her biri 1 döndürdü.

- Modelde ilk iş `task=2 / SetControls=3 / FrameInfo=2 / stack=3 / ready=2` oldu. Reddedilen SetControls için `controls.cache_valid=0 runtime.stack=1 ... ready.passes=2` ve sonraki aynı anahtar için `final_admission=Ready` görüldü.
- İlk kök gözlemi `contended=1 menu_returned_before_release=0` verdi. Birleşik gerçek menü deneyi ayrıca `FAIL unbound Draw performed root filesystem query` üretti.
- Terminal deneyinde `expected=Daniel NR: HostStart başlangıcı reddetti; yeniden başlatma gerekli` yanında `checked=Host, model ve copy adapter dosyaları doğrulandı.` ve `pending=Dosyalar denetleniyor.` yazıldı. Eski hash fixture’ında `original_verify=1 changed_same_size_verify=1 expected_changed_verify=0` çıktısı eşit uzunlukta bozulan dosyanın kabul edildiğini gösterdi.
- Birleşik RED 7/14 geçti. Unbound menü ve runtime/manifest/shader için denetim sırasındaki ve sonrasındaki altı dosya değişimi başarısızdı. Runtime değişiminden sonra `same_size=1 same_mtime=1 ... final=1142 ... correct=0` görüldü. Ağırlığın eski metadata gözlemi bu iki ağırlık kontrolünü zaten geçiyordu.

### GREEN komutları ve gözlenen çıktılar

```sh
python3 -B tests/test_nr_asset_check_hf6.py --out "$V/green/final"
python3 -B tests/test_nr_engine_menu236.py --real-probe --vendor "$V/vendor-paths.json" --out /tmp/t3f1-release-vendor
python3 -B tests/test_nr_prepare2381.py --out /tmp/t3f1-prepare-final
python3 -B tests/test_mochizuki_storage_roots20.py --out /tmp/t3f1-roots-final
python3 -B tests/test_mochizuki_model_alias20.py --out /tmp/t3f1-policy
ASAN_OPTIONS=detect_leaks=0 python3 -B tests/test_mochizuki_idle_owner.py --out /tmp/t3f1-idle
LD_LIBRARY_PATH=/workspace/library-files/lemmylevni-r4-resume-20261128/toolchain/tools/windows-cross/usr/lib/x86_64-linux-gnu python3 "$V/run-cross-syntax.py"
```

Her komut 0 döndürdü. Ana koşucu 16 Draw, 14 birleşik gerçek Draw/probe, 10 Daniel ve 7 model senaryosu ile ayar derleme/çalıştırma kontrollerini geçti. Gerçek paket girdileriyle ikinci birleşik koşu da 14/14 geçti. Hazırlık fixture’ı 40/40, kök fixture’ı 23/23, model menü kontrolleri 149/149 ve varlık politikası fixture’ı başarılıydı. Boş/güvenilmeyen ağırlık digest’i reddedildi. Idle resume, yeni oturuma aynı kontrol paketinin yalnız bir defa iletildiğini gösterdi. Gerçek Windows hedefi için DlssNr_Menu, LemmylevniControls, LmxxfBackend ve DanielRuntime derleme birimleri syntax kontrolünü geçti.

```text
controls_rejected=1 attempts=1 prepares=0 ready_epoch=0
unlock-changed: sent_passes=8 effective=4 unlock=0 -> sent_passes=8 effective=8 unlock=1
equivalent-unlock: final_admission=Ready workers=1 strict_calls=1
off_generation=2 invalidated=1 file_hashes=919 host_hashes=1 compatibility_reads=0 native_queries=1 workers=1
off_generation=2 invalidated=1 file_hashes=930 host_hashes=1 compatibility_reads=30 native_queries=31 workers=1
unpublished_menu_filesystem_queries=0 worker_filesystem_queries=5
same_size=1 same_mtime=1 case=runtime-after before=0 final=2048 sha_opens=919 host_hashes=1 correct=1
same_size=1 same_mtime=1 case=shader-after before=0 final=2048 sha_opens=919 host_hashes=1 correct=1
```

Tam stdout, derleme komutları ve test kaynak bilgileri her grup dizinindedir. Native/compat uyumlu değişmeyen yoklamada ek SHA sayısı sıfırdır. Aynı uzunlukta bozuk runtime baytları yalnız Mochi sonucunu kapatır. Çekişmeli terminal durum testinde `expected`, `checked` ve `pending` alanlarının üçü de gerçek HostStart ret metnine eşittir.

### Kanıt sınırları ve öz inceleme

Üretim SHA karşılaştırması CPU üzerinde gerçek baytları OpenSSL SHA-256 ile işledi. Win32 dosya API’sinin yerine POSIX/C dosya işlemleri kullanıldı. Dosya paylaşma kiplerinin Windows çekirdeğindeki zorlaması, DLL yükleme, gerçek native ağ hazırlığı, oyun ve GPU çalıştırması bu deneylerin dışında kaldı. Model ABI kaydedicisi gerçek host ve native sanitization/stack-pass gövdelerini çalıştırır. Host ayar listesi native Fast kipini açmaz. Normal-kare kalite ve sağlayıcı politikalarına değişiklik yapılmadı.

CI fixture’ı kapalı paket girdilerinin bulunmadığı koşullarda kontrollü baytlar ve açık test digest’leri kullanır. Dosya adları, maske politikası, shader boyutları ve üretim doğrulayıcı gövdeleri aynıdır. Ek paket koşusunda NeuralHub hostu ile Mochi runtime’lar, seçilen gerçek ağırlık ve shader baytları yerel doğrulanmış girdilerden kopyalandı. `green/draw-real/trust-data.json` dosyasında `fixture_digest_replacements={}` bulunur. Daniel’in beş baytlık indeksli model/carrier örnekleri, üretim Open’a verdikleri SHA ile denetlenir. Kökü zaten bağlı menünün mevcut ayar dosyası okuması ölçümde görünür. Ucuz yoklama dosyanın gözlenen kimliğini karşılaştırır. Aynı dosyada içeriği değiştiren bir yazıcının bütün gözlenen metadatayı eski haline getirmesini tespit etmek tam hash gerektirir.

`git diff --check` geçti. Korunan runtime kaynak dizinleri ve workflow dosyası inceleme tabanıyla aynı. Önceki kimlik kapısındaki 48 grup ve özel 36/41 konumları korunuyor. Sabit runtime DLL SHA-256 değeri `2126769905d75623e48ff7f77bae0f5c59c64743bd4aec021486855fe6e88154`. Tüm workflow, temiz ürün derlemesi, yayın ve bağımsız yeniden inceleme denetleyicinin aşamalarıdır.


## İkinci düzeltme turu

İnceleme tabanı `8e614e547be35a61644027fce5cd335d85aaff01`. Davranışsal RED kaynak ve test commit’i `cf6dc744318a3d89e74bcd7d5ff11c22e9a0f9e6`. GREEN uygulama ve test commit’i `6dfa8f1bd7054ddcee546be0719cc17474ae3d3b`. Her iki aşamada komuttan hemen önce ve sonra HEAD, tree ve temiz git durumu kaydedildi.

### Üretim ve kalıcı regresyonlar

1. `OptiScaler/dlssnr/backend/LmxxfBackend.{cpp,h}` içinde sonraki isteğin `Ready` kararı, sahipli işçiye taşınan aynı denetim paketinin ağ kodlamasını ve doğrusal ışık birimini, DRS modunu, çalışma ölçeğini ve etkin hareket kılavuzunu kapsıyor. Host geçerli kılavuzu sunabilirken render çözünürlüğünü izleme de kimliğe katılıyor. Hareket yoksa bu anahtarın takip bileşeni kapalı. Zamansal kılavuz kararı da işçide yakalanmış seçimden geliyor. Paket kaynaklı yedi gerçek düzen değişikliği sıradaki istekte ayrı hazırlık yapıyor. Kayıt bağlantısı `SetControls`, gerçek `FrameInfo`, worker key ve strict callback boyunca korunuyor.
2. `OptiScaler/dlssnr/backend/NrAssetCheck.h` içinde alınamayan dosya kimliği Mochi'nin olumlu sonucunu engelliyor. Değişmeden kalan aynı eksik gözlem, kendi kaynağı doğrulanmış Daniel sonucunu aynı bilette yayımlamaya ve sonraki metadata yoklamalarında kullanmaya izin veriyor. İstek/sahiplik, seçim, ayarlar, bootstrap, öncesi/sonrası dosya kimliği ve karşılaştırmalı yayın denetimleri yerinde. Geçerli durumdan dosya değişikliğine geçişin eski olumlu biletini iptal ettiği kalıcı vakalar yeniden geçti.
3. `tests/nr_real_asset_fixture.py`, `tests/nr_menu_real_platform.cpp.in` ve `tests/nr_engine_menu236.cpp` gerçek StorageRoots gövdesinin UI girişlerini, gerçek kök dosya sorgularından ayrı ölçüyor. Gerçek ImGui Draw, ilk çözümlemede park eden işçi bırakılmadan 250 ms'lik NativeRouteRequest önbelleği süresi geçince çalışıyor. Aynı derlenmiş fixture okunabilir, baştan beri eksik, erişim reddi ve bozuk SHA davranışlarında açık denetimi ve üç metadata yoklamasını ölçüyor.
4. `tests/nr_control_fixture.py`, `tests/nr_model_layout_fixture.py`, `tests/nr_model_worker_hf6.cpp.in` ve `tests/test_nr_model_worker_hf6.py` sabit revizyonun gerçek `SetControls` RenoDX sanitizasyonunu, `DrsExtent` ve kova alanlarını, motion boyutu sınırlandırmasını, `working_resolution`, strict prepare içindeki RenoDX key atamalarını ve `NetworkKey::Covers` gövdelerini derliyor. Her değişiklik park edilmiş eski iş, sonraki istek ve sonraki kararlı kabul boyunca karşılaştırılıyor. Köklere yönelik düzeltme bu turda yalnız fixture'ı değiştirdi.

**Denetim kapsamı.** Uyumluluk hostu RenoDX yolunu açar. Özgün model ve etkin pass sayısı önceki anahtarda kalır. Ağ için kaynak kodlaması, linear unit, DRS ve çalışma çözünürlüğü denetimleri aynı paketten alınır. Geçmiş gücü, yoğunluk, ton ve geçiş uygulaması ağın immutable anahtarı için girdi değildir. Runtime DRS geçmişi, Vulkan biçim/blit kapasitesi, interleaved modu, semantik model/layer seçimi ve diğer runtime/INI varsayımları mevcut sahiplerindedir. Host, aygıt özelliği veya DRS geçmişi nedeniyle bir kontrolün etkisiz kalacağına ilişkin tahmin yapmaz. Bu nedenle geometriyle ilgili bir ayarın gerçekten aynı boyutu verdiği kimi aygıt durumları bir hazırlık çağrısı daha alabilir. Native `Covers` bu durumda mevcut ağın isteği karşıladığını belirler. Üretim değişikliği saf RenoDX derecelendirme ayarlarını anahtara eklemez. Alanların normalizasyonu ve boyutlar hakkındaki CPU karşılaştırması desteklenen RGBA16F ve blit kabulü ile yapılmıştır.

### RED / GREEN komutları ve çıktı

Çalışma dizini `/workspace/library-files/lemmylevni-r4-resume-20261128/source-r4-hotfix`. Her komutun tam ortamı, çalıştırılan ikili argümanları, stdout/stderr, derleme ve yerel çalıştırma sonuçları `HF6/validation/asset-check/fix2/{red,green}/<grup>/` altında. Her grubun `command.json` ve `results.json` dosyaları çevreyi, çıkış kodunu ve kaynak kimliğini birlikte veriyor. Tam test çıktısının içerik özeti aşağıda.

```sh
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python -B tests/test_nr_model_worker_hf6.py --source /workspace/library-files/lemmylevni-r4-resume-20261128/source-r4-hotfix --out /tmp/hf6-fix2-model-grwoj_66/output
# red/model  exit=1  passed=false  cases=17  stdout_sha256=d2bd67ad0285b347413ddf530fe11c1af9f20ab50311970058b43b67fd841001
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python -B tests/test_nr_engine_menu236.py --real-probe --out /tmp/hf6-fix2-menu-gfy1t0gn/output
# red/menu  exit=1  passed=false  cases=18  stdout_sha256=37aa91445d00cf924ba6e5d669b848ffc913ee2df7988f8cf993ba6eaf9d67c9
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python -B tests/test_nr_model_worker_hf6.py --source /workspace/library-files/lemmylevni-r4-resume-20261128/source-r4-hotfix --out /tmp/hf6-fix2-model-anbobcvg/output
# green/model  exit=0  passed=true  cases=17  stdout_sha256=9a7d4305edd54614f46cb02e4ba80355d33748a4c2531e6860b8064b408065fc
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python -B tests/test_nr_engine_menu236.py --real-probe --out /tmp/hf6-fix2-menu-bx2ur4rc/output
# green/menu  exit=0  passed=true  cases=18  stdout_sha256=be19a9feed8cfbf93483637e0b6c49e53594036e0b9358c7a161cb95afbe68b6
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python -B tests/test_nr_engine_menu236.py --out /tmp/hf6-fix2-fake-menu-pb98td87/output
# green/fake-menu  exit=0  passed=true  cases=16  stdout_sha256=746198d01dd461ca19f9017f5d936c84556ad65e7b09a9c851745acca67b5ed7
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python -B tests/test_nr_prepare2381.py --out /tmp/hf6-fix2-prepare-wu03gk5c/output
# green/prepare  exit=0  passed=true  cases=40  stdout_sha256=b58b25ea2e59554813ecfbbffc1825192c1d0c5835ce574ac1ef9dfe8c460a63
```

| Deney | RED sonucu | GREEN sonucu |
|---|---|---|
| Kaynak kodlama 1 → 3 | Native Covers 0, host Ready, bir strict çağrı | Native Covers 0, host Deferred, ikinci strict çağrı güncel ağı karşılıyor |
| Doğrusal nit, ölçek, takip, DRS auto ve always | Her birinde sonraki host isteği yanlış Ready | Beşinde iki worker ve iki strict çağrı, sonra Ready |
| Temporal açıkken sıraya alınan kılavuz | Eski işçi yeni false ayarını okudu. Eski ağ 1190×677 oldu | Eski iş 640×360 kılavuzu kullandı, sonraki iş güncel 1190×677 ağı hazırladı |
| Kozmetik yoğunluk, hareket yokken takip, 1'e kırpılan ölçek | Üçü de tek işçi | Tek işçi ve tek strict çağrı. Eşdeğer pass/unlock ve reddedilen SetControls kontrolleri de geçti |
| Sabit erişim reddi | `complete=0 stable=1 checked=0 mochi=0 daniel=0 global=0` | `complete=0 stable=1 checked=1 mochi=0 daniel=1 global=1 accepted=1 poll_workers=3 poll_hashes=0 polls=1` |
| İzin verilen, eksik, bozuk SHA | Bağımsız Daniel kullanılabilir | Her birinde üç yoklama ve sıfır tekrar SHA. Yalnız okunabilir/doğru içeriğin Mochi biti 1 |
| Park sırasında yayımlanmamış kök | `parked=1 ui_storage_roots=0 ui_filesystem_queries=0` | `parked=1 ui_storage_roots=1 ui_filesystem_queries=0 worker_filesystem_queries=5` |

Gerçek menüde normal ve uyumluluk seçimi, tam özetlemede Off, tek işçi, eski sonucun atılması ve dosya değiştirme vakaları da geçti. Normal kontrol menüsü 16/16, gerçek menü 18/18, sahipli model işçisi 17/17, gerçek aday hazırlık gövdeleri 40/40. Toplam 91 CPU vaka çalıştırması. Win64 hedefli iki gerçek host TU için `python HF6/validation/asset-check/fix2/cross.py 6dfa8f1bd7054ddcee546be0719cc17474ae3d3b` çalıştırıldı. Çıktı `OptiScaler_dlssnr_backend_LmxxfBackend_cpp 0 661` ve `OptiScaler_dlssnr_DlssNr_Menu_cpp 0 777`. Sayılar sırasıyla çıkış kodu ve derleyicinin bildirdiği fiili dosya sayısı. Tam clang-cl argv, cwd, ortam, her dosya ve log SHA değeri `green/windows-syntax/results.json` içinde.

**Kanıt ve sınırlar.** `HF6/validation/asset-check/fix2/results.json`, her iki fazın indeksini ve özgün bağımsız incelemenin dokuz dosya hash’ini tutar. Aşama indekslerindeki `passed` gerçek Boolean’dır. Dokuz davranışsal RED kaydı vardır (yedi model, iki menü). İlk iki RED menü denemesi GCC'nin çoklu TU bağımlılık kaydını ve assembler PATH çözümünü düzelten alıcı denemeleridir. İkisi de ayrı dizinde başarısız olarak saklandı. Davranışsal RED menüsü daha sonra aynı temiz commit üzerinde tüm 18 vakayı çalıştırdı. Son komutlarda her derleme birimine ait gerçek GCC/Clang bağımlılıkları ve Python’un okuduğu üretim/test girdileri doğrulandı. Sentezlenmiş test TU’ları ve dış başlık kaynakları, derleme anında hash’lendi. Önceki fix1 kanıtları ve donmuş kapsam eki yerlerinde korundu.

Gerçek POSIX erişim reddi bu çalıştırmada ayrıcalıksız uid 1000 ile oluştu. Tam menü fixture’ı gerçek Open/dosya akışı ile OpenSSL SHA karşılaştırmasını, commit içindeki belgeli fixture güven verisini ve gerçek ImGui/denetim gövdelerini kullanır. Dosya erişimi Windows ACL ve BCrypt ile denenmedi. Model testindeki CPU D3D kaynak/aygıt vekilleri kontrollü RGBA16F, başarılı blit ve yerel SetControls sınırını sağladı. Bu turda Windows DLL, oyun, Vulkan/GPU, gerçek Present, tam workflow veya paket çalıştırılmadı. Korumalı runtime kaynakları ve binary, ABI, kalite sırası, süre politikaları ve 48 workflow adımı bu turdaki değişiklik listesinde yoktur.
