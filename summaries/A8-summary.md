# A8 — Mochizuki bellek durumu

Durum: TAMAM. Üretim ikinci aday 0433461e856b521437e83e9e9f824efde6374de0; test sınırı uyarlaması b0f63a8e3a57a1a948d4890bcc84475bd448bf75. Üretimde üçüncü aday yok.

Komut: `python3 -B tests/test_nr_oom_recovery25.py --out /workspace/scratch/d239fefbcaff/work116/a8-recovery/targeted` — 134/134, ASan+UBSan. Aynı fixture sabit 1.1.5 üzerinde 134 kontrolde 48 red; ilk A8 adayında 33 red. Yeniden deneme izinin 408 satırı tabanla aynı.

Tam CPU komutu: `python3 -B /workspace/scratch/d239fefbcaff/work116/a8-recovery/run_cpu_light.py --repo /workspace/lemmylevni-src --out /workspace/scratch/d239fefbcaff/work116/a8-final-cpu --workers 2 --revision b0f63a8e3a57a1a948d4890bcc84475bd448bf75`. Bu sarmalayıcı53 kanonik komutu ve kaynak korumasını aynen çalıştırır, yalnız çıktı saklamasını sadeleştirir.

Sonuç: 53/53 grup, 0 başarısız, 0 atlanan; source_unchanged=true. Önceki49/53 koşusunun 7/48 F5 fixture, 41 PrepareFrame fixture ve 42 eksik tarihsel Git nesnesi engelleri giderildi. x86, shader ve diğer mevcut assertions korunmuştur.

Değişen üretim/fixture dosyaları:

- `OptiScaler/dlssnr/amd/AmdBridge.cpp`
- `OptiScaler/dlssnr/amd/AmdBridge.h`
- `OptiScaler/dlssnr/amd/PresentExperimental.h`
- `OptiScaler/dlssnr/backend/NrLiveSwitch.h`
- `OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiMemoryStatus.h`
- `OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp`
- `OptiScaler/menu/menu_common.cpp`
- `docs/superpowers/evidence/2026-12-01-116/A8/attempt2-report.md`
- `docs/superpowers/evidence/2026-12-01-116/A8/attempt2-targeted.json`
- `docs/superpowers/evidence/2026-12-01-116/A8/first-candidate.json`
- `docs/superpowers/evidence/2026-12-01-116/A8/report.md`
- `tests/f5_preparation_hf6_fixture.cpp.in`
- `tests/nr_oom_recovery25.cpp.in`
- `tests/nr_oom_recovery25_ui.cpp.in`
- `tests/nr_vram_replacement136.py`
- `tests/test_f5_auto_ffx115.py`
- `tests/test_fsr_admission_1472.py`
- `tests/test_mochizuki_fast_status.py`
- `tests/test_nr_oom_recovery25.py`
- `tests/test_overlay_1471.py`
- `tests/test_status_line114.py`

Windows, fiziksel GPU ve oyun çalıştırılmadı. Oyun sonucu iddiası yok.

## Tam CPU RED (49/53) — ilk ve son 40 satır

