# FPS 1.6.3 Runtime Evidence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** ANR'nin SDK sunum hızını her gerçek Present grubundan doğru hesaplamak ve F5 invalid nedenini görünür kılmak.

**Architecture:** Mevcut sahip Present gözlemcisi ve önbellek korunur; sorgu her Present'te, toplu oran yayını 200 ms'de yapılır. F5 shader aynı dispatch/readback içinde ayrı hata sayaçları üretir; tanı eklemesi güven kapısını veya kopyalama davranışını değiştirmez. Ayrı SmoothRegion düzeltmesi, hatalı ağırlıklı ortalamanın büyüttüğü hareketi kaynağında düzeltir.

**Tech Stack:** C++20, D3D12/Streamline, HLSL, Python CPU replay, Clang/LLD Windows cross-build.

**Spec:** `docs/superpowers/specs/2026-11-15-fps163-runtime-evidence.md`

## Global Constraints

- Ürün sürümü tek kaynaktan 1.6.3 olur; x86/x64 taşıma ve ANR B18 dosyaları aynı kalır.
- SDK sorgusu render sahibinde kalır. UI, trace ve log ikinci GetState çağırmaz.
- Mevcut F5 reset/güven eşikleri kanıtlanmış ayrı producer kusuru olmadan değişmez.
- Windows DLL derlemesi gerçek oyun/GPU FPS testi sayılmaz.

## Review Focus

- API/status hatasından dönen sayaç backlog'u yeni pencerede sahte FPS üretmemeli (Task 1).
- Aynı anda Reset ve gözlem çakışması eski epoch sonucunu yayınlamamalı (Task 1).
- Sorgu atlanması veya eşzamanlı gözlem son-grup sözleşmesinde kayıp adedi gizlememeli (Task 1).
- Kısmi shader gruplarında ve örtüşen hata sınıflarında invalid toplamı çift sayılmamalı (Task 2).
- Yeni tanı sayaçları sağlam hareket alanını ve reset kararlarını değiştirmemeli (Task 2).

### Task 1: Present gruplarından ANR FPS

**Files:** `OptiScaler/framegen/dlssg/PresentedRate.h`, `DLSSG_Common.cpp`, `DLSSG_Common.h`; `OptiScaler/menu/menu_common.cpp`; `OptiScaler/framegen/nvngx/Nvngx_DllProxy.cpp`; `tests/test_dlssg_output_rate.py`, `tests/frame_drop_trace.cpp`, `tests/bridge_trace_162.cpp.in`.

**Interfaces:** Mevcut çağrılar korunur; `Observe(double now, Query query, Observation* receipt=nullptr)` isteğe bağlı değişmez sonuç kopyası verir. `Sample(double now)` ve `Fps(double now)` sürer. UI önbelleği okur; log, mutex altında ayrılmış aynı observation receipt bilgisini kullanır.

- [x] Snapshot semantiğini kullanan failing replay yaz: 100 kaynak Present/s, her çağrıda 2 → 200 SDK kare/s; 1/2 dönüşümlü → 150; 1 → 100. Mevcut kodun 10/5 FPS ürettiğini izle.
- [x] İlk örnek, 500 ms stale, failed Present/status/API, zero/overflow, saat gerilemesi, in-flight Reset ve concurrent observation testlerini ekle.
- [x] 200 ms query throttle'ı yayın penceresine taşı; her geçerli Present'in sayacını biriktir, hatada epoch/baseline sıfırla ve API retry hızını sınırla.
- [x] Aynı observation'dan en fazla iki saniyede bir tanı logu; oyun ve SDK sunum alanları ayrı satır; NGX parametresinin yanıltıcı log adını düzelt.
- [x] `python3 tests/test_dlssg_output_rate.py` ve trace/bridge/telemetry testlerini çalıştır. Expected: tüm davranış testleri PASS, gerçek SDK sorguları sadece owner hook'ta.
- [x] Kaynak ve testleri birlikte commit et; RED/GREEN kayıtlarını ledger'a yaz.

### Task 2: F5 invalid alt nedenleri

**Files:** `OptiScaler/dlssnr/amd/F5GuideCopy.h`, `LegacyGuideSafety.h`; `OptiScaler/with_dx12/dx11_with_dx12_sc.cpp`; `OptiScaler/menu/LegacyGuideSafetyMenu.h`; `tests/f5_guide_shader_fixture.cpp.in`, `tests/test_f5_guide_safety.py`, ilgili UI/readback fixtures.

**Interfaces:** Counters ilk altı uint anlamını korur; devamına dört uint eklenir: hedef hareket, raw hareket, confidence, mask invalid adetleri. Buffer boyutu tüm gerçek üretici/tüketicilerde sizeof(Counters) kullanır.

