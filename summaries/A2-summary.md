# A2 — XeFG başarısız kurulumundan sonra native swapchain

**Sonuç: hedef test 18/18; son tam CPU koşusu 53/53 geçti.** Tam koşuda başarısız veya atlanan grup yok; denetleyici çıkışı 0. Sonuç doğrudan [a2-accepted-cpu/results.json](sandbox:/workspace/scratch/d239fefbcaff/work116/a2-accepted-cpu/results.json) üzerinden alındı.

**İlk deneme: iş emri çapası hatalı, durduruldu.** CoreWindow FG çapası kaynakta yoktu. Bu durdurulan iş emri denemesi bir üretim adayı sayılmadı. Düzeltilmiş talimat için tek gerçek üretim adayı a81a2b4b'dir; sonraki 0055e414 yalnız dört fixture dosyasını değiştirir.

## Kaynak kimliği

| Kayıt | Değer |
|---|---|
| Gerçek 1.1.5 RED kaynağı | b885f390ef6a8266ad364555c2e809855eb46ef7 |
| A2 tek üretim adayı | a81a2b4b59c570833fc1754637536eb4a8600435 |
| Üretim adayı ağacı | e0aea546182171f5962f6aaf239f549794af0872 |
| Son fixture commit'i / tam CPU HEAD | 0055e414d08fb8a69772792750336d5297c8f856 |
| Tam CPU kaynak ağacı | 250352ea070d839154833c026cb0f7a29ece3ad1 |
| Kaynak dizini | /workspace/lemmylevni-src |
| Tam koşu başlangıcı | 2026-12-01T12:27:30.337345+00:00 |
| Tam koşu bitişi | 2026-12-01T12:56:11.329161+00:00 |
| Süre | 1720.992 saniye |
| İşçi sayısı | 2; 36 ve 41 numaralı gruplar sırayla tek başına |

Koşu sonunda HEAD ve ağaç beklenen değerlerle eşleşti, Git çalışma ağacı temizdi. Tam önce/sonra kaynak manifestleri gerçek JSON nesneleri olarak karşılaştırıldı ve eşit bulundu. Runner'ın source_unchanged, source_clean_before ve source_clean_after değerleri true. OptiScaler üretim ağacının a81a2b4b ile 0055e414 arasında değişmediği ayrıca doğrulandı. Küçük kontrol kaydı: [source-check.json](sandbox:/workspace/scratch/d239fefbcaff/work116/a2-accepted-cpu/source-check.json).

## Düzeltilen davranış

Legacy CreateSwapChain ve HWND CreateSwapChainForHwnd yollarında Init veya GetSwapChainPtr başarısız olduğunda, iç swapchain'i tutabilen kısmi XeFG SDK bağlamı native fallback'ten önce bırakılır. Yayınlanan dört swapchain işaretçisinin yalnız bu başarısız denemede değişenleri temizlenir. Oturumda bir fallback logu, bir ertelenmiş bildirim ve FG kurulamadı durum eki yayımlanır.

Bağlam yok etme başarısız olduğunda hata ve sahiplik korunur; native fallback'in kendi HRESULT değeri korunur. CoreWindow yolu değişmedi. Mevcut A8 üretim değişikliği 0433461e olarak kaldı.

## Hedef RED / GREEN kanıtı

| Koşu | Geçen | Başarısız | Gözlem |
|---|---:|---:|---|
| Gerçek 1.1.5, baseline-03 | 2/16 | 14 | Derleme başarılı; Init/GetSwapChainPtr sonrası legacy ve HWND native fallback yollarında 0x80070005 yeniden üretildi. |
| A2 üretim adayı | 18/18 | 0 | 16 davranış senaryosu ve iki başarılı yolun ham bayt eşitliği geçti. |
| Mevcut XeFG recovery betiği | 52/52 komut | 0 | Kayıtlı tüm komut çıkışları 0. |
| Fixture uyumu sonrası A8 hedefi | 134/134 | 0 | assertion veya senaryo kaldırılmadı. |
| Fixture uyumu sonrası durum satırı | 20/20 | 0 | source_unchanged=true. |
| Fixture uyumu sonrası overlay | 11/11 | 0 | Tüm kayıtlı exit_code değerleri 0. |

