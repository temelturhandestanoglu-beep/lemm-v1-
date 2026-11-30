# E2 uygulama ve doğrulama raporu

## Durum

E2 üretim uygulaması, anlamlı RED, hedef GREEN ve tam **53/53 CPU regresyonu tamamlandı**. Son koşu `70a12e6dacd066bac0ab513c12480ed9a316cafe` geçici adayında temiz kaynakla exit 0 verdi; koşu boyunca 12.489 dosyanın manifesti değişmedi. Taban kapısı cb755cac üzerinde 52 başarılı kanonik grup ve aynı betiğin tek başına çalıştırıldığı başarılı 46. grupla açılmıştı. Bu ajan git commit, ref değişikliği veya uzak gönderim yapmadı; kök ajanın oluşturduğu geçici test kimliği yayımlanacak son E2 commit'i değildir.

## Uygulama öncesi hazırlık kaydı

Aşağıdaki hazırlık bölümü üretim değişikliğinden önceki durumu kaydeder. Güncel sonuçlar belgenin uygulama bölümündedir.

Çalışmanın tabanı `cb755caca94290c42fbb71cdf4caa08331b8bd82`. Hazırlık yalnız `/workspace/scratch/b6329d59e384/e2-preparation` altında. Daha önceki E2 denemelerinden hiçbir dosya kullanılmadı. Git commit, push veya uzak değişiklik yapılmadı.

## Tam işaretler

`E2-brief.md` ilk olarak okundu. Aşağıdaki üretim işaretleri kaynakta tekil olarak bulundu; eşdeğer tasarım veya farklı yer seçilmedi:

| Dosya | Mevcut satır | İşaret |
|---|---:|---|
| `OptiScaler/Config.h` | 334 | `NrPresentWaitCapMs { 100 }` |
| `OptiScaler/Config.cpp` | 547–548 | NrPresentWaitCapMs okuma bloğu |
| `OptiScaler/Config.cpp` | 1890 | NrPresentWaitCapMs yazma satırı |
| `OptiScaler/dlssnr/amd/PresentExperimental.h` | 6 | `#include "F5CutPrefix.h"` |
| Aynı dosya | 352 | `guideResetPending`, `lastMfgEligible`, `lastUsesF5` üyesi |
| Aynı dosya | 1364 | `requestF5` eski motor koşulu |
| Aynı dosya | 1475 | `UpdateGuideSafety` |
| Aynı dosya | 1794 | `cutDeadline` eski motor koşulu |
| Aynı dosya | 2018 | cut prefix eski motor koşulu |
| `OptiScaler/dlssnr/DlssNr_Menu.cpp` | 936–941 | E1 çıkış sliderı ve yardım metni |
| `OptiScaler/menu/menu_common.cpp` | 2926–2927 | eski durum satırı çağrısı |
| `OptiScaler/telemetry/LemmylevniMeasure.h` | 10 | `Stall, Count` enum sonu |
| `OptiScaler/OptiScaler.vcxproj` | 621 | `LemmylevniStatusLine.h` ClInclude örneği |
| `OptiScaler/OptiScaler.vcxproj.filters` | 92 | aynı ClInclude filtre örneği |

14 işaretin tekilliği `e2-preparation/preparation-check.json` içinde kayıtlı. Sayaç başlığının tam yolu `OptiScaler/telemetry/LemmylevniMeasure.h`.

## Hazırlanmış test dosyaları

Hepsi `e2-preparation/tests/` altında; henüz kaynak `tests/` dizinine taşınmadı.

| Dosya | Görev |
|---|---|
| `test_f5_auto_ffx115.py` | E2 sözleşmesi, gerçek header birim testleri, gerçek Context fixture koşusu ve cb755cac kapalı çıktı karşılaştırması |
| `f5_auto_ffx115.cpp.in` | `Observe` / `UseFfx` ile üç gerçek üretim motor koşulunun C++ birim testleri |
| `f5_auto_ffx115_present.cpp.in` | Mevcut safety fixture'a eklenen açık 240 karar + 600 kare ve kapalı 1000 kare senaryoları |
| `test_present_guide_safety.py` | Mevcut koşucunun scratch kopyası; yalnız yeni helper/state/include extraction, üç gerçek koşul extraction ve seçilebilir vakalar eklendi |
| `present_guide_safety_fixture.cpp.in` | Mevcut fixture'ın scratch kopyası; Config girişi, extraction noktaları, E2 ek vakaları ve isteğe bağlı sabit test sınırı saati |

