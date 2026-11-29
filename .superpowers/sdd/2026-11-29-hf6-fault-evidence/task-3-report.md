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
