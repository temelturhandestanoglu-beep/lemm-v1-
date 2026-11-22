# Lemmylevni 2.2 candidate.3 — bağımsız yaşam döngüsü sözleşme incelemesi

**Tarih:** 2026-11-22, Europe/Belgrade, yaklaşık 02:34. **Durum:** yalnızca kaynak ve dış API sözleşmesi incelemesi. **Yeni test çalıştırılmadı, üretim değişmedi, candidate.3 kabulü verilmedi.**

## Kaynak kimliği ve işlem

- Güncel Notion çalışma rehberi: https://app.notion.com/p/414ce7dda3a8816eb98df8986c870941 (erişilen sürümün düzenleme zamanı 2026-11-22T00:55:47.291Z).
- Güncel ayrıntılı 2.2 kayıt: https://app.notion.com/p/41fce7dda3a881eca7c1e7a22c3d7e99 (düzenleme zamanı 2026-11-22T00:55:45.903Z).
- Kontrol edilen **candidate.2** kaynak commit'i `147dd9101bccd6fd0db750daa4756446e915b0e2`, tree `4dc9af38012d2b80c1ab144510f014e6ad6fcfd8`; raporda candidate.3 kodu olarak kullanılmıyor.
- Gerçek GitHub blobu: [candidate.2 source-changes.patch](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ccc33f0b8527f2a92cc624bb5ab4eb322c52e4d2/checkpoints/2026-11-22-fg-candidate2/source-changes.patch), Git blob SHA-1 `eba2e4b355d8c797b1e60b14c1c513db5bd5e40d`. GitHub `fetch_file` ile tam 548.837 karakterlik kaynak farkı okundu ve özellikle `FgChildPresenter.h`, `GLPresentExperimental.cpp`, `input_xell.cpp` bölümleri incelendi. GitHub `get_repo` ile özel repo/erişim doğrulandı.
- Harici API sözleşmeleri: [Intel XeSS-FG SDK](https://github.com/intel/xess/blob/main/doc/xess_fg_developer_guide_english.md), [Intel XeLL SDK](https://github.com/intel/xess/blob/main/doc/xell_developer_guide_english.md), [Khronos Vulkan device/queue](https://docs.vulkan.org/spec/latest/chapters/devsandqueues.html).
- Bağımsız WARP delili tarihsel: [R12 Windows koşusu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44952052226), [replay koşusu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44952918825). Bu delil **candidate.3'ü doğrulamaz**.

## Kanıtlanmış açıkların sözleşmesel sınırları

Notion'ın güncel candidate.3 turunda gerçek üretim gövdeleriyle üç yeniden üretim sınıfı kaydedilmiş: deneysel Vulkan çocuk sunumu 9 hatalı/3 kontrol, native ANR Vulkan 6 hatalı/3 kontrol, üst XeLL sahibi 10 hatalı/8 kontrol. Bunlar **başka controller'ın ölçümleridir**; bu bağımsız not bu sayıları yeniden koşmuş gibi sunmaz.

1. **Vulkan çocuk kopya ömrü**: tamamlanmamış GPU çalışmasına bağlı belleğin, command buffer'ın, semaphore/fence'in veya SDK context'inin yok edilmemesi gerekir. `vkWaitForFences` için TIMEOUT başarının kanıtı değildir; `VK_ERROR_DEVICE_LOST` de olumlu bitiş sayılmamalıdır. Kuyruk sahibi ve frame generation kimliği aynı nesle ait kalmalı. Bekleme üst sınırı ve başarısızlıkta *native Present fallback + karantina* ayrı sınanmalı. Kaynak/kuyruk yaşam döngüsünün yalnız CPU olay saatiyle kapanması kabul edilmez.
2. **ANR native Vulkan admission**: SetEnabled, SetFactor ve Reflex benzeri başarısız ayar çağrıları sonrasında yeni sabit/tag veya üretilmiş kare yayımlamama; varsa eski başarılı konfigürasyonu ayrı nesille izleme. Native `QueuePresent` öncesindeki pending kapatma/yeniden deneme yalnız doğrulanmış sonuçla temizlenmeli. `Custom=5` dahil hatalı seçim için yanlış pozitif gösterge olmamalı.
3. **XeLL son sahip**: Intel'e göre XeLL XeSS-FG bağlamının bütün ömrü boyunca geçerli kalmalı; XeFG önce, XeLL sonra yok edilir. Önceki candidate.2 `InputXeLL::DestroyContext` gövdesi gerçek SDK ret sonucunu wrapper'a aktarıp kaydı silmemektedir; ancak **üst sahip** bu sonuçta cihazı ve son gerçek bağlamı kaybederse aynı cihazda ikinci canlı bağlam açılabilir. Bu nedenle başarı dönmeden üst owner/cihaz/context sahipliği bırakılmamalı; uygulamanın yeni bağlam yaratma kararı yalnız gerçek emeklilik sonrası verilmeli.

## Candidate.3 için ek çapraz-sistem negatif senaryoları (önerilen; koşulmadı)

**C3-X1 — İki pencere ve başarısız emeklilik.** A'da (Vulkan çocuk XeFG) GPU kopyası/pending read devam ederken kapatmayı reddet; B'de bağımsız ANR veya yalnız native oyun sunumu sürsün. Beklenen: A'nın kaynakları serbest kalmaz, A'ya yeni üretim gönderilmez, B'nin native sunumu bozulmaz. B de XeFG istiyorsa SDK'nın **tek etkin proxy swapchain** sınırı nedeniyle ikinci eşzamanlı XeFG bağlamı açılmaz; B güvenli ret/fallback gösterir. Hatalar 0 FPS/sahte generated başarı diye raporlanmaz.

**C3-X2 — Provider flip + başarısız API.** ANR Vulkan `Custom=5` ayarını reddet, aynı anda önceki sağlayıcının son kaynakları retire olsun; yeni provider'ın eski depth/motion/etiket/FrameId'yi sahiplenmesini engelle. Beklenen: aynı kare kimliği yalnız gerçek nesil altında geçerli; görüntü native fallback ile ilerler, sahte generated/presented artışı olmaz.

**C3-X3 — XeFG/XeLL negatif Destroy ardından hızlı yeniden aç.** Gerçek SDK mock Destroy'u önce hata, sonra başarı döndürsün. İlk ret sonrası owner/device/context ve SDK context sayısı bire bir korunmalı; yeni context oluşturulamaz; gerçek başarılı Destroy + kuyruk güvenliği teyidinden sonra yeni bağlam edinilebilir. Aynı device üzerinde ikinci pencere sahibi bağımsız kalmalı.

**C3-X4 — Teslim kanıtı ayrımı.** Candidate.2'nin 21/21 CPU, altı PE ve 30/30 uygulanabilir kurulum kontrolü candidate.3 sonucu değildir. Candidate.3, bütün düzeltmeler birleştirilmiş tek kaynak kimliğinde yeniden kendi testlerini ve kurulum geçişini üretmeli. WARP R12 sahte GPU temporal, NeuralHub Evaluate/gerçek RX 9070 XT/Windows 11 oyun+monitör kabulü sayılmamalı.

## Ayrı ürün varlıkları ve sınırlar

Yalnız burada yeni metin denetimi vardır. `release/2.2.0-candidate.3`, üç fix dalı, paket, model, DLL, eski checkpoint, `tools/game_evidence_gate` veya `6cfbf62` değiştirilmedi. NeuralHub v0.10.0-pre.1 özel host/model dosyaları açılmadı, kopyalanmadı, yayımlanmadı. Candidate.2 paket raporunda kullanıcının eski sağlayıcı setup ZIP'inin `Ekler/` altında olduğu belirtilmiştir; bunun gerçek özel çalışan host/model olduğu iddia edilmemeli ve bu bağımsız denetimde yeniden dağıtılmamalıdır.

## Bağımsız sonuç

**Kaynak-sözleşme değerlendirmesi tamamlandı; kod/CI/Windows/hardware kabulü yapılmadı.** Açık kritik varsayım: üç düzeltme dalının ayrı ayrı başarılı olması, eşzamanlı provider flip + başarısız retirement altındaki birlikte çalışmayı tek başına kanıtlamaz. C3-X1..X4 birleşik kaynakta ayrı regresyon kapısı olarak uygulanmalıdır. Bu not ürün `stable` ya da `final` onayı değildir.

## Ayrı, somut platform kapasitesi sınırı (22 Kasım ek denetimi)

Intel'in **XeSS-FG Developer Guide 1.3** metni, `non-Intel GPUs` için **maksimum bir üretilmiş ara kare** belirtiyor (yani doğal kaynak 1 + üretilen 1 = en çok 2× çıkış). Aynı rehber Intel dışı GPU'da Present pacing'in sürücü yerine yüksek öncelikli arka plan iş parçacığı/Direct queue ile yapıldığını ve XeLL olmadan XeSS-FG proxy başlatmanın başarısız olacağını açıklıyor. Kaynak: [Intel resmî rehber, Requirements / Programming Guide](https://github.com/intel/xess/blob/main/doc/xess_fg_developer_guide_english.md), 22 Kasım 2026 okuması.

**Önemli ayrım:** Bu, projedeki `MFGUnlocker` veya özelleştirilmiş XeFG adaptörünün nasıl çalıştığını **kanıtlamaz veya yasaklamaz**. Ancak RX 9070 XT için XeFG'nin resmî SDK kapasitesine dayanarak 3×–6× doğal destek ilan etmek yanlıştır. `C3-X5` negatif/pozitif kabulü: gerçek kullanılan Intel SDK sürümü + uyarlama kimlikleriyle Query/Init/SetEnabled sonuçlarını ve gerçek `generated / native Present / displayed` sayaçlarını ayrı kaydet. Sunulan çarpan menüde 3×/4×/5×/6× olsa da gerçek çıkış sağlayıcı sınırına takılıyorsa bunu otomatik olarak 2×/passthrough olarak göster; sessizce sahte 3×–6× raporlama. Özel unlocker ile ölçülmüş gerçek ara kare varsa bunu ayrı açık kanıt olarak etiketle. Aynı kısıtı Daniel/ANR yollarına genelleme; bu doküman XeSS-FG içindir.

Kaynak doğrulama zinciri: resmî rehberin `Requirements` bölümünde `On non-Intel GPUs the maximum number of generated frames is one`, `Programming Guide` bölümünde non-Intel pacing için internal high-priority Direct queue, `Connect with XeLL` bölümünde XeLL zorunluluğu yazıyor. Ürün/kod çalıştırılmış testi değildir.

## İkinci SDK kısıtı: aynı anda birden fazla XeSS-FG proxy swapchain yok

Intel'in [XeSS-FG Developer Guide 1.3 / Initialization](https://github.com/intel/xess/blob/main/doc/xess_fg_developer_guide_english.md) bölümündeki açık not: *Currently XeSS-FG does not support multiple proxy swap chains operating at the same time*. Bu, kodda iki bağımsız Vulkan/OpenGL çocuk veya ana DXGI XeFG sunum nesnesi aynı anda kullanılıyorsa SDK düzeyinde **desteklenmediği** anlamına gelir. Mevcut özel uygulama bir üst yöneticiyle bu riski çözüyor mu **incelenmiş değildir**. WARP R12 iki native DXGI zincirinin sorunsuz ilerlemesi, aynı iki zincirde gerçek XeFG API bağlamlarının eşzamanlı çalışacağını kanıtlamaz.

**C3-X6** (önerilen, koşulmadı): Aynı işlemde farklı pencere/transport üzerinden iki XeFG proxy talebini eşzamanlı tetikle. İlk aktif veya karantinada XeFG bağlamı tamamen doğrulanmış emeklilik yapmadan ikincisi etkinleştirilmemeli; ikinci istek native/alternatif sağlayıcı fallback ile kayıtlı kalmalı. İlk Destroy olumsuzsa yeniden deneme veya ikinci bağlamı açıp eskiyi unutma yapılamaz. Bu sınırı kaldıran doğrulanmış özel SDK sürümü yoksa ürün belgeleri çoklu eşzamanlı XeFG garantisi vermemeli. A/B bağımsız native DXGI testi ve tek gerçek XeFG SDK testi ayrı sonuç kategorileridir.
