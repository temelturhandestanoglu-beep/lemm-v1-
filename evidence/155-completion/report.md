# 1.5.5 — tamamlanan çıkarım kimliği, kare yaşı ve öncelikli tanı

- GetInfo'nun mevcut 728 baytlık öneki korunur; 840 bayta yalnızca alan eklenir. Eski çağırana yalnızca istediği tam alanlar kopyalanır. Eski runtime'da yeni alanlar `unknown` kalır.
- `Session::completion`, başarılı gerçek `vkQueueSubmit` sonrasında slot/session/job/frame/model/settings/submit-serial kimliğini sabitler. Kimlik yalnızca mevcut slot-fence beklemesi veya mevcut toplu drain başarıyla tamamlandıktan sonra yayımlanır. Yeni Vulkan beklemesi/poll eklenmez. Query desteği, query sonucu veya zamanlama örneği gerektirmez; timeout/başarısız submit/iptal tamamlanma sayılmaz.
- Host'taki 128 girişlik kayıt, hazırlanan runtime işiyle yerel input kimliğini eşler. `phase=complete`, `gpu_completion=runtime_slot_fence`, `runtime_session/job/frame`, `completion_serial`, `completed_result_age_frames` verir. Yaş, fence'in gözlendiği andaki yerel NR input giriş sayısı farkıdır; fiziksel Present/FG kare sayısı, GPU süresi veya tamamlanmanın ilk gerçekleştiği an değildir. Eşleme silinmişse, oturum/iş/model/ayar kimliği uyuşmazsa yaş bilinmiyor kalır.
- Bu kanıt Vulkan çıkarımı ve kendi output-staging işlemi içindir. Oyunun D3D12 nihai kopyasının veya ekran sunumunun tamamlandığını kanıtlamaz: `displayed=unknown`. `completed_model_applied` yalnızca runtime işinin model çıktısına ilişkindir. `result_age_ms` için kanıt yoksa sıfır yazılmaz.
- Reset isteği tek atomik neden maskesiyle taşınır; eski boolean ile aynı reset kararlarını korur. Bilinen nedenler: startup, host_api, host_frame, frame_gap, time_gap, extent, pass_count, queue_switch, network_install, fallback, cancelled, no_motion, reno_stage. Sonuncusu gerçek RenoDX callback'inin ek reset isteğidir; onun iç alt nedeni tahmin edilmez. Hazırlık/gönderim/tamamlanma maskeleri aynı iş kimliğine bağlıdır.
- Tanı bütçesi saniyede toplam 16: normal 8, hata/iyileşme geçişi 4, reset 2, completion 2. Sürekli sağlıklı kayıtlar geçiş rezervlerini tüketmez. Dolu 128 tamponda kritik olay bir normal örneği değiştirebilir; tarama sabit sınırlıdır. Aynı hatanın seli yine sınırlanır. Dosya yazımı/asenkron 4 MiB+önceki dosya sınırı korunur. Tüm karelerin kaydedildiği iddia edilmez; drop sayacı reddedilen/değiştirilen örnekleri sayar.
- Capture formatı ve karşılaştırma aracı 840 baytı kabul eder; 616/624/728 desteği sürer. Karşılaştırma aracında yalnızca boyut izin listesi değişti; ROI işlemleri değiştirilmedi.

## Doğrulama

`python tests/test_nr_completion_155.py --out /tmp/155-completion-release-evidence` başarılı:

- Yeni gerçek üretim helper'ları: başarılı submit/fence, timeout/failure, query bağımsızlığı, iptal, sıra dışı slot tamamlanması, eski ABI/canary, kayıt silinmesi ve oturum uyuşmazlığı; UBSan/Werror.
- Üretim GetInfo ve gerçek RunNetwork submit kuyruğunun çıkarılmış C++ gövdesi: 3 Python test, driver dönüşleri kontrollü doubles. Query kapalıyken completion kimliğinin kalması ve eski çağıranın bayt sınırı gerçek gövdede sınanır. Query'yi completion için zorunlu kılan mutasyon test tarafından reddedilir.
- Gerçek tanı/snapshot/queue helper'ları ve STALL Present/Watch gövdesi: sağlıklı selden sonra 400 ms'de tek hata ve aynı saniyede iyileşme, gerçek frame kimlikleri; ilk reset; tekrarlı hata seli ve dolu tampon önceliği.
- Zamanlama regresyonları: üç CPU/helper/ABI fixture ve bir **gerçek yazılım Vulkan** programı. `/usr/lib/chromium/vk_swiftshader_icd.json` ICD'si ile Vulkan API/queue/komut buffer'ı/timestamp query/fence çalıştırılır; yük buffer-fill'dir. Fiziksel GPU, oyun, model veya gönderilen Stage shader'ı çalıştırılmaz. Ayrı üretim yerleştirme denetimi yeni GPU beklemesi olmadığını doğrular.

Negatif kontroller üretim çalışma ağacını değiştirmeyen kopyalarda çalıştırıldı: önceki tek global olay bütçesi `priority.TryPush(failure,400)` assertion'ında; başarısız fence'i başarılı sayan mutasyon `!Complete(...false...)` assertion'ında reddedildi (ikisi de exit -6). `negative/results.json` ve loglar kayıttadır.

Yeni birleşik runner'ın tam komutları/exit değerleri, üretim kaynak SHA-256'ları ve ayrıntılı fixture logları `green/` altındadır. `git diff --check` temizdir. Windows PE cross-build sonucu bu commit'ten sonra ayrı build-result kaydında üretilecektir; fiziksel donanım/oyun sonucu değildir.