Hedef derlemelerde kayıtlı bayraklar C++20, ASan ve UBSan'dır. baseline-03 ve GREEN compile_command kayıtları gerçek fixture.cpp/out yollarını içerir. GREEN result.ref değeri null'dır; hedef koşu çalışma ağacını test etmiştir. Tam CPU koşusu temiz ve sabit 0055e414 commit'i üzerinde tamamlanmıştır.

Init/GetSwapChainPtr senaryolarında RED çıktısı hr=0x80070005, destroy=0, stale=4 iken adayda hr=0x0, destroy=1, stale=0 görülür. Kasıtlı destroy-failed senaryosunda 0x80070005'in ve native fallback hata senaryosunda 0x8007000e'nin korunması beklenen davranıştır; bunlar GREEN'de geçen hata senaryolarıdır.

legacy-success ve hwnd-success için baseline ve aday ham logları ayrı ayrı 171 bayttır; iki çift de doğrudan bayt karşılaştırmasında eşittir. Bu sonuçlar yalnız hash eşitliğine dayanmaz.

| Ham başarı izi | Baseline | Aday | Sonuç |
|---|---|---|---|
| legacy-success | [171 bayt](sandbox:/workspace/scratch/d239fefbcaff/work116/a2-draft/baseline-03/legacy-success.log) | [171 bayt](sandbox:/workspace/scratch/d239fefbcaff/work116/a2-green-01/legacy-success.log) | Birebir eşit |
| hwnd-success | [171 bayt](sandbox:/workspace/scratch/d239fefbcaff/work116/a2-draft/baseline-03/hwnd-success.log) | [171 bayt](sandbox:/workspace/scratch/d239fefbcaff/work116/a2-green-01/hwnd-success.log) | Birebir eşit |

baseline-03'ün gerçek RED adları:

```text
legacy-init
legacy-ptr
legacy-destroy-failed
legacy-fallback-hresult
legacy-b2
legacy-selective-state
legacy-session
hwnd-init
hwnd-ptr
hwnd-destroy-failed
hwnd-fallback-hresult
hwnd-b2
hwnd-selective-state
hwnd-session
```

Adayın başarısız hedef adı listesi: boş. Hedef kısa kayıt: [target-results.json](sandbox:/workspace/scratch/d239fefbcaff/work116/a2-accepted-cpu/target-results.json). Orijinal kayıtlar: [RED results.json](sandbox:/workspace/scratch/d239fefbcaff/work116/a2-draft/baseline-03/results.json) ve [GREEN results.json](sandbox:/workspace/scratch/d239fefbcaff/work116/a2-green-01/results.json).

baseline-02'deki önceki fixture derleme tanısı korunmuştur; bu çalışma ürün RED koşusu olarak sayılmamıştır. Gerçek RED sayımı yalnız derlenip çalışmış baseline-03'e dayanır. Tanı: [baseline-02-compile-diagnosis.log](sandbox:/workspace/scratch/d239fefbcaff/work116/a2-accepted-cpu/baseline-02-compile-diagnosis.log).

## Tam CPU koşuları ve fixture sınırı

| Koşu | Kaynak | Geçen grup | Başarısız grup | Atlanan grup |
|---|---|---:|---:|---:|
| Önceki A2 tam koşu | a81a2b4b | 51/53 | 2 | 0 |
| Son A2 tam koşu | 0055e414 | 53/53 | 0 | 0 |

Önceki iki hata ürün assertion'ına ulaşmadan fixture derlemesinde oluştu:

- Grup 6, Mevcut wrapper ve ANR uyumluluk kontrolleri: başarılı sahiplik yolunu çıkaran preserve_reuse aralığı, eklenen A2 hata dalını da yakalıyordu; dalın önceki yerel değişkenleri fixture kapsamına ait değildi. Çıkarma tam if(scResult) bloğuyla sınırlandı. Sahiplik vakaları ve assertion'ları korundu.
- Grup 26, 2.3 aynı çözünürlükte F5, exposure ve OOM toparlanması: gerçek FPS gövdesindeki yeni XeFgFallback116 arayüzünün başlığı fixture'a taşınmıyordu. İlgili gerçek başlık koşullu eklendi. Tarihsel --source-ref kaynağında arayüz kullanılmıyorsa yeni başlık zorunlu tutulmaz; seçili Git kaynağının bağımlılık yakalaması korunur.

