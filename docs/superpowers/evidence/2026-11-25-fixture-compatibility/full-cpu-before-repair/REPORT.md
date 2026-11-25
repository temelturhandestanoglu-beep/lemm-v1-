# Frozen 2.3.8.2 CPU workflow audit

Source: `5d8ff6536853d50e0c98cc30ca799e74e1b45197`

All 41 canonical workflow groups ran: 30 PASS, 11 FAIL, 739.927 seconds; overall exit 1.

The source remained unchanged. This failed run is evidence, not a passing release gate. No source edits or downloads were performed by this invocation. Windows, physical GPU and game execution were not performed.

## Source identity

Before/after source snapshot digest: `909d926598312833d4d6e2a0c22d1c1555c0b010313eb77129527057121c4a08`

Workflow SHA-256: `5c98dc2c7a83b6cb1ee7a432f37b78d425afe28f12e53b204928193d9d9b24a1`

## All groups

| Group | Exit | Result | Name |
|---|---:|---|---|
| 01 | 0 | PASS | C++ birim testleri |
| 02 | 0 | PASS | Alpha11 FG sahipliği ve Vulkan görüntü listesi regresyonları (CPU) |
| 03 | 0 | PASS | Python testleri |
| 04 | 0 | PASS | Kamera, D3D12 kaynak durumu ve kare zamanlama regresyonları |
| 05 | 1 | FAIL | Sunum sahipliği ve bloklamama regresyonları (CPU) |
| 06 | 1 | FAIL | Mevcut wrapper ve ANR uyumluluk kontrolleri (CPU) |
| 07 | 0 | PASS | F5 hareket, geçmiş ve gömülü shader regresyonları (CPU) |
| 08 | 0 | PASS | Daniel sürüm ve başlangıç uyumluluğu (CPU) |
| 09 | 0 | PASS | Daniel ayar, iç kilit ve kaynak bırakma regresyonları (CPU) |
| 10 | 1 | FAIL | 2.0 bloklamama ve NGX kapanış regresyonları (CPU) |
| 11 | 0 | PASS | 2.1 Present ve kaynak çıkarma regresyonları (CPU) |
| 12 | 0 | PASS | FPS incelemesi hareket geçerliliği ve sunum bildirimleri (CPU) |
| 13 | 0 | PASS | 2.2 NR oturumu ve kuyruk sahipliği (CPU) |
| 14 | 0 | PASS | 2.2 XeSS gerçek girdiler ve yaşam döngüsü (CPU) |
| 15 | 0 | PASS | 2.2 Türkçe Durum sekmesi ve gözlem sahipliği (CPU) |
| 16 | 0 | PASS | 2.2 kare kimliği, SDK durumu ve beklemeyen menü (CPU) |
| 17 | 0 | PASS | 2.2 OpenGL çocuk sunumu kaynak ömrü (CPU) |
| 18 | 0 | PASS | 2.2 Vulkan çocuk sunumu ve ortak kaynak ömrü (CPU) |
| 19 | 1 | FAIL | 2.2 yerel ANR Vulkan ayar reddi ve sunum kabulü (CPU) |
| 20 | 0 | PASS | 2.2 XeLL başarısız kapanış sahipliği ve yeniden deneme (CPU) |
| 21 | 1 | FAIL | 2.2 derinlik tüketicisi ve örnekleme performansı (CPU) |
| 22 | 0 | PASS | 2.2 Daniel boşta kapanış çağrıları (CPU) |
| 23 | 0 | PASS | 2.2 FSR özel zamanlama kapatma ve yeniden deneme (CPU) |
| 24 | 1 | FAIL | 2.0 kaynak ve paket sözleşmesi |
| 25 | 0 | PASS | 2.3 native derinlik kayıt ve metadata sınırları (CPU) |
| 26 | 0 | PASS | 2.3 aynı çözünürlükte F5, exposure ve OOM toparlanması (CPU) |
| 27 | 0 | PASS | 2.3 kuyruk, sunum ve upstream hata yolları (CPU) |
| 28 | 0 | PASS | 2.1 kurtarma sürümü kaynak ve paket sözleşmesi |
| 29 | 1 | FAIL | 2.2 kaynak ve paket sözleşmesi |
| 30 | 1 | FAIL | 2.3 kaynak ve paket sözleşmesi |
| 31 | 1 | FAIL | 2.3.1 kaynak ve paket sözleşmesi |
| 32 | 0 | PASS | 2.3.1 yarım Vulkan kaynak kurulumunda temizlik (CPU) |
| 33 | 0 | PASS | 2.3.6 Daniel NR, F5 ve paket sözleşmesi (CPU) |
| 34 | 0 | PASS | 2.3.7 eski oyun FSR, DXVK ve tam paket regresyonları (CPU) |
| 35 | 0 | PASS | 2.3.8 Daniel Fast Passes ve yükseltme sözleşmesi (CPU) |
| 36 | 1 | FAIL | 2.3.6 F5 Trust shader karşılaştırması (yazılımsal Vulkan) |
| 37 | 0 | PASS | 2.0 resmi kaynak uyarlamaları (CPU) |
| 38 | 0 | PASS | 2.0 kopyalanmış DLL ve veri kökü sözleşmesi (CPU) |
| 39 | 0 | PASS | 2.0 Vulkan FFX cihaz bağlamı ve sürüm seçimi (CPU) |
| 40 | 0 | PASS | 2.3.8.1 Daniel GPU sıralaması ve kaynak ömrü (CPU) |
| 41 | 1 | FAIL | 2.3.8.1 canlı NR geçişi, hazırlık ve görüntü boyutu (CPU ve yazılımsal Vulkan) |

