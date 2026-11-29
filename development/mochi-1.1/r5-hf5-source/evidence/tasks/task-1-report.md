# HF5 Task 1 uygulama raporu

**Durum** DONE  
**Ürün tabanı** `06222f809475575e7edabd990bdbf56f089eaabc`  
**Görevin başlangıç commiti** `c27204e480e72d4b8caf2f8210e4312306f1fb45`  
**Uygulama commiti** `5fc5292c068091ea2f38618b58526d76f52d329b` — Bound guide snapshot waits to the remaining frame budget  
**Dal** `work/mochi-1.1-r5-hf5-guide-wait-20261129`  
**Kanıt dizini** `/workspace/library-files/lemmylevni-r5-hf5-20261129/build/focused/`

## Bulgular ve değişiklik

HF4'te bağımsız kılavuzu üreten komut listesi kendi çitini başarıyla işaretliyor. `Frame` bu çiti yalnızca bir kez yokladığı için GPU'nun o sırada henüz tamamlamadığı bir sinyal, kare bütçesi elverse bile dışa aktarım için zamanında gözlemlenemiyordu. Sahiplik denetimleri doğru bir bekliyor sonucu üretiyordu. SDK açık ve NR etkin 21 tam zaman penceresinde 2.514 sunumun 11'i aradeğerlenmiş, 15'i tek ve 2.488'i hazırlıksızdı. SDK açıkken örneklenen kılavuzların 22'si bekliyor, biri hazırdı. Daha geniş 31 pencere SDK'nın kapalı olduğu süreyi de içeriyor.

HF5 gerçek ilk çit değerini okur. Üretici listesi gönderilmiş, ona ait bağımsız sinyal başarıyla verilmiş ve F5 kullanılıyorsa ilgili kayıt kabul edilmişse, bekleyen sinyale kalan kılavuz bütçesinden pay ayırır. Çitin değeri hazırsa, aygıt kaldırılmışsa veya süre dolmuşsa olay kaydetmez. Bekleme anında, olay oluşturma/sıfırlama, kayıt ve günlük işlemlerinden sonra kalan süreyi mevcut `RemainingGuideBudget()` ile yeniden hesaplar. Varsayılan ve üst sınır 16 ms’dir. Önceki kare, kayıt ve gönderim aynı süreye dahildir.

Context ömrüne bağlı tek bir elle sıfırlanan Win32 olayı vardır. İkinci kayıt ancak önceki kayıt değerinin gerçek çitte tamamlandığı ve bildirimin sıfır süreli yoklamada teslim edildiği görüldüğünde yapılabilir. Bekleme dönüşü tek başına kabul kanıtı oluşturmaz. Son gerçek çit ölçümü sahne kesmesi, F5 hazırlığı, üretici makbuzu ve `FinishExport` için aynı kimlikli `Completion` kaydına gider. Ana NR ya da post çiti bu kod yolunda beklenmez veya emekli edilmez. Kılavuz çitinin kimliği Context boyunca sabit kalır. Mevcut ana/post sahiplik ve SDK ödünç verme denetimleri kaynakların yeniden kullanımını belirler. Olay Context ile yaşar ve boyut değişiminde yeniden ayrılmaz.

`PrepareGuides` altındaki hareket/derinlik tanım sorguları, heap bağlama ve başlangıç kolları, iki ayrı UAV, temizleme, yönü belirtilmiş geçişler, derinlik kopyaları, tanımlayıcı adımı, yerel hareket kopyası, soğuk F5 oluşturma ve Init ayrı ayrıntı kimlikleri taşır. Render sahibi sağlayıcı değiştiğinde eski/yeni sağlayıcı, kaynak kimliği/nesli, oturum, render, present, takas zinciri nesli ve viewport kaydeder. Değişmeyen karelerde dosyaya bu kayıt yazılmaz. İlk F5 Init bu kayıttan sonra gelir. Eski 68 ayrıntı değeri aynıdır. Eklenen 38 değer `0x47000045..0x4700006a` aralığındadır ve benzersizdir. Paylaşılan günlük 320 bayt ve sürüm 1'dir.