Aynı koşullu başlık uyumu bağımsız status/overlay hedef testlerine de uygulandı. Bu iki hedef sonuç ayrı kontrol olarak raporlandı; 53 kanonik workflow grubunun içine eklenmediler. Fixture farkı dört dosyada 14 ekleme ve 2 silmedir; assertion/senaryo silinmedi veya zayıflatılmadı. İlk tekil uyum tekrarlarında canonical ASAN/LSAN ortamı yüklenmediği için görülen ptrace/LSan çıkış hatası ürün assertion hatası olarak sayılmadı; canonical ortamla tekrarlar geçti.

Son tam koşu gerçek 53 workflow grubunun tamamını çalıştırdı. Her grubun değişmemiş komutu 01.sh–53.sh dosyalarında, çıkış ve grup adı NN.result.json kayıtlarında bulunur. Son başarısız grup adları listesi boş. Önceki koşu kaydı: [a2-final-cpu/results.json](sandbox:/workspace/scratch/d239fefbcaff/work116/a2-final-cpu/results.json).

## Değişen dosyalar

A2 üretim adayı a81a2b4b — toplam sekiz dosya:

| Dosya | Amaç |
|---|---|
| OptiScaler/diagnostics/XeFgFallback116.h | Deneme hatası, oturum başarısızlık durumu ve tek bildirim işareti. |
| OptiScaler/framegen/xefg/XeFG_Dx12.cpp | Legacy/HWND Init ve GetSwapChainPtr hata yollarında kısmi SDK bağlamını bırakma. |
| OptiScaler/hooks/FG_Hooks.cpp | Dört yayınlanmış swapchain işaretçisini seçici temizleme ve tek fallback uyarısı. |
| OptiScaler/menu/menu_common.cpp | Ertelenmiş uyarı ve oturum durum satırı. |
| tests/test_xefg_fallback116.py | Gerçek kaynak çıkarımı, 16 senaryo ve iki başarı izi karşılaştırması. |
| tests/xefg_fallback116.cpp.in | CPU sahte SDK/factory sınırı ve davranış kontrolleri. |
| tests/test_xefg_lifecycle_failures.py | Yeni gerçek tanılama arayüzü için fixture uyumu. |
| tests/test_xefg_recovery_1472.py | Yeni gerçek tanılama arayüzü için fixture uyumu. |

Fixture commit'i 0055e414 — üretim dosyası değişmedi:

| Dosya | Amaç |
|---|---|
| tests/swapchain_hooks_140.py | Yalnız gerçek başarılı if(scResult) bloğunu süslü parantez dengesiyle çıkarır. |
| tests/test_nr_oom_recovery25.py | Çıkarılan FPS gövdesi gerektiriyorsa seçili kaynağın gerçek XeFgFallback116.h başlığını ekler. |
| tests/test_overlay_1471.py | Çıkarılan overlay gövdesi gerektiriyorsa gerçek tanılama başlığını ekler. |
| tests/test_status_line114.py | Çıkarılan overlay gövdesi gerektiriyorsa gerçek tanılama başlığını ekler. |

## Komutlar

RED ve GREEN aşağıda kayıtlı result ref/out/compile_command değerleriyle örtüşen **yeniden üretim komut biçimleri** olarak verilir. Özgün shell argv için ayrı makbuz yoktur. Çıktı dizinleri mevcut olduğundan tekrar çalıştırmada yeni --out dizini seçilmelidir.

Çalışma dizini /workspace/lemmylevni-src; destek ortamı /workspace/lemmylevni-tools/build-env.sh. Canonical test ortamı ASAN_OPTIONS=detect_leaks=0 ve LSAN_OPTIONS=detect_leaks=0 kullanır.

```bash
python3 -B /workspace/scratch/d239fefbcaff/work116/a2-draft/test_xefg_fallback116.py --repo /workspace/lemmylevni-src --ref b885f390ef6a8266ad364555c2e809855eb46ef7 --out /workspace/scratch/d239fefbcaff/work116/a2-draft/baseline-03

python3 -B tests/test_xefg_fallback116.py --repo /workspace/lemmylevni-src --out /workspace/scratch/d239fefbcaff/work116/a2-green-01 --baseline-results /workspace/scratch/d239fefbcaff/work116/a2-draft/baseline-03/results.json
```