- [x] Ayrı motion/raw/confidence/mask ve örtüşen-invalid testlerini yaz; eski shaderın alt nedenleri raporlamadığını doğrula.
- [x] Aynı workgroup reduction'a sınıf bitlerini ekle; temiz grupta ek global atomic yapma. Hareket kopyası ve mevcut invalid birleşimi aynı kalır.
- [x] Yeni alanları fence-proven readback, log ve UI'da göster; 'invalid vektör' genellemesini düzelt.
- [x] `python3 tests/test_f5_guide_safety.py --out <fresh-dir>` çalıştır. Expected: shader/policy/readback tüm PASS, golden motion ve gate kararları aynı.
- [x] Shader derlemesini yap; kaynak ve testleri commit et.

### Task 2a: F5 hareket büyümesini kaynağında düzeltme

**Files:** `OptiScaler/legacy_motion/motion/OpticalFlow_Hlsl.h`; `tests/test_smooth_region163.py`, `tests/smooth_region163_fixture.cpp.in`.

**Interfaces:** Gerçek `SmoothRegion`, `CameraFuse`, `Smooth` gövdeleri kullanılır. Yalnız coherent-moving ortalamasının payı değişir; tüm koordinatlar, eşikler ve güvenlik politikası korunur.

- [x] Sonlu RGBA16F ve RGBA8-derived luma girdisiyle gerçek Smooth son yazmasında 54.688 piksel çıktıyı yeniden üret. Expected: baseline 18 örnekte 6 FAIL.
- [x] Coherent dal için ayrı movingSum topla ve movingWeight'e böl; normal sum/total dalını koru.
- [x] `python3 tests/test_smooth_region163.py --out <fresh-dir>` çalıştır. Expected: 18/18 PASS, 1024 konveks sınır kontrolü; 12 değişmemesi gereken kontrol baseline ile aynı.
- [ ] HLSL derlemesi ve mevcut motion/temporal regression'ları çalıştır; shader arithmetic değişikliğini ayrı commit et.
- [x] Exact genişletilmiş HLSL ile 10 gerçek shader dispatch'ini yazılım Vulkan üzerinde baseline/current karşılaştır. Fiziksel FPS kanıtı olarak etiketleme.
- [x] Runtime Smooth dizisini Microsoft D3DCompile cs_5_0/O3 ile yeniden üret; eski gömülü baytların reddini doğrula. Dört include hash'i, compiler/bytecode kimliği ve diğer dizilerin değişmediği kaydedilir.
- [x] Cross-build ve paketleme, tekrar derlenen Smooth baytlarının teslim DLL'de bulunduğunu zorunlu doğrular; native proje de kaynak/bytecode manifestini kontrol eder.

### Task 3: Derleme, inceleme ve teslim

**Files:** sürüm tanımı, sürüm paketleme girdileri, changelog/kanıt raporu, gerekiyorsa yeni 1.6.3 paket tanımı.

**Interfaces:** Sabitlenmiş kaynak commit/tree → cross-build manifest → ana paket manifest ve SHA-256.

- [x] 1.6.3 sürümünü ortak tanıma işle, ilgili release gate'lerini uyumlu güncelle.
- [ ] Projenin uygun tam regresyon komutunu ve zorunlu derleme/shader/paket bütünlüğü kapılarını çalıştır; başarısız/uygulanamaz testleri açık kaydet.
- [ ] Tüm branch için yeni bağlamlı bağımsız inceleme yaptır; önemli bulguları RED/GREEN ile düzelt.
- [ ] Ana paket, kaynak ve test kanıtlarını oluştur; kimlikleri ve arşivleri doğrula. Kullanıcının önceki çalışan seçenekleri korunur.
- [ ] Sonucu özel Notion/GitHub proje belleğine kanıt/ölçüm sınırıyla kaydet; kalıcı, doğrulanmış indirme linklerini ver.

## Execution decision

Kullanıcının önceki tüm uygulama/test/paket işleri için açık yetkisi doğrultusunda
root uygulamayı yürütür; uzman ajanlar kanıt toplama ve bağımsız incelemeye yardım
eder. Yeni fiziksel FPS sonucu olmadığı sürece sürüm 'iki FG tamamen düzeldi'
diye sunulmaz.

Kaynak dondurulduktan sonraki derleme, tam regresyon, paket ve teslim adımlarının tamamlanma kanıtları teslimin süreç günlüğünde tutulur; bu planı güncellemek için doğrulanmış kaynak kimliği sonradan değiştirilmez.