`completionWaited` bağımsız kılavuzda pozitif süreli gerçek bekleme girişimini bildirir. Anlık yoklama, olay kurulumu ve süresiz bekleme birbirine karışmaz. Kılavuz kopyası olmayan yolda süre ölçümü eski sınırında sona erer. Kullanıcıya gösterilen ortak zamanlama etiketi, kontrol sahibinin onayladığı `Kare/kılavuz tamamlanmasını bekleme` metnini kullanır. Çekirdek kimliği `base-r5-hf5`, dosya sürümü `10.0.0.1`, ürün sürümü `1.1.0.5` olur. HF4 runtime kaynağı, derleme kimliği, ABI, profil ve kalite ayarlarının hiçbirinde değişiklik yoktur.

## TDD kanıtı

Aşağıdaki komutlarda `OUT=/workspace/library-files/lemmylevni-r5-hf5-20261129/build/focused` ve `TMPDIR=$OUT/tmp` kullanıldı.

İlk davranış RED komutu, üretim koduna dokunulmadan çalıştı.

```sh
python3 -B tests/test_guide_completion_hf5.py --out "$OUT/red-guide-behavior"
```

```text
wait-delayed exit=1 snapshot export disagrees with real producer completion
wait-ready exit=0 wait-ready: passed (actual Context sections, modeled GPU boundaries)
wait-zero exit=0 wait-zero: passed (actual Context sections, modeled GPU boundaries)
wait-expired exit=0 wait-expired: passed (actual Context sections, modeled GPU boundaries)
```

Üretici çiti iki, gereken seri üç, ana tüketici bekliyor. Win32 bekleme sınırı en çok kalan üç milisaniye verilirse üreticiyi tamamlama olanağı veriyor. HF4 bu fırsatı kullanmadı. Son 24 senaryonun aynı HF4 başlığına karşı yeniden oynatılması aşağıdaki komutla 19 davranış RED, beş beklenen kontrol GREEN verdi. Derleme çıkışı sıfırdı. Referans başlığın SHA-256 değeri `f23112f42905e5a6a30ce67085c33d2ff0d0f1741dec4e52eead4408b04da9c2`, mühürlü HF4 ağacındaki dosya ile aynıdır.

```sh
git show c27204e480e72d4b8caf2f8210e4312306f1fb45:OptiScaler/dlssnr/amd/PresentExperimental.h > "$OUT/hf4-PresentExperimental.h"
python3 -B tests/test_guide_completion_hf5.py --present "$OUT/hf4-PresentExperimental.h" --out "$OUT/guide-base-verified"
```

Günlük RED sınaması önce eski `PrepareGuides` yönteminin kendisi ile çalıştı. Daha sonra aynı yöntemin bağımsız kaynak kopyasından tüm ayraçların görünmesi sağlandı.

```sh
python3 -B tests/test_host_progress_hf4.py --prepare-only --out "$OUT/red-prepare"
python3 -B tests/test_host_progress_hf4.py --prepare-only --present "$OUT/hf4-PresentExperimental.h" --out "$OUT/red-prepare-pins"
```

```text
motion-clear operation 0x53 published 0x10
depth-copy operation 0x5a published 0x10
motion-clear operation 0x65 published 0x10
missing, repeated or misidentified render-owner provider transition
PrepareGuides failed: motion-clear, depth-copy, depth-region, native-copy, init-failure, throw, provider
```

Yazıcı D3D/provider geri çağrısı içinde kalırken ikinci iş parçacığı gerçek sürüm-1 eşlemeyi okudu. RED çıktısındaki kodlar `0x47000000` öneki çıkarılarak yazılır. Önceki günlükte istenen işlemin yerine kapsayıcı `GuidePrepare` kodu görüldü. Sürüm sözleşmesinin yeni beklentisi de eski kaynakta 24 testten yalnızca birini düşürdü, bulunan `base-r5-hf4`, beklenen `base-r5-hf5` idi. Bu çıktı `red-version.log` içindedir.

GREEN komutları ve örnek çıktı aşağıdadır.

```sh
python3 -B tests/test_guide_completion_hf5.py --out "$OUT/guide-verified"
python3 -B tests/test_present_guide_safety.py --out "$OUT/context-verified"
python3 -B tests/test_host_progress_hf4.py --out "$OUT/green-prepare"
python3 -B -m unittest discover -s packaging/v110 -p test_historical_contracts.py -v
```