Gerçekte çalıştırılan son tam CPU komutu:

```bash
source /workspace/lemmylevni-tools/build-env.sh
python3 /workspace/scratch/d239fefbcaff/work116/a8-recovery/run_cpu_light.py --repo /workspace/lemmylevni-src --out /workspace/scratch/d239fefbcaff/work116/a2-accepted-cpu --workers 2 --revision 0055e414d08fb8a69772792750336d5297c8f856 > /workspace/scratch/d239fefbcaff/work116/a2-accepted-cpu-controller.log 2>&1
```

Sarmalayıcı, commit'li packaging/v116/run_cpu.py dosyasını içe aktarır. 53 gerçek komut, kaynak koruması, iki işçi ve bağımsız grup sırası korunur. Yalnız çıktı saklama davranışı hafifletilmiştir: geçici derleme ürünleri kaldırılır, logların ilk/son 40 satırı ve küçük sonuç kayıtları tutulur; arşivleme/sıkıştırma yapılmaz. Komut dosyası: [commands.txt](sandbox:/workspace/scratch/d239fefbcaff/work116/a2-accepted-cpu/commands.txt).

## Sınır ve saklanan kanıt

Windows çalıştırması, fiziksel GPU testi veya oyun açılışı yapılmadı. 36 ve 41 numaralı grupların yazılımsal Vulkan kontrolü fiziksel GPU/oyun kanıtı değildir.

Tam kaynak eşitliği kontrolünden sonra bu yeni koşunun başarılı iç içe geçici çıktıları ve iki büyük kaynak manifesti kaldırıldı; küçük kaynak kontrolü ve gerçek results.json korundu. Tarihsel depo kanıtlarına dokunulmadı. Hedef draft kaynakları, baseline-02 derleme tanısı ve gerçek başarı izi çiftleri korundu. Belirtilen hedef dizinlerinden 3 geçici ELF dosyası (7015880 bayt) kaldırıldı; kaynak/test draftları korundu.

Teslim kanıtı; bu özet, a2-accepted-cpu altındaki kısa komut/sonuç/log kayıtları, kısaltılmış denetleyici logu ve dört özgün başarı izi dosyasıdır. Transport yükleri, ara kaynak snapshotları ve draft kaynakları bu teslim boyutuna dahil değildir. Son ölçüm: 176 dosya, toplam 492301 bayt; en büyük dosya results.json, 77530 bayt. Her dosya 200.000 bayt ve toplam 2.000.000 bayt sınırının altında.

## Hedef RED: ilk/son 40 satır

```text
legacy init 1 FAIL one SDK destroy after failed init/getptr
FAIL no changed inner pointers at native fallback
FAIL window released before fallback
FAIL valid new fallback chain
FAIL partial context retired
RESULT hr=0x80070005 destroy=0 outer=1 stale=4
FAIL one session fallback log shared by both routes
FAIL original signed SDK error reaches fallback log
FAIL exact deferred warning once
FAIL real status caller shows failure
CHECKS_FAILURES 9
legacy ptr 1 FAIL one SDK destroy after failed init/getptr
FAIL no changed inner pointers at native fallback
FAIL window released before fallback
FAIL valid new fallback chain
FAIL partial context retired
RESULT hr=0x80070005 destroy=0 outer=1 stale=4
FAIL one session fallback log shared by both routes
FAIL original signed SDK error reaches fallback log
FAIL exact deferred warning once
FAIL real status caller shows failure
CHECKS_FAILURES 9
legacy destroy-failed 1 FAIL one SDK destroy after failed init/getptr
FAIL no changed inner pointers at native fallback
FAIL failed Destroy has its own diagnostic
RESULT hr=0x80070005 destroy=0 outer=1 stale=4
FAIL one session fallback log shared by both routes
FAIL original signed SDK error reaches fallback log
FAIL exact deferred warning once
FAIL real status caller shows failure
CHECKS_FAILURES 7
legacy fallback-hresult 1 FAIL one SDK destroy after failed init/getptr
FAIL no changed inner pointers at native fallback
FAIL failed Destroy has its own diagnostic
RESULT hr=0x8007000e destroy=0 outer=1 stale=4
FAIL one session fallback log shared by both routes
FAIL original signed SDK error reaches fallback log
FAIL exact deferred warning once
FAIL real status caller shows failure
CHECKS_FAILURES 7

[intermediate output omitted; first/last 40 lines retained]
FAIL original signed SDK error reaches fallback log
FAIL exact deferred warning once
FAIL real status caller shows failure
CHECKS_FAILURES 11
hwnd selective-state 1 FAIL one SDK destroy after failed init/getptr
FAIL no changed inner pointers at native fallback
FAIL window released before fallback
FAIL valid new fallback chain
FAIL partial context retired
RESULT hr=0x80070005 destroy=0 outer=1 stale=2
FAIL one session fallback log shared by both routes
FAIL original signed SDK error reaches fallback log
FAIL exact deferred warning once
FAIL real status caller shows failure
CHECKS_FAILURES 9
hwnd session 1 FAIL one SDK destroy after failed init/getptr
FAIL no changed inner pointers at native fallback
FAIL window released before fallback
FAIL valid new fallback chain
FAIL partial context retired
RESULT hr=0x80070005 destroy=0 outer=1 stale=4
FAIL subsequent independent native fallback succeeds
FAIL one session fallback log shared by both routes
FAIL original signed SDK error reaches fallback log
FAIL exact deferred warning once
FAIL real status caller shows failure
FAIL subsequent independent native fallback succeeds
FAIL failure after first UI frame does not notify again
FAIL session status remains after notification
CHECKS_FAILURES 13
hwnd success 0 create
attach
init
native-inner:4
wrap:1:2
getptr
SUCCESS_STATE 2 1 1 1 4
SUCCESS_UI Hareket: F5 | MFG uygun: evet | Geç kesme/sn: 0 | NR atlanan/sn: 0
CHECKS_FAILURES 0
COUNTS 2 14
```