Python dosyalarının AST sözdizimi kontrolü yapıldı. C++ dosyaları derlenmedi ve hiçbir davranış testi henüz geçer sayılmıyor.

## RED tasarımı

İlk koşu üretim değişikliği öncesinde çalışacak. `F5AutoFfx.h` yoksa birim koşucusu derleme başlatmayacak; rapora açıkça `missing_feature` yazacak. Bu, eksik include kaynaklı derleme hatasını ürün davranışı RED'i diye saymayı önler.

Ayrı olarak eski üretim `PrepareGuides`, `UpdateGuideSafety`, gerçek F5 `Safety` ve gerçek confidence `Gate` gövdeleri derlenecek. Config test sınırına yüzde 30 girişi verilecek; taban üretim bu alanı okumadığı için 240. kararda sayaç 0, 241. karede sağlayıcı F5 kalmalı. Vaka bu gözlemi yazdıktan sonra beklenen E2 davranışını aradığı için başarısız olacak. Böylece davranış RED'i yalnız eksik dosya kontrolünden ibaret olmayacak.

## Birim kapsamı

Yedi C++ vaka hazır:

1. `disabled_10000`: percent 0, 10.000 reddedilmiş sayılabilir karar; geçiş ve sayaç birikimi yok.
2. `below_threshold_71`: 240 kararda 71 ret; geçiş yok, pencere sayaçları sıfır.
3. `threshold_72_and_latch`: 240 kararda 72 ret; yalnız 240. kararda geçiş, sonraki 10.000 çağrıda kilitli FFX ve ek geçiş yok.
4. `ignored_decisions`: 10.000 `counted=false` çağrı pencereyi ilerletmez; sayılan kararların arasına da sayılmayan kararlar konur.
5. `percent_change_clears`: 30→0→30 durumu temizler ve yeni pencere başlar.
6. `engine_change_clears`: 1→0→1 durumu temizler ve yeni pencere başlar.
7. `closed_predicates`: gerçek `F5Requested`, `requestF5`, `cutDeadline` ve cut prefix koşulları çıkarılır; percent 0 iken native/ordered kombinasyonları ve dokuz sayısal motor sınırıyla 108 koşul değerlendirilir.

Son vaka tüm uint32 motor değerlerini tek tek dolaştığını iddia etmez. Tüm değerler için eşitlik ayrıca gerçek helper'ın `engine==1` kısa devre koşulu ile iki sınıfa ayrılır: 1 dışındaki bütün değerlerde false; 1'de percent 0 nedeniyle UseFfx false. Runtime vakaları bu iki sınıfı ve sayısal sınırları çalıştırır.

## Açık Context kapsamı

Mevcut fixture önce percent 0 ile dört kare ısıtılır; ardından percent 30 açılır. İlk 120 karar temiz, sonraki 120 karar yüzde 20 güvenilmez pikselle gerçek F5 Gate tarafından reddedilir. `lastMfgEligible` test tarafından atanmaz. Böylece 240 sayılabilir kararda tam 120 ret elde edilmesi ayrıca zorunlu tutulur.

Beklenenler:

- 1–239: F5 seçilir, F5AutoFfx sayacı artmaz.
- 240: o kararı F5 üretir; gerçek Count çağrısıyla sayaç tam 1 olur.
- 241: var olan seçim yolu FFX seçer, hazırlık Idle olur, `ProviderReinit` ve buna ait geçmiş reseti oluşur.
- Sonraki 600 kare: FFX kalır; sayaç, ProviderReinit ve geçişe ait reset tekrar etmez.

### Var olan FFX ısınmasına ilişkin ayrım