```text
wait-delayed exit=0 wait-delayed: passed (actual Context sections, modeled GPU boundaries)
wait-setup-shortened exit=0 wait-setup-shortened: passed (actual Context sections, modeled GPU boundaries)
wait-registration-pending exit=0 wait-registration-pending: passed (actual Context sections, modeled GPU boundaries)
wait-notification-pending exit=0 wait-notification-pending: passed (actual Context sections, modeled GPU boundaries)
PASS motion-clear actual PrepareGuides journal, return, call order and LastError
PASS depth-copy actual PrepareGuides journal, return, call order and LastError
PASS init-failure actual PrepareGuides journal, return, call order and LastError
PASS provider actual PrepareGuides journal, return, call order and LastError
```

Son üretim başlığı SHA-256 `aa49175f41aec55cbfa025c8b174d37e3e3c6585fcdfe80811d46e916d58e806`. Son HF5 sınamasında gerçek bütçe ataması ve saat farkı çalıştırıldı. Başlangıçtan 13 ms geçmişken verilen süre 3 ms, olay kurulumu 2 ms harcarsa 1 ms, 3 ms harcarsa 0 ms oldu. Yapılandırılmış 40 ms de gerçek üst sınıra tabi tutuldu. Yüksek bir çit sayacı başarısız güncel üretici Signal çağrısını telafi etmedi.

## Odaklı doğrulama

| Test | Sonuç | Kanıt |
|---|---|---|
| Yeni snapshot tamamlama, süre, sinyal/aygıt/olay hataları, F5 ve FFX kesmesi, olay yeniden kullanımı, geç bildirim, native ve postscaled | 24/24 | `guide-verified/results.json` |
| Mevcut Context, gönderim ve doğrulanmış kılavuz dışa aktarımı | 50/50 | `context-verified/results.json` |
| Gerçek FinishExport, yabancı kimlikler, kaynak/çit/list ve post sahipliği, geç tamamlama | 34/34 | `green-export/results.json` |
| Tam PrepareGuides ve CopyNativeMotion, eşlenmiş gerçek günlük, kayıt sırası, değişmeyen çıktı/hata/ata zamanı, soğuk F5 | 7/7 yeni durum ve mevcut consumer/detail/status kontrolleri | `green-prepare.log` |
| Ana komut gönderimi ve emeklilik | 7/7 | `green-lifetime/results.json` |
| Post/native, SDK lease, resize, ana/post/karantina tamamlanana kadar son çiftin saklanması | 36/36 | `green-post/results.json` |
| F5 geçmişi, başlatma, resize ve kısmi gönderim | 23/23 | `green-history-asan/results.json` |
| Kaynak sürekliliği, XeFG kesme ve canlı NR tanılaması | 3 komut başarılı, canlı tanılama 5/5 | `green-continuity-asan.log`, `green-cut.log`, `green-timing-final.log` |
| Native lease, diagnostics, metrics | Sırasıyla 61, 18 ve 7 kontrol başarılı | `green-native-{lease,diag,metrics}.log` |
| FSR admission ve ANR kılavuz sahipliği | FSR başarılı, ANR 95 kontrol başarılı | `green-fsr.log`, `green-anr.log` |
| Geçmiş sürüm sözleşmeleri ve sabitlenmiş upstream kaynakları | 24/24 ve 3/3 | `green-release.log`, `green-source.log` |

Ek çalıştırmalarda `python3 -B tests/<test>.py --out "$OUT/<kanıt-dizini>"` kullanıldı. Dosyalar `test_guide_export_diagnostics`, `test_present_submission_lifetime`, `test_native_guides162`, `test_f5_history_reuse_s9`, `test_native_guide_lease2382`, `test_native_guide_diagnostics2382`, `test_native_guide_metrics2382` ve `test_anr_guide_hold` idi. `source_continuity_140.py`, `xefg_cut_event_140.py`, `test_fsr_admission_1472.py` ve `test_nr_live_diagnostics.py` doğrudan çalıştırıldı. Upstream kimlik doğrulaması `python3 -B -m unittest discover -s tests -p test_mochi110_source.py -v` ile yapıldı. Her son çalıştırmanın süreç çıkış kodu 0 olarak kontrol edildi.

## Düzeltme sırasında görülen başarısız denemeler