## Every failure

- **05 — fixture:** test_daniel_present_failure.py: generated DiagnosticLog uses diagnosticEvents without its declaration. Evidence: `cpu/05.log`.
- **06 — fixture:** swapchain_interfaces_140.py: old LocalPresent extraction regex no longer matches ForwardNative refactor. Evidence: `cpu/06.log`.
- **10 — fixture:** test_ngx_retirement_s12_provider.py: generated DiagnosticLog uses diagnosticEvents without its declaration. Evidence: `cpu/10.log`.
- **19 — fixture:** test_native_vk_admission23.py: generated DiagnosticLog uses diagnosticEvents without its declaration. Evidence: `cpu/19.log`.
- **21 — fixture:** test_depth_perf24.py: native scaffold lacks activeFgNvngx/activeFgNvngxCustom and FGNvngxReplacement; no-op logging leaves providerName unused under -Werror. Evidence: `cpu/21.log`.
- **24 — launch-environment:** Canonical build-product.sh exports portable PowerShell in PATH. I omitted that export from this direct CPU invocation; verified pwsh was already available. Not a product regression. Evidence: `cpu/24.log`.
- **29 — fixture:** test_release_source22.py: historical synthetic baseline/replacement derive current nine-export definition, producing 8->9 instead of required pinned 7->8. Five errors. Evidence: `cpu/29.log`.
- **30 — fixture:** test_release_source23.py: same current-definition drift into historical 7->8 fixture. Six errors. Evidence: `cpu/30.log`.
- **31 — fixture:** test_release_source231.py: same current-definition drift into historical 7->8 fixture. Six errors. Evidence: `cpu/31.log`.
- **36 — launch-environment:** LEMMYLEVNI_DXC explicitly selected a missing expected path to prevent unauthorized download. Actual F5 Trust Vulkan comparison did not execute; root has since provisioned verified DXC for a subsequent run. Evidence: `cpu/36.log`.
- **41 — launch-environment:** No installed/configured software Vulkan ICD in this process environment. Prior CPU live-switch, adapter, Prepare, host-demand and geometry cases passed. Actual NR timing shader comparison did not execute; root has since provisioned lavapipe for a subsequent run. Evidence: `cpu/41.log`.

Eight groups failed at test-fixture scaffolding or synthetic-input drift. Three groups failed because of this invocation’s environment. Group 24 was my omitted PATH setup; PowerShell was already available. Groups 36/41 reflect intentionally unchanged tool selection during this frozen run, not a permanent inability to provision those tools. The parent subsequently supplied verified DXC and software Vulkan for a fresh run after fixture repair.

A group uses set -e, so tests after its first failure did not execute. All 41 top-level groups were attempted; passing early subtests do not make their failed group pass.

## Artifact SHA-256

| File | SHA-256 |
|---|---|
| environment.json | `1469f407f6eb05a32aaf0742d79c4b0e89eed022077851ddbd92e775377d8cbe` |
| console.log | `956e7137f7eb7cc18934520630cf86846dd02380ddb9c8be94e45863953d6a18` |
| cpu/results.json | `c8881f62350cadfc6de41493c62c800446d6b96514777680c80266dba672c77a` |
| cpu/source-manifest.json | `01073a7f3514c3e93e0c3db5a2ac4803474ac94f933b0cbc24e1f1310d39093b` |

Every recorded script and log hash in results.json was recomputed and verified. The raw source-manifest.json file hash differs from its canonical snapshot digest by design; both are recorded above.