`PresentExperimental.h:1191` gerçek FFX geçerlilik koşulu `flowFrames++ >= 6`. Sağlayıcı değişimi var olan yoldan flowFrames'i sıfırlar. Mevcut safety fixture'ın varsayılanı bu ısınmayı atlar (`simulateFfxWarmup=false`). Yeni açık E2 vakası bunu true yaparak gerçek eşik ifadesini de çalıştırır.

Bu nedenle test tek `ProviderReinit` ve bu nedene bağlı tek reseti ayrı sayacak; olası başka `ResourceInvalid`/ısınma resetlerini de `all_history_resets` ve `other_warmup_resets` alanlarıyla açıkça yazacak. Henüz çalıştırılmadığından bu sayıların ne olduğu bilinmiyor. Bütün resetlerin toplamı bir diye bir iddia hazırlanmadı. Üretim ısınma davranışı değiştirilmeyecek.

## Kapalı eşitlik

Mevcut ana safety koşucusunda 50 vaka, `test_f5_pipelined_guides.py` içinde 17 `b1-*` vaka var. İki liste de AST üzerinden okunacak, 50/17 sayısı ve toplam 67 benzersiz vaka zorunlu tutulacak. Hiçbir eski vaka kaldırılmadı veya zayıflatılmadı.

Bu 67 vaka ve ek 1000 kare kapalı E2 akışı, hem `git show cb755cac:OptiScaler/dlssnr/amd/PresentExperimental.h` hem de aday üretim gövdesiyle koşacak. Toplam 68 çıktı dosyasının stdout/stderr baytları ve SHA-256 değerleri doğrudan karşılaştırılacak. F5, güven, makbuz ve backend için on paylaşılan üretim bağımlılığı da cb755cac ile aynı olmalı; farklıysa karşılaştırma reddedilecek.

`b1-legacy` çıktısında şu dizi her iki tarafta da ayrıca aranacak:

`10111011101101111011101110111011`

B1 steady/cut çıktıları test Queue'sunun gerçek chrono süresini `mocked_prefix_execute_total_ns` alanında yazıyor. Alanı çıktıdan silmek veya sonradan normalleştirmek yerine iki derlemede aynı isteğe bağlı test sınırı saati kullanılır: her modellenen prefix bir ns. Normal eski fixture koşularında bu mod kapalıdır. Üretimin `CpuNowNs`, bekleme bütçesi ve fence mantığı değişmez.

## Diğer mevcut fixture'lara gerekli mekanik uyum

Yeni üretim `PrepareGuides` / `UpdateGuideSafety` gövdelerini kullanan eski test kopyaları helper, state ve Config alanlarını da görmeli. Kaynak onayından sonra şu yerler kontrol edilecek; vakalar ve sonuç beklentileri korunacak:

- `tests/test_f5_preparation_hf6.py` ve `f5_preparation_hf6_fixture.cpp.in`: gerçek PrepareGuides extraction.
- `tests/test_host_progress_hf4.py` ve `host_progress_win_boundary/prepare.cpp.in`: gerçek PrepareGuides extraction.
- `tests/test_f5_history_reuse_s9.py` ve fixture'ı: provider seçim bölümü.
- `tests/test_f5_continuity.py`, `f5_continuity_fixture.cpp.in`: gerçek UpdateGuideSafety.
- `tests/test_f5_confidence102.py`: gömülü Context'teki gerçek UpdateGuideSafety.
- `tests/test_f5_native_recovery_reset.py`, `f5_native_recovery_reset.cpp.in`: gerçek UpdateGuideSafety.
- `tests/test_nr_present_cap114.py:57`: eski cutDeadline metnine birebir bağlı başlangıç işareti; C1 fixture Config okuma aralığı da E2 alanını içerecek.
- `test_status_line114.py` zaten menü çağrısını üretim dosyasından alıyor; eski çağrının birebir sabit bir metin beklentisi bulunmadı. Mevcut 20 vaka korunacak; formatter değişmeyecek.

Bu uyumlar henüz yapılmadı. İlgisiz üretim değişikliği yapılmayacak; fixture uyumsuzluğu ürün RED'i veya ikinci tasarım denemesi diye sayılmayacak.