- `red-guide/compile.log` ilk test düzeneğinde zaten tanımlı olan saat ad alanının yeniden adlandırılmasından doğan derleyici hatasını içerir. Bu kanıt RED olarak kullanılmadı. Yalnızca üretim monoton saat sınırı denetlenebilir test saatine bağlandı ve gerçek davranış RED elde edildi.
- `green-guide-first/results.json` ilk 21 senaryonun birindeki hatalı test beklentisini saklar. Mevcut FFX davranışı, doğrulanmış güncel çiftin işaretçilerini ve kesme/sıfırlama bilgisini korurken enterpolasyon kabulünü reddeder. Test, reddedilen her durumda işaretçilerin boş olmasını istiyordu. Başarılı gerçek üretim kanıtı bulunan FFX kesmesi için beklenti, mevcut dışa aktarım sözleşmesine göre düzeltildi. Eksik kanıtın hiçbir kaynağı sızdırmaması ve bu kesmenin enterpolasyona kabul edilmemesi ayrı ayrı sınanıyor.
- `green-history.log` ile `green-continuity.log` Linux ortamının ptrace kısıtından kaynaklanan LeakSanitizer sonlandırmasını gösterir. Örnek çıktı `LeakSanitizer does not work under ptrace` oldu. Aynı testler `ASAN_OPTIONS=detect_leaks=0` ile ASan ve UBSan açık kalarak tamamlandı. Bu çalıştırmalar sızıntı taraması kanıtı sunmaz. İlk çıktılar korundu.

## Değişen 16 dosya

- Üretim ve kimlik: `OptiScaler/dlssnr/amd/PresentExperimental.h`, `OptiScaler/diagnostics/CoreGuideDetails.h`, `OptiScaler/menu/MfgTelemetryMenu.h`, `OptiScaler/resource.h`.
- Sözleşme ve kapsam: `packaging/v110/test_historical_contracts.py`, `provenance/mochi110-upstream.json`.
- Kılavuz davranış/test sınırı: `tests/test_guide_completion_hf5.py`, `tests/test_present_guide_safety.py`, `tests/present_guide_safety_fixture.cpp.in`.
- Paylaşılan günlük: `tests/test_host_progress_hf4.py`, `tests/host_progress_win_boundary/prepare.cpp.in`.
- Var olan üretim parçası testlerinin dar uyumluluk değişiklikleri: `tests/f5_history_reuse_s9_fixture.cpp.in`, `tests/host_progress_boundary_stub.h`, `tests/source_continuity_140.cpp`, `tests/xefg_cut_event_140.py`. Sırasıyla sağlayıcı gözleminin durum alanını, gerçek günlük türünün CPU karşılığını, mevcut günlük takma adlarını ve kopyasız yolda yanlışlıkla kopya beklemesi başlatılırsa düşen sınırı ekler. Eski davranış kontrolleri korundu.
- Sürekli test: `.github/workflows/birim-testleri.yml`.

## Özdenetim ve sınırlar

`git diff --cached --check` ve commit sonrası çalışma ağacı temizliği doğrulandı. Geçerli kayıt oluşturma başarısızlığında Context başına bir deneme bütçesi kullanılır. Context'in kalan ömründe gerçek çit yoklaması sürer. Başarısız ResetEvent veya Signal kaydı sonrasında sahte tamamlanma üretilemez. Sonradan gelen bildirim yeniden kayıt için tek başına yeterli değildir. Bu seçim kaynak kıtlığında kare başına olay ayırma döngüsünü engeller. Kaynak kiraları, güncel kimlik, çit ve komut listesi doğrulaması ve eski boyut emekliliği kodunda kabul genişletmesi yoktur.

Kalan belirsizlik fiziksel Windows/D3D12 sürücüsünün zamanlaması ve gerçek oyun sonucudur. HF4'ün 172 ms yaşlı son GuidePrepare kaydı hangi çağrıda takıldığını veya kullanıcının F5'e geçtiğini kanıtlamaz. Yeni ayrıntılar sonraki çalıştırmada bu ayrımı gözlenebilir kılar. Bağımsız inceleme, tüm CPU iş akışı, temiz çekirdek derlemesi, ikili arayüz doğrulaması ve paketleme kontrol sahibine aittir. Uygulayıcı yayımlama veya ikili dosya teslimi yapmadı.

## İnceleme düzeltmesi 1 — kesirli milisaniye

**Başlangıç** `5fc5292c068091ea2f38618b58526d76f52d329b`. **Düzeltme** `59b6e3fafdfe567ba7519316fe1c5b5722b4ba91`, Round snapshot wait grants down to whole milliseconds.