```text
{"event": "start", "index": 44, "name": "1.03 yaşam döngüsü, sahiplik, gerçek kayıt sınırları ve hata enjeksiyonu (CPU)"}
{"event": "start", "index": 46, "name": "1.1 Mochi ayar geçişi, tek sahip, GPU tamamlanması ve model uyumu (CPU)"}
{"event": "complete", "index": 44, "exit": 0, "seconds": 260.499}
{"event": "start", "index": 5, "name": "Sunum sahipliği ve bloklamama regresyonları (CPU)"}
{"event": "complete", "index": 5, "exit": 0, "seconds": 127.18}
{"event": "start", "index": 24, "name": "2.0 kaynak ve paket sözleşmesi"}
{"event": "complete", "index": 46, "exit": 0, "seconds": 426.706}
{"event": "start", "index": 9, "name": "Daniel ayar, iç kilit ve kaynak bırakma regresyonları (CPU)"}
{"event": "complete", "index": 24, "exit": 0, "seconds": 121.367}
{"event": "start", "index": 8, "name": "Daniel sürüm ve başlangıç uyumluluğu (CPU)"}
{"event": "complete", "index": 9, "exit": 0, "seconds": 91.713}
{"event": "start", "index": 1, "name": "C++ birim testleri"}
{"event": "complete", "index": 1, "exit": 0, "seconds": 11.682}
{"event": "start", "index": 2, "name": "Alpha11 FG sahipliği ve Vulkan görüntü listesi regresyonları (CPU)"}
{"event": "complete", "index": 2, "exit": 0, "seconds": 13.314}
{"event": "start", "index": 3, "name": "Python testleri"}
{"event": "complete", "index": 3, "exit": 0, "seconds": 13.48}
{"event": "start", "index": 4, "name": "Kamera, D3D12 kaynak durumu ve kare zamanlama regresyonları"}
{"event": "complete", "index": 4, "exit": 0, "seconds": 50.663}
{"event": "start", "index": 6, "name": "Mevcut wrapper ve ANR uyumluluk kontrolleri (CPU)"}
{"event": "complete", "index": 8, "exit": 0, "seconds": 109.651}
{"event": "start", "index": 7, "name": "F5 hareket, geçmiş ve gömülü shader regresyonları (CPU)"}
{"event": "complete", "index": 7, "exit": 1, "seconds": 18.451}
{"event": "start", "index": 10, "name": "2.0 bloklamama ve NGX kapanış regresyonları (CPU)"}
{"event": "complete", "index": 6, "exit": 0, "seconds": 41.428}
{"event": "start", "index": 11, "name": "2.1 Present ve kaynak çıkarma regresyonları (CPU)"}
{"event": "complete", "index": 11, "exit": 0, "seconds": 8.731}
{"event": "start", "index": 12, "name": "FPS incelemesi hareket geçerliliği ve sunum bildirimleri (CPU)"}
{"event": "complete", "index": 12, "exit": 0, "seconds": 22.474}
{"event": "start", "index": 13, "name": "2.2 NR oturumu ve kuyruk sahipliği (CPU)"}
{"event": "complete", "index": 10, "exit": 0, "seconds": 52.509}
{"event": "start", "index": 14, "name": "2.2 XeSS gerçek girdiler ve yaşam döngüsü (CPU)"}
{"event": "complete", "index": 14, "exit": 0, "seconds": 17.234}
{"event": "start", "index": 15, "name": "2.2 Türkçe Durum sekmesi ve gözlem sahipliği (CPU)"}
{"event": "complete", "index": 15, "exit": 0, "seconds": 10.005}
{"event": "start", "index": 16, "name": "2.2 kare kimliği, SDK durumu ve beklemeyen menü (CPU)"}
{"event": "complete", "index": 16, "exit": 0, "seconds": 43.663}
{"event": "start", "index": 17, "name": "2.2 OpenGL çocuk sunumu kaynak ömrü (CPU)"}
{"event": "complete", "index": 13, "exit": 0, "seconds": 92.185}
{"event": "start", "index": 18, "name": "2.2 Vulkan çocuk sunumu ve ortak kaynak ömrü (CPU)"}
[ara çıktı atlandı]
{"event": "start", "index": 33, "name": "2.3.6 Daniel NR, F5 ve paket sözleşmesi (CPU)"}
{"event": "complete", "index": 32, "exit": 0, "seconds": 7.961}
{"event": "start", "index": 34, "name": "2.3.7 eski oyun FSR, DXVK ve tam paket regresyonları (CPU)"}
{"event": "complete", "index": 34, "exit": 0, "seconds": 23.436}
{"event": "start", "index": 35, "name": "2.3.8 Daniel Fast Passes ve yükseltme sözleşmesi (CPU)"}
{"event": "complete", "index": 35, "exit": 0, "seconds": 21.962}
{"event": "start", "index": 37, "name": "2.0 resmi kaynak uyarlamaları (CPU)"}
{"event": "complete", "index": 33, "exit": 0, "seconds": 160.056}
{"event": "start", "index": 38, "name": "2.0 kopyalanmış DLL ve veri kökü sözleşmesi (CPU)"}
{"event": "complete", "index": 37, "exit": 0, "seconds": 142.088}
{"event": "start", "index": 39, "name": "2.0 Vulkan FFX cihaz bağlamı ve sürüm seçimi (CPU)"}
{"event": "complete", "index": 39, "exit": 0, "seconds": 3.68}
{"event": "start", "index": 40, "name": "2.3.8.1 Daniel GPU sıralaması ve kaynak ömrü (CPU)"}
{"event": "complete", "index": 40, "exit": 0, "seconds": 6.709}
{"event": "start", "index": 42, "name": "1.0 teslim, sürüm geçişi ve tarihsel sözleşmeler (CPU)"}
{"event": "complete", "index": 38, "exit": 0, "seconds": 42.501}
{"event": "start", "index": 43, "name": "1.02 kare sözleşmesi, kayıt, x86 süre sınırı, F5 ve tanılama"}
{"event": "complete", "index": 43, "exit": 0, "seconds": 39.689}
{"event": "start", "index": 45, "name": "1.04 rapor düzeltmeleri, AE replay, COM ve gönderim sınırları (CPU)"}
{"event": "complete", "index": 42, "exit": 1, "seconds": 87.953}
{"event": "start", "index": 47, "name": "1.1 mevcut kare üretimi HUD ve sağlayıcı hata yolları (CPU)"}
{"event": "complete", "index": 47, "exit": 0, "seconds": 11.757}
{"event": "start", "index": 48, "name": "1.1 HF4 CoreGuides alt aşama ve durum okuyucu sürekliliği (CPU)"}
{"event": "complete", "index": 48, "exit": 1, "seconds": 45.462}
{"event": "start", "index": 49, "name": "HF7 süreç başına Daniel ayar dosyaları (CPU)"}
{"event": "complete", "index": 49, "exit": 0, "seconds": 6.757}
{"event": "start", "index": 50, "name": "HF7 Daniel hazırlık aşamaları (CPU)"}
{"event": "complete", "index": 50, "exit": 0, "seconds": 13.973}
{"event": "start", "index": 51, "name": "HF7 Present kilit sahipliği (CPU)"}
{"event": "complete", "index": 51, "exit": 0, "seconds": 13.074}
{"event": "start", "index": 52, "name": "HF7 hazırlık ve doktor raporları (CPU)"}
{"event": "complete", "index": 45, "exit": 0, "seconds": 137.279}
{"event": "start", "index": 53, "name": "HF7 tam paket kimliği ve kurulum kanıtı yardımcıları (CPU)"}
{"event": "complete", "index": 53, "exit": 0, "seconds": 0.369}
{"event": "complete", "index": 52, "exit": 0, "seconds": 7.506}
{"event": "start", "index": 36, "name": "2.3.6 F5 Trust shader karşılaştırması (yazılımsal Vulkan)"}
{"event": "complete", "index": 36, "exit": 0, "seconds": 13.845}
{"event": "start", "index": 41, "name": "2.3.8.1 canlı NR geçişi, hazırlık ve görüntü boyutu (CPU ve yazılımsal Vulkan)"}
{"event": "complete", "index": 41, "exit": 1, "seconds": 55.701}
{"passed": false, "passed_groups": 49, "failed_groups": 4, "source_unchanged": true, "seconds": 1323.493}
```

