# Lemmylevni 1.5.5 — kuyruk ömrü ve NR tanısı

## Değişiklik

- `AmdBridge::Run`, doğrulanmış kuyruktan ödünç aldığı COM referansını RAII ile son `ReadGpuTime(q)` çağrısından sonrasına kadar tutuyor. Kuyruk sahibi değişse veya erken dönüş olsa bile referans dengesi korunuyor.
- Gerçek Run erken dönüşleri, özel iş hazırlığı ve ertelenmiş gönderim kabulü aynı monoton yerel `frame` kimliğini taşıyor. NGX parametre adresi `stream`; runtime kimliği kanıt varsa `runtime_frame`, yoksa `unknown`.
- Sabit 128 olaylık tampon, saniyede 16 kabul sınırı ve try-lock üretici var. Biçimlendirme/dosya erişimi ayrı, modüle sabitlenmiş iş parçacığında. `amd_nr_frames.log` en fazla 4 MiB; tek `.previous` dosyası tutulur. Yeni yazıcı eski render `Message/Diag` mutex'ini almıyor. İş parçacığına ait sabit tampon süreç ömrü boyunca tutulur.
- STALL, mevcut `Present(now)` içinde sabit boyutlu tutarlı örnek yakalıyor; Watch `State`/`Config` okumuyor. Yayın mutex'i meşgulse Present beklemiyor; eski örnek korunuyor, bağımsız atomik heartbeat ilerliyor. Log örneğin yaşını gösteriyor. Menü çağrısı değişmedi; ek entegrasyon çağrısı gerekmiyor.
- NR elde edilemediğinde mevcut kaynak/fallback davranışı korunuyor; FG girişi veya seçilen sağlayıcı değiştirilmiyor.

## Alanların gerçek anlamı

- `depth` / `motion`: yalnızca kaynak bulunması ve allocation extent yeterliliği (`missing`, `extent_invalid`, `extent_valid`, `unknown`). `guide_freshness=unknown` ve `guide_state=unverified` özellikle yazılır; bu katman runtime'ın format/state/freshness denetimini yaptığını iddia etmez.
- `source_reset`: yalnızca NGX Get başarılıysa yes/no. Host gözlemlediği reset nedenleri `reset_mask`: 1 kaynak isteği, 2 atlanan explicit stage, 4 çözünürlük, 8 subrect, 16 foveation, 32 host post-effect ayarı. Backend içi bütün reset nedenleri bu sınırda erişilebilir değil.
- `result_age_ms=unknown`: bu sınırda tamamlanmış GPU sonucunun yaşı mevcut değil. Doğrulanmış proof için ayrı `cpu_observation_age_ms`, runtime'ın CPU gözlem tick'inden hesaplanır; sıfır meşru ölçümdür, bilinmeyen sıfır değildir. `gpu_completion=unknown` açıkça gösterilir.
- Olaylar kasıtlı örneklenir; `suppressed_enqueue_total` tampon/limit/try-lock yüzünden düşen olayları sayar. Disk hatasında render engellenmez; başarısız dosya yazımı garanti edilmez.

## Doğrulama

1. RED: yeni helper/include henüz yokken derleme başarısız (`red.log`); admission ve bounded-log API'leri henüz yokken ilgili test derlemeleri başarısız (`red-admission`, `red-bounded-log`).
2. GREEN: `python tests/test_nr_frame_diagnostics.py --out evidence/155-diagnostics/green` — iki gerçek C++ test executable, `-Wall -Wextra -Werror -fsanitize=undefined`; tamamı başarılı. Biri gerçek queue/diagnostic/snapshot helper'larını, diğeri STALL header'ının tam Present/Watch gövdesini kontrollü OS/host doubles ile çalıştırır.
3. Dört davranış mutasyonu assertion ile reddedildi: Borrow AddRef kaldırma; eksik proof'u kabul etme; saniye limitini kaldırma; Snapshot Publish'i bloklayan lock'a çevirme (`mutations/results.json`). Mutasyon sonrası kaynaklar geri yüklenip GREEN tekrar çalıştırıldı. Özellikle meşgul reader altında Publish'in 100 ms içinde false dönmesi sınanır.
4. `c++ -std=c++20 -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -no-pie -pthread tests/nr_frame_diagnostics.cpp -o /tmp/nr-frame-diagnostics-asan` ve `ASAN_OPTIONS=detect_leaks=0 /tmp/nr-frame-diagnostics-asan evidence/155-diagnostics/asan-files` — başarılı (`asan.log`).
5. `.github/workflows/birim-testleri.yml` içindeki 5 C++ + 3 Python temel testi başarılı (`baseline/results.json`). Python ASan testleri, bu ortamın ptrace/leak-sanitizer sınırı nedeniyle `ASAN_OPTIONS=detect_leaks=0` ile çalıştırıldı.
6. `python tests/test_nr_source_detail_lifetime.py --out evidence/155-diagnostics/source-detail-lifetime` — 18/18 gerçek lifetime helper senaryosu başarılı.
7. `python -m py_compile tests/test_nr_frame_diagnostics.py` ve `git diff --check` — başarılı.

## Açık sınırlar

- Bu görevde Windows/D3D12 DLL derlemesi veya fiziksel GPU/oyun çalıştırması yapılmadı. AmdBridge bağlantıları kaynakta incelendi; taşınabilir testler AmdBridge'in tamamını derlemez. Üst entegrasyonda Windows derlemesi gerekli.
- Queue testleri gerçek üretim sahiplik helper'ını deterministik COM-reference doubles ile çalıştırır; gerçek sürücü kuyruğunda yürütme testi değildir. STALL fixture gerçek Watch/Present gövdesini kullanır; gerçek Windows detach/unload testi değildir.
- Depodaki ayrı eski `pre_sr_admission_140.py`, başlangıç halinde mevcut olmayan `8b720cd...` geçmiş nesnesini ister. Geçici adapter güncellemesiyle bu adım aşıldığında fixture'da daha eski `NativePool::events/Each/recycledSeen` ve `ilDepth` eksikleri görüldü. Kapsam dışı fixture değişiklikleri geri alındı; bu eski suite için başarılı sonucu iddia edilmiyor. Geçici denemenin hataları `pre-sr.log` içinde tutuldu.