## Hedef GREEN: ilk/son 40 satır

Girdi 49 satırdır; ilk/son 40 kümesi örtüştüğünden satırlar bir kez tutulmuştur.

```text
legacy init 0 RESULT hr=0x0 destroy=1 outer=1 stale=0
CHECKS_FAILURES 0
legacy ptr 0 RESULT hr=0x0 destroy=1 outer=1 stale=0
CHECKS_FAILURES 0
legacy destroy-failed 0 RESULT hr=0x80070005 destroy=1 outer=2 stale=0
CHECKS_FAILURES 0
legacy fallback-hresult 0 RESULT hr=0x8007000e destroy=1 outer=2 stale=0
CHECKS_FAILURES 0
legacy b2 0 RESULT hr=0x0 destroy=1 outer=2 stale=0
CHECKS_FAILURES 0
legacy selective-state 0 RESULT hr=0x0 destroy=1 outer=1 stale=0
CHECKS_FAILURES 0
legacy session 0 RESULT hr=0x0 destroy=1 outer=1 stale=0
CHECKS_FAILURES 0
legacy success 0 create
attach
init
native-inner:4
wrap:1:2
getptr
SUCCESS_STATE 2 1 1 1 4
SUCCESS_UI Hareket: F5 | MFG uygun: evet | Geç kesme/sn: 0 | NR atlanan/sn: 0
CHECKS_FAILURES 0
hwnd init 0 RESULT hr=0x0 destroy=1 outer=1 stale=0
CHECKS_FAILURES 0
hwnd ptr 0 RESULT hr=0x0 destroy=1 outer=1 stale=0
CHECKS_FAILURES 0
hwnd destroy-failed 0 RESULT hr=0x80070005 destroy=1 outer=2 stale=0
CHECKS_FAILURES 0
hwnd fallback-hresult 0 RESULT hr=0x8007000e destroy=1 outer=2 stale=0
CHECKS_FAILURES 0
hwnd b2 0 RESULT hr=0x0 destroy=1 outer=2 stale=0
CHECKS_FAILURES 0
hwnd selective-state 0 RESULT hr=0x0 destroy=1 outer=1 stale=0
CHECKS_FAILURES 0
hwnd session 0 RESULT hr=0x0 destroy=1 outer=1 stale=0
CHECKS_FAILURES 0
hwnd success 0 create
attach
init
native-inner:4
wrap:1:2
getptr
SUCCESS_STATE 2 1 1 1 4
SUCCESS_UI Hareket: F5 | MFG uygun: evet | Geç kesme/sn: 0 | NR atlanan/sn: 0
CHECKS_FAILURES 0
legacy-success-byte-equality PASS
hwnd-success-byte-equality PASS
COUNTS 18 0
```