## Tam CPU GREEN (53/53) — ilk ve son 40 satır

```text
{"event": "start", "index": 46, "name": "1.1 Mochi ayar geçişi, tek sahip, GPU tamamlanması ve model uyumu (CPU)"}
{"event": "start", "index": 44, "name": "1.03 yaşam döngüsü, sahiplik, gerçek kayıt sınırları ve hata enjeksiyonu (CPU)"}
{"event": "complete", "index": 44, "exit": 0, "seconds": 209.447}
{"event": "start", "index": 5, "name": "Sunum sahipliği ve bloklamama regresyonları (CPU)"}
{"event": "complete", "index": 5, "exit": 0, "seconds": 134.346}
{"event": "start", "index": 24, "name": "2.0 kaynak ve paket sözleşmesi"}
{"event": "complete", "index": 46, "exit": 0, "seconds": 399.398}
{"event": "start", "index": 9, "name": "Daniel ayar, iç kilit ve kaynak bırakma regresyonları (CPU)"}
{"event": "complete", "index": 24, "exit": 0, "seconds": 147.79}
{"event": "start", "index": 8, "name": "Daniel sürüm ve başlangıç uyumluluğu (CPU)"}
{"event": "complete", "index": 9, "exit": 0, "seconds": 117.5}
{"event": "start", "index": 1, "name": "C++ birim testleri"}
{"event": "complete", "index": 1, "exit": 0, "seconds": 13.31}
{"event": "start", "index": 2, "name": "Alpha11 FG sahipliği ve Vulkan görüntü listesi regresyonları (CPU)"}
{"event": "complete", "index": 2, "exit": 0, "seconds": 11.938}
{"event": "start", "index": 3, "name": "Python testleri"}
{"event": "complete", "index": 3, "exit": 0, "seconds": 16.475}
{"event": "start", "index": 4, "name": "Kamera, D3D12 kaynak durumu ve kare zamanlama regresyonları"}
{"event": "complete", "index": 8, "exit": 0, "seconds": 117.662}
{"event": "start", "index": 6, "name": "Mevcut wrapper ve ANR uyumluluk kontrolleri (CPU)"}
{"event": "complete", "index": 4, "exit": 0, "seconds": 51.037}
{"event": "start", "index": 7, "name": "F5 hareket, geçmiş ve gömülü shader regresyonları (CPU)"}
{"event": "complete", "index": 6, "exit": 0, "seconds": 46.116}
{"event": "start", "index": 10, "name": "2.0 bloklamama ve NGX kapanış regresyonları (CPU)"}
{"event": "complete", "index": 7, "exit": 0, "seconds": 81.611}
{"event": "start", "index": 11, "name": "2.1 Present ve kaynak çıkarma regresyonları (CPU)"}
{"event": "complete", "index": 11, "exit": 0, "seconds": 10.782}
{"event": "start", "index": 12, "name": "FPS incelemesi hareket geçerliliği ve sunum bildirimleri (CPU)"}
{"event": "complete", "index": 10, "exit": 0, "seconds": 59.879}
{"event": "start", "index": 13, "name": "2.2 NR oturumu ve kuyruk sahipliği (CPU)"}
{"event": "complete", "index": 12, "exit": 0, "seconds": 23.565}
{"event": "start", "index": 14, "name": "2.2 XeSS gerçek girdiler ve yaşam döngüsü (CPU)"}
{"event": "complete", "index": 14, "exit": 0, "seconds": 16.665}
{"event": "start", "index": 15, "name": "2.2 Türkçe Durum sekmesi ve gözlem sahipliği (CPU)"}
{"event": "complete", "index": 15, "exit": 0, "seconds": 8.858}
{"event": "start", "index": 16, "name": "2.2 kare kimliği, SDK durumu ve beklemeyen menü (CPU)"}
{"event": "complete", "index": 16, "exit": 0, "seconds": 42.787}
{"event": "start", "index": 17, "name": "2.2 OpenGL çocuk sunumu kaynak ömrü (CPU)"}
{"event": "complete", "index": 13, "exit": 0, "seconds": 94.602}
{"event": "start", "index": 18, "name": "2.2 Vulkan çocuk sunumu ve ortak kaynak ömrü (CPU)"}
[ara çıktı atlandı]
{"event": "start", "index": 33, "name": "2.3.6 Daniel NR, F5 ve paket sözleşmesi (CPU)"}
{"event": "complete", "index": 32, "exit": 0, "seconds": 8.997}
{"event": "start", "index": 34, "name": "2.3.7 eski oyun FSR, DXVK ve tam paket regresyonları (CPU)"}
{"event": "complete", "index": 34, "exit": 0, "seconds": 24.72}
{"event": "start", "index": 35, "name": "2.3.8 Daniel Fast Passes ve yükseltme sözleşmesi (CPU)"}
{"event": "complete", "index": 35, "exit": 0, "seconds": 20.143}
{"event": "start", "index": 37, "name": "2.0 resmi kaynak uyarlamaları (CPU)"}
{"event": "complete", "index": 33, "exit": 0, "seconds": 151.441}
{"event": "start", "index": 38, "name": "2.0 kopyalanmış DLL ve veri kökü sözleşmesi (CPU)"}
{"event": "complete", "index": 37, "exit": 0, "seconds": 124.995}
{"event": "start", "index": 39, "name": "2.0 Vulkan FFX cihaz bağlamı ve sürüm seçimi (CPU)"}
{"event": "complete", "index": 39, "exit": 0, "seconds": 3.977}
{"event": "start", "index": 40, "name": "2.3.8.1 Daniel GPU sıralaması ve kaynak ömrü (CPU)"}
{"event": "complete", "index": 40, "exit": 0, "seconds": 5.781}
{"event": "start", "index": 42, "name": "1.0 teslim, sürüm geçişi ve tarihsel sözleşmeler (CPU)"}
{"event": "complete", "index": 38, "exit": 0, "seconds": 36.242}
{"event": "start", "index": 43, "name": "1.02 kare sözleşmesi, kayıt, x86 süre sınırı, F5 ve tanılama"}
{"event": "complete", "index": 43, "exit": 0, "seconds": 34.115}
{"event": "start", "index": 45, "name": "1.04 rapor düzeltmeleri, AE replay, COM ve gönderim sınırları (CPU)"}
{"event": "complete", "index": 42, "exit": 0, "seconds": 72.944}
{"event": "start", "index": 47, "name": "1.1 mevcut kare üretimi HUD ve sağlayıcı hata yolları (CPU)"}
{"event": "complete", "index": 47, "exit": 0, "seconds": 12.434}
{"event": "start", "index": 48, "name": "1.1 HF4 CoreGuides alt aşama ve durum okuyucu sürekliliği (CPU)"}
{"event": "complete", "index": 48, "exit": 0, "seconds": 53.05}
{"event": "start", "index": 49, "name": "HF7 süreç başına Daniel ayar dosyaları (CPU)"}
{"event": "complete", "index": 49, "exit": 0, "seconds": 11.374}
{"event": "start", "index": 50, "name": "HF7 Daniel hazırlık aşamaları (CPU)"}
{"event": "complete", "index": 50, "exit": 0, "seconds": 14.651}
{"event": "start", "index": 51, "name": "HF7 Present kilit sahipliği (CPU)"}
{"event": "complete", "index": 51, "exit": 0, "seconds": 17.754}
{"event": "start", "index": 52, "name": "HF7 hazırlık ve doktor raporları (CPU)"}
{"event": "complete", "index": 45, "exit": 0, "seconds": 145.241}
{"event": "start", "index": 53, "name": "HF7 tam paket kimliği ve kurulum kanıtı yardımcıları (CPU)"}
{"event": "complete", "index": 53, "exit": 0, "seconds": 0.266}
{"event": "complete", "index": 52, "exit": 0, "seconds": 5.84}
{"event": "start", "index": 36, "name": "2.3.6 F5 Trust shader karşılaştırması (yazılımsal Vulkan)"}
{"event": "complete", "index": 36, "exit": 0, "seconds": 9.948}
{"event": "start", "index": 41, "name": "2.3.8.1 canlı NR geçişi, hazırlık ve görüntü boyutu (CPU ve yazılımsal Vulkan)"}
{"event": "complete", "index": 41, "exit": 0, "seconds": 72.553}
{"passed": true, "passed_groups": 53, "failed_groups": 0, "source_unchanged": true, "seconds": 1369.911}
```