## Onaydan sonraki sıra

1. Kök ajanın 53/53 taban teyidi.
2. Hazır testleri test alanına taşıma, kaynak cb755cac iken RED kanıtı.
3. İş emrindeki E2 üretim satırlarını aynen uygulama; mekanik test sınırı uyumları.
4. Aynı donmuş testlerle GREEN, 68 kapalı bayt karşılaştırması, tüm eski safety/B1 vakaları ve ilgili C1/C3 testleri.
5. Bütün CPU gruplarını yeniden koşma; sonuçları ve tam dosya listesini kök ajana bildirme.
6. Commit kimliği, Git Data API gönderimi ve yama yedeği kök ajanın sorumluluğunda.

Planlanan hedef koşu:

```sh
python tests/test_f5_auto_ffx115.py --repo /workspace/lemmylevni-src --baseline cb755caca94290c42fbb71cdf4caa08331b8bd82 --out <yeni-kanit-dizini>
```

Windows, GPU, SDK sağlayıcısı ve oyun bu fixture'larla çalıştırılmaz; bunlara ilişkin çalışma iddiası yapılmaz.


## Uygulama ve mevcut doğrulama sonuçları

### Taban kapısı

`/tmp/lemmylevni-115-new/baseline-acceptance.json` passed=true: 53 kanonik grup; batch 52/53 ve değişmemiş 46. grup tek başına exit 0. 46. grubun ilk batch sorunu `cc1plus` sürecinin öldürülmesiydi, assertion hatası değildi. Taban kaynak temiz ve commit cb755cac olarak teyit edildi.

### RED

Komut:

```sh
python tests/test_f5_auto_ffx115.py --repo /workspace/lemmylevni-src --baseline cb755caca94290c42fbb71cdf4caa08331b8bd82 --out /tmp/lemmylevni-115-new/e2-red
```

Çıkış 1, beklenen ürün RED'i:

```text
counted_decisions=240 rejected=120 counter_239=0 counter_240=0 provider_241=F5 provider_reinit_241=0
actual production did not emit its single F5-AUTO-FFX count on decision 240
```

İki safety derlemesi de exit 0. Taban 68/68 vaka geçti; aday olarak aynı eski üretim 69 vakanın 68'ini geçti, yalnız yeni açık E2 kabulü başarısız oldu. Kapalı çıktılar 68/68 aynı; b1-legacy dizisi aynı. Üretim kaynakları koşu boyunca değişmedi. Yeni helper bulunmadığından yedi birim vaka derlemeye gönderilmedi ve `missing_feature` olarak raporlandı.

### Üretim uygulaması

Yalnız dokuz üretim dosyasına iş emri uygulandı: Config.h/.cpp, iki proje kaydı, F5AutoFfx.h, PresentExperimental.h, DlssNr_Menu.cpp, menu_common.cpp ve telemetry/LemmylevniMeasure.h. Yeni header iş emrinin kod bloğuyla bayt bayt aynı. Diğer altı kod bloğu girinti dışında aynı tokenları içeriyor. F5LegacyFlow.cpp, LegacyGuideSafety.h ve LemmylevniStatusLine.h değişmedi. Yeni HostProgress::Call veya GuideProgress::Call eklenmedi.

Kontrol: `/tmp/lemmylevni-115-new/e2-production-review.json`, bütün kontroller true.

### İlk hedef GREEN

Komut:

```sh
python tests/test_f5_auto_ffx115.py --repo /workspace/lemmylevni-src --baseline cb755caca94290c42fbb71cdf4caa08331b8bd82 --out /tmp/lemmylevni-115-new/e2-green-1
```

Çıkış 0; 5/5 sözleşme, 7/7 C++ birim, 69/69 aday safety vaka, 68/68 taban safety vaka ve 68/68 ham bayt eşitliği. `b1-legacy` tam beklenen dizide. Kaynak koşu boyunca değişmedi.

Açık fixture çıktısı:

```text
counted_decisions=240 rejected=120 counter_239=0 counter_240=1 provider_241=FFX provider_reinit_241=1
following_frames=600 provider=FFX auto_switches=1 provider_reinit=1 provider_history_resets=1 all_history_resets=7 other_warmup_resets=6 oscillations=0
```

Toplam reset **7**: sağlayıcı değişimine ait **1**, mevcut FFX ısınmasına ait **6**. Tek ProviderReinit sonucu toplam reset sayısı olarak sunulmuyor. Bu mevcut ısınmayı değiştiren üretim kodu eklenmedi.

Hazırlık testindeki counted koşul doğrulamasının yalnız sabit boşluk sayısına bağımlı eşleştirmesi whitespace regex'ine çevrildi. Aynı koşullar korunuyor; bu, yeni girintinin doğru üretim kodunu reddetmesini önleyen test eşleştirme düzeltmesidir. RED kanıtı korunuyor.

### Eski C1 ve C3 kabulü

```sh
python tests/test_nr_present_cap114.py --repo /workspace/lemmylevni-src --out /tmp/lemmylevni-115-new/e2-c1-regression
python tests/test_status_line114.py --repo /workspace/lemmylevni-src --out /tmp/lemmylevni-115-new/e2-c3-regression
```

İkisi de exit 0. C1 12/12 vaka; FG 72/72, opt-in 51/51, cap4000 3/3: toplam 126/126 kapalı karşılaştırma. C3 20/20 gerçek formatter/Config/menü vakası. `test_status_line114.py` ve formatter değiştirilmedi; çağrı yeri zaten üretimden dinamik alınıyor.

### İlk tam CPU regresyonunun komutu

```sh
python /tmp/lemmylevni-115-new/e2-run-cpu-stage.py --repo /workspace/lemmylevni-src --out /tmp/lemmylevni-115-new/e2-cpu --stage E2 --workers 4
```

Dış runner, tarihsel `docs/superpowers/evidence/2026-11-30-e1-115/run_cpu_stage.py` dosyasının kopyasıdır. Tek içerik farkı exclusive grubun `{36,41}` yerine `{36,41,46}` olmasıdır. Kanonik 53 grup kimliği, grup betikleri ve vakalar değişmez. Tarihsel runner değiştirilmedi. Kaynak önce/sonra manifestleriyle korunuyor. Zamanlama gerekçesi ve iki runner'ın SHA-256 değerleri `/tmp/lemmylevni-115-new/e2-runner-scheduling.json` içinde.


### İlk tam CPU koşusu — tamamlandı

52/53 grup geçti; 1 grup başarısız, 0 grup atlandı. Kaynak önce/sonra manifestleri aynı. Süre 830,829 saniye; ayrı 46. grup 297,214 saniyede exit 0.

Tek başarısızlık 11. grupta: `test_nonblocking_present21.py` tamamlandı; ardından `ExportContractTests.setUpClass`, `prepare.py:96` içindeki çalışma kaynağının HEAD commit blobuyla aynı olmasını zorunlu kılan denetimde durdu. E2 üretimi henüz commit edilmediğinden HEAD cb755cac ile PresentExperimental.h doğal olarak farklıydı. ExportContract için `Ran 0 tests`; `set -e` nedeniyle onu izleyen `test_oracle.py` çalışmadı. Bu bir ürün regresyonu sonucu değildir. Kimlik denetimi veya test betikleri değiştirilmedi.

Kök ajan aynı 28 kod/test dosyasını içeren geçici bir commit ile yalnız yerel HEAD'i sabitleyecek. Uzak çalışma dalı kabul ve kanıtlar tamamlanana kadar cb755cac kalacak. İkinci tam kanonik koşu bu sabit kimliğe karşı yapılacak; ilk başarısız koşu korunuyor. Henüz kaynak içine kanıt dosyası eklenmedi.


### İkinci tam CPU koşusu — başladı

Yerel aday commit `70a12e6dacd066bac0ab513c12480ed9a316cafe`, ağaç `f8ef79534674bd021a60606a9420f2c048b61016`. Çalışma ağacı temiz. Bu kimlik sabitlemesiyle hiçbir kaynak veya test dosyasının baytı değişmedi; ilk ve ikinci koşu giriş manifestlerindeki dosya SHA-256 haritaları birebir aynı. Kimlik denetimi kaldırılmadı, kanonik komutlar değiştirilmedi.