İlk uygulama tam milisaniyeli örneklerde doğru sonucu verdiği halde geçen süreyi aşağı yuvarlıyordu. Örneğin 16 ms bütçede 15,9 ms geçmişse Win32'ye 1 ms isteği gidebiliyordu. İncelemenin Important bulgusu doğrulandı.

Bağımsız kılavuz gözleminde gerçek kare başlangıcından bu yana geçen nanosaniye, 64 bit bütçeden çıkarılır. İşletim sistemine yalnızca kalan süreye sığan tam milisaniye sayısı verilir. İlk kontrol bir tam milisaniye kalmadığında olayı kaydetmeden mevcut çit gözlemini kullanır. İkinci kontrol olay kaydı ve günlük kapsamı açıldıktan sonra, süreli bekleme çağrısının hemen önünde yapılır. O sırada bir tam milisaniye kalmadıysa son çit yine okunur. Geri giden saat ve dolmuş süre sıfır verir. Çarpım öncesinde 64 bit tür kullanıldığı ve çarpan bir milyon olduğu için 32 bit milisaniye bütçesinin tamamı taşmasız temsil edilir. Mutlak son tarih oluştururken taşma riski yoktur. Mevcut kopyasız ve post beklemelerinin süre yardımcıları değişmedi.

Değişen dört dosya `OptiScaler/dlssnr/amd/PresentExperimental.h`, `tests/present_guide_safety_fixture.cpp.in`, `tests/test_present_guide_safety.py` ve `tests/test_guide_completion_hf5.py`. Düzeneğin olay kayıt süresi artık nanosaniye cinsinden girilebilir. Testin kontrolündeki monoton saat, üretimde kullanılan iki gerçek zaman hesabına bağlanır.

Üretim değişikliğinden önceki RED komutu aşağıdadır.

```sh
OUT=/workspace/library-files/lemmylevni-r5-hf5-20261129/build/focused
TMPDIR="$OUT/tmp" python3 -B tests/test_guide_completion_hf5.py --out "$OUT/fix1-red" > "$OUT/fix1-red.log" 2>&1
```

Derleme 0, test komutu 1. Yeni üç senaryonun tamamı gerçek çalıştırma beklentisinde başarısız oldu, eskiden bulunan 24 senaryonun tamamı geçti.

```text
wait-fractional-entry exit=1 15.9 ms at entry: expected poll only
wait-fractional-setup exit=1 13 + 2.9 ms after arm: expected no timed wait
wait-fractional-positive exit=1 13 + 1.1 ms after arm: expected exactly 1 ms
```

GREEN çalıştırmaları aşağıdadır.

```sh
TMPDIR="$OUT/tmp" python3 -B tests/test_guide_completion_hf5.py --out "$OUT/fix1-green" > "$OUT/fix1-green.log" 2>&1
TMPDIR="$OUT/tmp" python3 -B tests/test_present_guide_safety.py --out "$OUT/fix1-context" > "$OUT/fix1-context.log" 2>&1
```

```text
wait-fractional-entry exit=0 wait-fractional-entry: passed (actual Context sections, modeled GPU boundaries)
wait-fractional-setup exit=0 wait-fractional-setup: passed (actual Context sections, modeled GPU boundaries)
wait-fractional-positive exit=0 wait-fractional-positive: passed (actual Context sections, modeled GPU boundaries)
```

Her iki derleme ve süreç 0 ile çıktı. `fix1-green/results.json` 27/27, `fix1-context/results.json` 50/50 başarılıdır. Kesirli üç durum sırasıyla olay kaydı 0/bekleme 0, olay kaydı 1/bekleme 0 ve tam 1 ms bekleme sonucu verdi. Süreli istekler modellenmiş Win32 sınırında gözlendi. İşletim sisteminin fiziksel uyandırma zamanlaması ölçülmedi. RED üretim başlığı SHA-256 `aa49175f41aec55cbfa025c8b174d37e3e3c6585fcdfe80811d46e916d58e806`, GREEN başlığı `5987ec1ccf2a6982be25030d5c24b78317c6872af841f7b5bc777af44fdc3abe`. Tüm davranış testlerinin numune sayısı, derleme kodu ve hata sayısı makinece okunan JSON kaydından doğrulandı. `git diff --cached --check` geçti, commit sonrası çalışma ağacı temiz. Kontrol sahibinin derleme ve inceleme kanıtları değişmedi.