## Son tam CPU: ilk/son 40 satır

```text
{"event": "start", "index": 46, "name": "1.1 Mochi ayar geçişi, tek sahip, GPU tamamlanması ve model uyumu (CPU)"}
{"event": "start", "index": 44, "name": "1.03 yaşam döngüsü, sahiplik, gerçek kayıt sınırları ve hata enjeksiyonu (CPU)"}
{"event": "complete", "index": 44, "exit": 0, "seconds": 306.364}
{"event": "start", "index": 5, "name": "Sunum sahipliği ve bloklamama regresyonları (CPU)"}
{"event": "complete", "index": 5, "exit": 0, "seconds": 194.608}
{"event": "start", "index": 24, "name": "2.0 kaynak ve paket sözleşmesi"}
{"event": "complete", "index": 46, "exit": 0, "seconds": 569.517}
{"event": "start", "index": 9, "name": "Daniel ayar, iç kilit ve kaynak bırakma regresyonları (CPU)"}
{"event": "complete", "index": 24, "exit": 0, "seconds": 163.62}
{"event": "start", "index": 8, "name": "Daniel sürüm ve başlangıç uyumluluğu (CPU)"}
{"event": "complete", "index": 9, "exit": 0, "seconds": 123.883}
{"event": "start", "index": 1, "name": "C++ birim testleri"}
{"event": "complete", "index": 1, "exit": 0, "seconds": 13.837}
{"event": "start", "index": 2, "name": "Alpha11 FG sahipliği ve Vulkan görüntü listesi regresyonları (CPU)"}
{"event": "complete", "index": 2, "exit": 0, "seconds": 18.509}
{"event": "start", "index": 3, "name": "Python testleri"}
{"event": "complete", "index": 3, "exit": 0, "seconds": 19.306}
{"event": "start", "index": 4, "name": "Kamera, D3D12 kaynak durumu ve kare zamanlama regresyonları"}
{"event": "complete", "index": 4, "exit": 0, "seconds": 59.129}
{"event": "start", "index": 6, "name": "Mevcut wrapper ve ANR uyumluluk kontrolleri (CPU)"}
{"event": "complete", "index": 8, "exit": 0, "seconds": 142.67}
{"event": "start", "index": 7, "name": "F5 hareket, geçmiş ve gömülü shader regresyonları (CPU)"}
{"event": "complete", "index": 6, "exit": 0, "seconds": 63.708}
{"event": "start", "index": 10, "name": "2.0 bloklamama ve NGX kapanış regresyonları (CPU)"}
{"event": "complete", "index": 7, "exit": 0, "seconds": 99.477}
{"event": "start", "index": 11, "name": "2.1 Present ve kaynak çıkarma regresyonları (CPU)"}
{"event": "complete", "index": 11, "exit": 0, "seconds": 12.627}
{"event": "start", "index": 12, "name": "FPS incelemesi hareket geçerliliği ve sunum bildirimleri (CPU)"}
{"event": "complete", "index": 10, "exit": 0, "seconds": 78.094}
{"event": "start", "index": 13, "name": "2.2 NR oturumu ve kuyruk sahipliği (CPU)"}
{"event": "complete", "index": 12, "exit": 0, "seconds": 30.986}
{"event": "start", "index": 14, "name": "2.2 XeSS gerçek girdiler ve yaşam döngüsü (CPU)"}
{"event": "complete", "index": 14, "exit": 0, "seconds": 26.643}
{"event": "start", "index": 15, "name": "2.2 Türkçe Durum sekmesi ve gözlem sahipliği (CPU)"}
{"event": "complete", "index": 15, "exit": 0, "seconds": 13.803}
{"event": "start", "index": 16, "name": "2.2 kare kimliği, SDK durumu ve beklemeyen menü (CPU)"}
{"event": "complete", "index": 16, "exit": 0, "seconds": 54.115}
{"event": "start", "index": 17, "name": "2.2 OpenGL çocuk sunumu kaynak ömrü (CPU)"}
{"event": "complete", "index": 13, "exit": 0, "seconds": 115.124}
{"event": "start", "index": 18, "name": "2.2 Vulkan çocuk sunumu ve ortak kaynak ömrü (CPU)"}

[intermediate output omitted; first/last 40 lines retained]
{"event": "start", "index": 33, "name": "2.3.6 Daniel NR, F5 ve paket sözleşmesi (CPU)"}
{"event": "complete", "index": 32, "exit": 0, "seconds": 19.505}
{"event": "start", "index": 34, "name": "2.3.7 eski oyun FSR, DXVK ve tam paket regresyonları (CPU)"}
{"event": "complete", "index": 34, "exit": 0, "seconds": 33.105}
{"event": "start", "index": 35, "name": "2.3.8 Daniel Fast Passes ve yükseltme sözleşmesi (CPU)"}
{"event": "complete", "index": 35, "exit": 0, "seconds": 30.839}
{"event": "start", "index": 37, "name": "2.0 resmi kaynak uyarlamaları (CPU)"}
{"event": "complete", "index": 33, "exit": 0, "seconds": 197.849}
{"event": "start", "index": 38, "name": "2.0 kopyalanmış DLL ve veri kökü sözleşmesi (CPU)"}
{"event": "complete", "index": 37, "exit": 0, "seconds": 155.593}
{"event": "start", "index": 39, "name": "2.0 Vulkan FFX cihaz bağlamı ve sürüm seçimi (CPU)"}
{"event": "complete", "index": 39, "exit": 0, "seconds": 3.582}
{"event": "start", "index": 40, "name": "2.3.8.1 Daniel GPU sıralaması ve kaynak ömrü (CPU)"}
{"event": "complete", "index": 38, "exit": 0, "seconds": 44.395}
{"event": "start", "index": 42, "name": "1.0 teslim, sürüm geçişi ve tarihsel sözleşmeler (CPU)"}
{"event": "complete", "index": 40, "exit": 0, "seconds": 6.576}
{"event": "start", "index": 43, "name": "1.02 kare sözleşmesi, kayıt, x86 süre sınırı, F5 ve tanılama"}
{"event": "complete", "index": 43, "exit": 0, "seconds": 42.38}
{"event": "start", "index": 45, "name": "1.04 rapor düzeltmeleri, AE replay, COM ve gönderim sınırları (CPU)"}
{"event": "complete", "index": 42, "exit": 0, "seconds": 76.46}
{"event": "start", "index": 47, "name": "1.1 mevcut kare üretimi HUD ve sağlayıcı hata yolları (CPU)"}
{"event": "complete", "index": 47, "exit": 0, "seconds": 15.618}
{"event": "start", "index": 48, "name": "1.1 HF4 CoreGuides alt aşama ve durum okuyucu sürekliliği (CPU)"}
{"event": "complete", "index": 48, "exit": 0, "seconds": 47.359}
{"event": "start", "index": 49, "name": "HF7 süreç başına Daniel ayar dosyaları (CPU)"}
{"event": "complete", "index": 49, "exit": 0, "seconds": 8.898}
{"event": "start", "index": 50, "name": "HF7 Daniel hazırlık aşamaları (CPU)"}
{"event": "complete", "index": 50, "exit": 0, "seconds": 17.063}
{"event": "start", "index": 51, "name": "HF7 Present kilit sahipliği (CPU)"}
{"event": "complete", "index": 51, "exit": 0, "seconds": 14.564}
{"event": "start", "index": 52, "name": "HF7 hazırlık ve doktor raporları (CPU)"}
{"event": "complete", "index": 45, "exit": 0, "seconds": 139.255}
{"event": "start", "index": 53, "name": "HF7 tam paket kimliği ve kurulum kanıtı yardımcıları (CPU)"}
{"event": "complete", "index": 53, "exit": 0, "seconds": 0.265}
{"event": "complete", "index": 52, "exit": 0, "seconds": 6.61}
{"event": "start", "index": 36, "name": "2.3.6 F5 Trust shader karşılaştırması (yazılımsal Vulkan)"}
{"event": "complete", "index": 36, "exit": 0, "seconds": 10.95}
{"event": "start", "index": 41, "name": "2.3.8.1 canlı NR geçişi, hazırlık ve görüntü boyutu (CPU ve yazılımsal Vulkan)"}
{"event": "complete", "index": 41, "exit": 0, "seconds": 81.131}
{"passed": true, "passed_groups": 53, "failed_groups": 0, "source_unchanged": true, "seconds": 1720.992}
```