```sh
python /tmp/lemmylevni-115-new/e2-run-cpu-stage.py --repo /workspace/lemmylevni-src --out /tmp/lemmylevni-115-new/e2-cpu-2 --stage E2-attempt-2 --workers 4
```

Bu geçici aday kimliği kullanıcıya teslim edilecek son commit değildir. Kök ajan son E2 commit'ine kanıtları ekleyecek; üretim/test blobları aynı kalacak ve ebeveyn cb755cac olacak.


### İkinci batch — ortam nedeniyle durduruldu

İkinci batch sırasında kaynak değişmedi; aynı sırada başka bir ajan x86 araç zincirini yeniden çıkarıyordu. 44. grupta g++ derlemesi mevcut 15 saniye sınırını aştı; diğer kayıtlarda `cc1plus: Killed` görüldü. Kök ajan eşzamanlı xwin çıkarımının da SIGKILL aldığını bildirdi. Ortam nedeninin bellek veya başka bir kaynak sınırı olduğu kesinleştirilmedi; eşzamanlılık ve bu sonuçlar kaydedilmiş olgulardır. Test sınırları değiştirilmedi.

Batch Ctrl-C ile durduruldu; yürütme oturumu exit 130 döndü. Durdurma anında 43 grup makbuzu vardı; 4, 5, 7, 8, 9, 10, 13, 14, 19 ve 44 başarısız kaydedilmişti. Bu kesilen ortam koşusu kabul sonucu sayılmıyor ve tüm logları korunuyor. Önceden HEAD bağlamasında duran 11. grup yeni sabit aday commit üzerinde exit 0 geçti.

Başlangıç ve durdurma sonrası tam kaynak manifestleri aynı; aday commit hâlâ `70a12e6dacd066bac0ab513c12480ed9a316cafe`. Üretim/test kodu ve timeout/assertion sınırları değişmedi. Durdurmadan sonraki log aktivite karşılaştırması değişiklik göstermedi.

Kanıt: `/tmp/lemmylevni-115-new/e2-cpu-2/environment-interruption.json` ve `e2-evidence/cpu-environment-abort/`. Kök ajan ortam temizlendikten sonra aynı değişmez adayda, başka çıkarım/derleme olmadan tekrar için izin verdi. Bu bir yeni üretim uygulaması değildir; E2 üretimi ilk hedef GREEN'den beri aynıdır.

### Son CPU ortam tekrarı — 53/53 geçti

```sh
python /tmp/lemmylevni-115-new/e2-run-cpu-stage.py --repo /workspace/lemmylevni-src --out /tmp/lemmylevni-115-new/e2-cpu-3 --stage E2-environment-retry --workers 2
```

Yürütme oturumu exit 0 ile kapandı. İki işçi kullanıldı; 36, 41 ve 46 grupları sırayla tek başına çalıştı. Bireysel test komutları, test süre sınırları ve assertion'lar değiştirilmedi. Başka bir ajanın çıkarım veya derlemesi bu koşuyla eşzamanlı çalıştırılmadı.

| Alan | Sonuç |
|---|---|
| Başarılı grup | 53/53 |
| Başarısız / atlanan grup | 0 / 0 |
| Kaynak değişmedi | true |
| Kaynak HEAD | `70a12e6dacd066bac0ab513c12480ed9a316cafe` |
| Kaynak ağaç | `f8ef79534674bd021a60606a9420f2c048b61016` |
| Önce / sonra çalışma ağacı | Temiz / temiz |
| Önce / sonra dosya sayısı | 12.489 / 12.489 |
| Önce / sonra manifest SHA-256 | `adaadc23040165ab07778eaaece81aa162c1207f4634b5c4995e6d67944135c3` |
| Kanonik workflow SHA-256 | `1b56475096a01f46464902ff7ba43401ea95b50b2554471df2aef2f568191e41` |
| Dış runner SHA-256 | `25e9b22e9357231bbaeddf1e742116b24f3940eca0cab04d06aecf02ed2eda31` |
| Toplam süre | 1162,727 saniye |
| 46. grup | exit 0; 287,991 saniye |
| Tamamlanma | 2026-11-30 15:17:49 UTC |

Üç CPU yürütme kaydı birlikte korunuyor: ilk tamamlanan koşu 52/53 ve HEAD bağlama hatası; ikinci, 43 fiş ürettikten sonra kesilen koşu; son, aynı sabit adayda 53/53 geçen koşu. Üç giriş manifestinin dosya SHA-256 haritaları birebir aynı. İkinci koşuda görülen Killed/timeout sonuçları, eşzamanlı çıkarım durdurulup iki işçili zamanlamaya geçilen son koşuda tekrarlanmadı. Bu gözlem tek başına kesin bir bellek veya ortam kök nedeni belirlemez.

Kök ajan da 53 betik/log hashini, önce/sonra manifest eşitliğini ve temiz aday HEAD'i bağımsız doğruladı. Son koşu tamamlandıktan sonra başka derleme başlatılmadı; yalnız metin kanıtları hazırlandı.

## Son kabul özeti

| Doğrulama | Sonuç ve kapsam |
|---|---|
| E2 RED | Beklenen exit 1; eski gerçek Context derlendi, 240 kararda sayaç 0 ve 241. karede F5 kaldı |
| E2 kaynak sözleşmesi | 5/5 |
| C++ politika birimi | 7/7 |
| Aday safety vakası | 69/69 |
| Taban safety vakası | 68/68 |
| Kapalı ham çıktı eşitliği | 68/68; 136 logun baytları ve SHA-256 değerleri yeniden doğrulandı |
| B1 eski dizi | Her iki tarafta `10111011101101111011101110111011` |
| Açık geçiş | 240 sayılabilir kararda 120 ret; 239. kararda sayaç 0, 240. kararda 1, 241. karede FFX |
| Sonraki 600 kare | FFX; ek geçiş ve salınım 0 |
| Geçmiş resetleri | Toplam 7: 1 ProviderReinit reseti + 6 mevcut FFX ısınma reseti |
| C1 | 12/12 vaka; toplam 126/126 kapalı karşılaştırma |
| C3 | 20/20 mevcut vaka |
| Tam kanonik CPU | 53/53; kaynak değişmedi |
| Bağımsız kod incelemesi | Engelleyici bulgu yok; rapor aynen saklandı |

## Değişen dosyaların tamamı

E2 uygulamasında cb755cac tabanına göre **9 üretim ve 19 test dosyası** değişti. Son kanıt belgeleri bu sayıya dahil değildir. Dosya boyutları, SHA-256 ve Git blob kimlikleri `review/implementation-files.json` içindedir. Kanıt hazırlığında 28 dosyanın tamamı geçici aday commit'in bloblarıyla yeniden eşleştirildi.

| Dosya | Amaç |
|---|---|
| `OptiScaler/Config.h` | Varsayılanı kapalı yüzde alanı |
| `OptiScaler/Config.cpp` | Okuma, sınırlandırma ve kaydetme |
| `OptiScaler/OptiScaler.vcxproj` | Yeni header kaydı |
| `OptiScaler/OptiScaler.vcxproj.filters` | Header filtre kaydı |
| `OptiScaler/dlssnr/DlssNr_Menu.cpp` | Checkbox, yüzde sliderı ve yardım metni |
| `OptiScaler/dlssnr/amd/F5AutoFfx.h` | Verilen 240 karar politikası; yeni dosya |
| `OptiScaler/dlssnr/amd/PresentExperimental.h` | Gerçek Context durumu, üç seçim koşulu ve Observe/Count/log |
| `OptiScaler/menu/menu_common.cpp` | Etkili hareket kaynağına göre durum etiketi |
| `OptiScaler/telemetry/LemmylevniMeasure.h` | F5AutoFfx sayacı |
| `tests/f5_auto_ffx115.cpp.in` | Yeni C++ birim vakaları |
| `tests/f5_auto_ffx115_present.cpp.in` | Yeni açık ve kapalı gerçek Context vakaları |
| `tests/f5_auto_ffx_fixture.py` | Gerçek helper ve state çıkarımı; yeni dosya |
| `tests/test_f5_auto_ffx115.py` | Yeni E2 kabul ve ham eşitlik koşucusu |
| `tests/f5_continuity_fixture.cpp.in` | Config/state/helper sınırı uyumu |
| `tests/f5_history_reuse_s9_fixture.cpp.in` | Config/state/helper sınırı uyumu |
| `tests/f5_native_recovery_reset.cpp.in` | Config/state/helper ve log sınırı uyumu |
| `tests/f5_preparation_hf6_fixture.cpp.in` | Config/state/helper sınırı uyumu |
| `tests/host_progress_win_boundary/prepare.cpp.in` | Config/state/helper ve const getter uyumu |
| `tests/nr_present_cap114.cpp.in` | Config/state/helper sınırı uyumu |
| `tests/present_guide_safety_fixture.cpp.in` | Gerçek seçim koşulları ve ilave E2 vakaları için sınırlar |
| `tests/test_f5_confidence102.py` | Gömülü Context'in yeni duruma mekanik uyumu |
| `tests/test_f5_continuity.py` | Üretim helper çıkarımı |
| `tests/test_f5_history_reuse_s9.py` | Üretim helper çıkarımı |
| `tests/test_f5_native_recovery_reset.py` | Üretim helper çıkarımı |
| `tests/test_f5_preparation_hf6.py` | Üretim helper çıkarımı |
| `tests/test_host_progress_hf4.py` | Üretim helper çıkarımı |
| `tests/test_nr_present_cap114.py` | Gerçek helper/koşul çıkarımı ve eski/yeni başlık işareti uyumu |
| `tests/test_present_guide_safety.py` | Gerçek helper/koşul çıkarımı, vaka seçimi ve kapalı karşılaştırma saati seçeneği |

Eski vaka listeleri ve assertion'lar korunuyor. `test_status_line114.py` değiştirilmedi; üretimdeki çağrı yeri bu test tarafından zaten dinamik çıkarılıyor.

## Kanıt paketi ve doğrulama sınırları

Kanıt paketi `docs/superpowers/evidence/2026-11-30-e2-115/` için hazırlanmıştır. `red/`, `green/`, `regressions/`, `cpu-first/`, `cpu-environment-abort/`, `cpu-final/` ve `review/` dizinleri ayrı sonuçları tutar. `green/parity/` ham 68 taban ve 68 aday logunu; `fixtures/` gerçekten derlenen RED/GREEN C++ metinlerini içerir. Başarısız, kesilen ve başarılı CPU koşularının oluşmuş betik, fiş ve logları korunmuştur. `review/E2-independent-review.md` bağımsız incelemenin değiştirilmemiş kopyasıdır.

Kanıt paketi yalnız metin dosyaları içerir. Yürütülebilir, DLL, PE/ELF ve sağlayıcı ikilileri eklenmez. Son `manifest.json` ve `SHA256SUMS` paketin bütünlüğünü listeler. Kaynak/test bloblarının aday kimliğiyle eşitliği, kanıtlar kaynak ağacına eklendikten sonra da denetlenir.

Bu E2 CPU kabulüdür. Kanonik gruplardaki yazılımsal Vulkan sınamaları gerçek donanım testi değildir. Windows uygulaması, gerçek GPU, gerçek sağlayıcı SDK çalışması ve oyun oturumu doğrulanmadı. Gerçek `OptiScaler.log` satırı fixture'da çalıştırılmadı; `LOG_WARN` sınırda bastırılır ve metin/çağrı konumu kaynak sözleşmesiyle denetlenir. Bağımsız incelemenin belirttiği kapsam sınırı da korunuyor: mevcut C3 davranış vakaları `estimate.source=Ffx` girdisini ayrıca denemez; yeni etkili FFX etiketi E2 kaynak sözleşmesinde denetlenmiştir. Bu kayıt tam 1.1.5 sürüm paketinin son doğrulaması değildir.
