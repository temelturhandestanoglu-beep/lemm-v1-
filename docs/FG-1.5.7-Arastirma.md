# ANR / XeMFG 1.5.7 — birincil kaynak araştırması

Tarih: 2026-11-13. Salt okunur araştırma; ürün kodu değiştirilmedi. Kapsam yalnız üretilen FG kareleri. NR görüntüsü / NR hareket alanı değiştirilmemeli.

## En önemli bulgu: kör MV dilation desteklenmiyor

F5 `OpticalFlow_Hlsl.h` eşleştirme/filtreleme sonrası `TrustMask_Hlsl.h::GuideMotion` ile tam boya büyütülüyor. Bu son işlem hedef pikselin kendi derinliğine en yakın dört düşük çözünürlüklü örneği joint-bilateral ağırlıyor. Bu, Intel'in eski high-res sözleşmesindeki 3x3 en öndeki yüzey vektörünü seçen **dilation değil**. `Uncover` da ayrı bir disocclusion komşu-vote onarımı; dilation değil. `F5GuideCopy.h` hareketi doğrudan kopyalıyor, yalnız finite/bounds kontrolü yapıyor.

Ancak bundan “XeFG'ye bir dilation ekleyelim” sonucu çıkmıyor:

* Intel 1.3 developer guide high-res MV için dilation ister; low-res MV için **dilate edilmemiş** girdi ister ve kendi depth dilation'ını yapar [I1].
* Resmi sample native 1x'te MV ve depth'i swapchain ile aynı `m_width/m_height` boyutunda oluşturur, `HIGH_RES_MV` set etmez [I2]. Yani aynı piksel boyutu zorunlu olarak high-res semantiği demek değildir.
* OptiScaler gerçek init bayrağını `Config::FGXeFGHighResMV` ile kuruyor; varsayılan false (`Config.h:1404`). Final-image caller'ın `DisplayResolutionMVs` işareti init bayrağına aktarılmıyor; `CreateContext` bu parametreyi kullanmıyor.
* Daha önemlisi, **aynı SDK3.0.0 sürümünün resmi header'ı `HIGH_RES_MV` için deprecated / no effect diyor** [I3]. Bu yalnız main'de sonradan olan değişiklik değil; v3.0.0 tag'inde de aynı. Developer guide ile header çelişiyor. Guide'ın high-res bölümü bu sürümde eskimiş olabilir; DLL1.3.1.78'in iç davranışını bu metinden kesin çıkarmak mümkün değil.

Sonuç: non-dilated native1x kılavuzu varsayılan yolda resmi sample ile uyumlu. Koşulsuz FG dilation double-dilate/foreground şişmesi riskidir. Önce gerçek sürüm, init flags, input boyutları ve guide semantiği tek kayıtta doğrulanmalı; eşit boyuta bakarak dilation kararı verilmemeli. Yerel dosyada header ile guide çelişkisini saklamak gerekir.

## En fazla altı aday

| Aday | Kontrol edilen katmanda uygulanabilirlik | Beklenen kazanç / sınır | Eklediği hata riski | Tekrarlanabilir sahne |
|---|---|---|---|---|
| 1. FG input sözleşmesinin sürüme bağlı doğrulanması; yalnız gerçekten pre-dilated high-res sözleşmesi isteyen motora FG'ye özel 3x3 nearest-depth MV üretmek | Yüksek, ancak XeFG1.3 için flag no-op çelişkisi çözülmeden dilation açılmamalı. Dönüşüm NR'nin guide'ında değil ayrı FG texture'ında olmalı. [I1–I3, A1] | Yanlış yüzey hareketinin siluetlere karışmasını önleyebilir. Bir sözleşme düzeltmesidir; yeni bir engine oluşturmaz. | Double dilation, ince nesnelerin kalınlaşması, uzaktaki yüzeyin yanlış foreground vektörünü alması; reversed-Z için max/min'in yanlış seçilmesi; projection/depth uyumsuzluğu. | Yakın dikey çubuk uzaktaki checkerboard üzerinde 0.5, 2, 12 px/input-frame hareket eder. Normal/reversed Z, native1x ve daha küçük gerçek render boyutu ayrı koşullar. Siluet dışındaki hata bandı ve FG GPU süresi ölçülür. |
| 2. Aynı kare çifti için gerçek forward/backward consistency ile FG guide güveni | Orta. İkinci ters eşleştirme veya ikinci estimator gerekir. Mevcut `FlowBefore` bunun karşılığı değildir. Mask doğrudan XeFG'ye verilemez: API'de confidence/occlusion resource türü yok [I3]. [P1,C1] | Yanlış eşleşme / gerçek disocclusion ayrımı için mevcut geçmiş-hareket kontrolünden daha doğru kanıt. Önce tanısal maske; sonra yalnız kanıtlı donor/repair seçimi. | Tekstürsüz/repetitif alanlarda iki yanlış akış birbirini doğrulayabilir. Duman/camda tek bir gerçek flow yok. Eşikler çözünürlük ve piksel birimine göre ölçeklenmezse yanlış red. Confidence ile MV çarpmak hareket hızını fiziksel olarak değiştirir. | Sabit kamera altında foreground bağımsız hareket eder; sonra kamera ivmelenir ve yön değiştirir. İvmede doğru akış mevcut zamanlar-arası kontrolce reddedilirken gerçek round-trip tutarlılığı korunmalı. İnce tel ve tekrarlı çit negatif örnekleri. |
| 3. FG'ye ayrılmış disocclusion onarımında güvenilir, aynı-yüzey donor seçimi | Orta. Mevcut `Uncover` zaten benzer işlem yapıyor; yenilik olarak sunulmamalı. Yeni çalışma yalnız donor'un raw `.w` / round-trip ve depth kanıtını dikkate almak olabilir. Shared NR guide değiştirilemez. [A1,P2] | Yeni açılan arka plana foreground hareketi taşınmasını azaltma hipotezi. Gerçek görünmeyen ayrıntıyı geri getirmez. | Aynı depth'teki farklı nesneler karışabilir; eğimli yüzeyde sabit % depth eşiği yanlış donor reddeder; ortak yanlış donor'lar oy çokluğu kazanabilir. İnce nesnelerde delik açabilir. | Yakın karakter yanından pan yapıp kayan parquet/checkerboard açığa çıkar. Arkada aynı depth'te ters yönlü iki bağımsız pano ayrıca test edilir. Her donor için aynı-yüzey ve bağımsız güven kanıtı dump edilir. |
| 4. FG'ye özel eşleştirmede census / robust photometric doğrulama | Orta-düşük. UnFlow census dönüşümü eğitim kaybı olarak kullanılır; aynı descriptor fikri klasik matching'e uygulanabilir ama bu projede shared estimator'ı değiştirmek NR girişini de değiştirir. FG'ye ayrılmış estimator veya donor-validation gerekir. [P1,C1] | Exposure/yerel aydınlanma değişimini gerçek harekete karıştırmayı azaltma hipotezi. Mevcut matcher zaten mean-subtracted SAD kullanıyor; kazanç varsayılamaz. | Saturation, tone mapping, transparan blending ve hareket bulanıklığında descriptor da bozulur. Repetitif tekstürde yanlış eşleşme devam eder. Sadece luma kullanımı renk bakımından farklı eş-parlak nesneleri ayıramaz. | Geometri ve kamera sabitken gamma/exposure değişimi; aynı sahnede gerçek hareket; parlak neon ve renkleri farklı fakat eş-luma çubuklar. FG hatası yanında hareketi yanlış sıfırlama oranı ölçülür. |
| 5. Gerçek HUD-less / UI kaynaklarını sözleşmeye uygun etiketlemek ve kompozisyon modunu kanıta göre seçmek | Yüksek, yalnız gerçek kaynak varsa. Yapay “UI maskesi” ile dumanı HUD sanmak yerine gerçek input kullanılmalı. XeFG default UI interpolation'ı da resmi öneridir; composition otomatik olarak daha iyi değildir. [I1] | Sabit yazı ve yarı transparan HUD kenarlarının ikiye bölünmesini azaltabilir. Uçan enemy marker'ları render FPS'inde güncellenirse takılabilir. | HUD-less sahnede postprocessing eksikliği; farklı renk uzayı / format / boyut; straight-vs-premultiplied alpha hatası; iki kez UI eklenmesi; UI extraction'ın gerçek sahne ayrıntılarını silmesi. | Sabit nişangâh, kayan waypoint, %25/%50/%75 alpha panel, bloom/postprocess, SDR ve HDR10. `Final = UI.rgb + (1-alpha)*HUDless.rgb` rekonstrüksiyon hatası gerçek karede ölçülür; FG kareleri ayrı değerlendirilir. |
| 6. Yeni splatting / learned occlusion sentezi motoru (DAIN, SoftSplat) | Bu sürüm kapsamı için uygulanabilir değil. Bunlar sentez/warping ağına müdahale gerektirir; kapalı ANR/XeFG'ye yalnız guide değiştirerek nakledilemez. [P2,P3,C2,C3] | Foreground/background çakışma çözümü için güçlü mekanizma kanıtı sağlar; mevcut kapalı motorun içine yeni occlusion maskesi sokabildiğimizi göstermez. | Yanlış depth DAIN'de bulanık sınır üretir. SoftSplat importance/synthesis birlikte öğrenilir. Resmi SoftSplat kodu academic-only; doğrudan ürün içine kopyalamak uygun bir temel değildir. | Bağımsız research harness'ta ince tel, büyük hareket, occlusion klipleri; yalnız mekanizma karşılaştırması, 1.5.7 ürünü için “uygulandı” iddiası yok. |

## Gerçek çift yönlü testin tam ayrımı

Mevcut `TrustMask_Hlsl.h::TrustPixel` şunu ölçüyor: `F(t→t−1,p)` ile `F(t−1→t−2,p+F)` benzer mi? Bu **zaman boyunca hız tutarlılığı**; ivmelenme veya yön değişiminde doğru hareket de değişir.

UnFlow'un aynı çift testinde `b=F(t→t−1,p)`, `a=F(t−1→t,p+b)` olur. Tutarsızlık `dot(a+b,a+b) > alpha1*(dot(a,a)+dot(b,b))+alpha2`. Makale ve düzeltilmiş resmi `compute_losses` kodu alpha1=0.01 ve alpha2=0.5 kullanır [P1,C1]. Bu sabitler o çalışmanın piksel birimleri içindir, projeye kalibrasyonsuz kopyalanamaz. `-b` değerini aynı noktada ters akış kabul etmek bağımsız ölçüm değildir. Önceki kareye ait aynı-yön flow da aynı-çift ters akış değildir.

Maskenin semantiği “karşılaştırma güvenilmez”dir. “Hareket sıfırdır” değildir. Maske ile hareket vektörünü yumuşatmak / sıfıra çekmek nesneyi yanlış zamanda yanlış yere taşır. Splatting makalelerindeki confidence/importance **katkı / görünürlük ağırlığıdır**, gerçek endpoint motion ölçeği değildir [P3].

## Transparency ve parçacıklar

Bir pikselde iki ayrı hareket eden yarı transparan katman varsa tek depth ve tek iki-kanallı MV ikisini aynı anda tam açıklayamaz. Kalın dumanın opaque background depth'ini “duman depth'i” gibi kullanıp nearest-depth dilation yapmak geometrik olarak yanlış olabilir. XeFG resource enum'unda reactive / transparency / confidence mask input yok [I3]. FSR upscaler'ın reactive-mask tavsiyeleri ayrı bir SR API'si içindir; bunları XeFG/ANR'nin sahte depth veya MV sıfırlama girdisine çevirmek belgelenmiş bir FG yöntemi değildir. Gerçek partikül MV/depth kaynakları mevcutsa doğru pass sıralaması kullanılabilir; yoksa kalan hata kapalı motorun sınırıdır. Kesin yok etme sözü verilemez.

## Önerilen sonraki araştırma/uygulama adımı

Bu kanıtla en güvenilir küçük adım: guide sözleşmesini açık, sürümle doğrulanabilir yapmak; default native1x non-dilated yolu korumak, gözlenen HIGH_RES flag no-op durumunu log/test ile görünür kılmak. Dilation yalnız ihtiyaç runtime kanıtıyla gösterilirse ve yalnız FG kopyasında yapılmalı.

Reset/depth düzeltmelerinden sonra gerçek yeni kalite deneyi olarak **aynı kare çifti forward/backward reliability + FG'ye özel donor seçiminde kullanım** en güçlü literatür dayanağına sahip adaydır. Ürün varsayılanı yapılmadan önce generated-frame capture gerektirir. Salt güven maskesi üretmek görüntüyü kendi başına düzeltmez. İkinci akışın maliyeti nedeniyle kaynaklar/performans ölçülmeden bir “ucuz shader” gibi sunulmamalı. Daha ucuz local reverse-match check, tam bağımsız backward flow ile eşdeğer değildir.

## Ölçüm protokolü ve maliyet dürüstlüğü

Mümkünse sabit zaman adımlı ground-truth render oluştur: ör. 120 Hz gerçek görüntüden 30 Hz endpoint seç; 4x durumunda 1/4,1/2,3/4 ara zamanların gerçek karşılıklarını tut. Diğer count'larda o zamanlara doğrudan gerçek render üret. ANR ve XeMFG'yi ayrı, 2x ve kullanılan MFG count'larını ayrı ölç. Yalnız endpoint PSNR ölçmek yeterli değil. Generated-frame ID/time, ROI sınır hatası, disocclusion bandı, ghost double-edge yoğunluğu, temporally moving HUD ve fragment stutter ayrıca incelenmeli. Exact temporal alignment ve kapalı DLL çıktısının nasıl yakalandığı belgelenmeden skor verilmemeli.

NR dokunulmadığı, aynı girişte pre-FG temel görüntü / NR çıktısı hash veya byte karşılaştırmasıyla kontrol edilmeli; FG sahte karelerindeki değişiklik gerçek render kalitesindeki değişiklikle karıştırılmamalı. Ölçüm tasarımı henüz çalıştırılmış test değildir.

Önerilen HLSL pass'leri için belgelenmiş ms maliyeti yok: **bilmiyorum**. Full reverse estimator ikinci eşleştirme/pyramid işi ve ek texture/bant genişliği getirir; tam iki kat olacağı söylenemez. Dilation/3x3 donor işi ek neighborhood reads getirir ama gerçek GPU/çözünürlükte ölçülmeden sayı verilmez. AMD Optical Flow resmi uygulaması 8x8 blok ve en çok 512px izleme hareketi sınırı belgeler [A2]; bu proje matcher'ının maliyet/sınırı olarak aktarılmaz. Eski DAIN/SoftSplat paper runtime'ları modern XeFG1.3 adapter'ına maliyet tahmini olarak kullanılamaz.

## Birincil kaynaklar

* I1 — Intel XeSS-FG Developer Guide 1.3: https://github.com/intel/xess/blob/v3.0.0/doc/xess_fg_developer_guide_english.md (okunan main kopyası aynı 1.3 başlığı; local external/xess kopyası da incelendi). Motion vectors, UI handling, frame constants, resource tagging bölümleri.
* I2 — Intel resmi FG sample: https://github.com/intel/xess/blob/main/samples/basic_sample_frame_generation/basic_sample.cpp ; local external/xess kopyasında init ~444–453; native boyut MV creation ~608–617; resource tagging ~1286–1308.
* I3 — Intel SDK3.0.0 pinned header: https://github.com/intel/xess/blob/v3.0.0/inc/xess_fg/xefg_swapchain.h ; aynı tag commit 07945aeb5c689a4a51bf940bacead20a42f67e37. HIGH_RES deprecated; resource enums; API version contract.
* A1 — AMD FidelityFX Frame Interpolation 1.1.3 resmi algoritma dokümanı: https://gpuopen.com/manuals/fidelityfx_sdk/techniques/frame-interpolation/ ; game-MV depth priority, iki yönlü disocclusion maskesi, optical-flow/game-motion color-match seçimi ve inpainting.
* A2 — AMD Optical Flow 1.1.2 resmi teknik belge: https://gpuopen.com/manuals/fidelityfx_sdk/techniques/optical-flow/ .
* P1 — Meister, Hur, Roth, AAAI2018 UnFlow: https://cdn.aaai.org/ojs/12276/12276-13-15804-1-2-20201228.pdf . Forward/backward consistency ve census veri eşleştirmesi.
* C1 — UnFlow yazarların resmi kodu: https://github.com/simonmeister/UnFlow/blob/master/src/e2eflow/core/losses.py . `compute_losses` ve inline `ternary_loss`; history'de 2018 “Correct occlusion threshold tolerance” düzeltmesi var. Alttaki ayrı eski `occlusion` helper'ı yerine düzeltilmiş ana fonksiyona bakılmalı.
* P2 — Bao et al., CVPR2019 DAIN: https://openaccess.thecvf.com/content_CVPR_2019/papers/Bao_Depth-Aware_Video_Frame_Interpolation_CVPR_2019_paper.pdf ; özellikle §3 flow projection ve §4.4 yanlış depth sınırları.
* C2 — DAIN yazarların resmi kodu: https://github.com/baowenbo/DAIN .
* P3 — Niklaus, Liu, CVPR2020 Softmax Splatting: https://openaccess.thecvf.com/content_CVPR_2020/papers/Niklaus_Softmax_Splatting_for_Video_Frame_Interpolation_CVPR_2020_paper.pdf .
* C3 — Yazarın resmi uygulaması ve academic-only lisans açıklaması: https://github.com/sniklaus/softmax-splatting ; gerçek ağ/warping: https://github.com/sniklaus/softmax-splatting/blob/master/run.py .

## Yerel zincirin kontrol edilen dosyaları

* `OptiScaler/dlssnr/amd/F5LegacyFlow.cpp:Record`: flow→trust→BuildGuides→F5GuideCopy zinciri.
* `OptiScaler/legacy_motion/motion/OpticalFlow_Hlsl.h`: mean-subtracted SAD, depth/luma edge ağırlıkları, median/smoothing; gerçek independent reverse output yok.
* `OptiScaler/legacy_motion/motion/TrustMask_Hlsl.h`: TrustPixel, Uncover, GuideDepth, GuideMotion.
* `OptiScaler/legacy_motion/motion/TrustMask_Dx12.cpp:BuildGuides`: ayrı Uncover flow ardından full-res GuideMotion.
* `OptiScaler/dlssnr/amd/F5GuideCopy.h`: direkt xy kopyası, finite kontrolü, salt güven counter ölçümü.
* `OptiScaler/framegen/xefg/XeFG_Dx12.cpp`: init flags iki overload'da config'ten; CreateContext fgConstants'ı kullanmıyor.
* `OptiScaler/Config.h`: FGXeFGHighResMV false.

Ürün üzerinde test/kalite sonucu üretilmedi; bunlar doğrulanmış kaynak bulguları ve sınanması gereken adaylardır.

## Uygulama sonrası ek araştırma ve reddedilen aday

NODIX-TECH/MFG-SUPER-MOTION ve DLSS Enabler kaynak incelemeleri `research157/` altındadır. NODIX kodu ürüne kopyalanmadı. Aynı-çift ters akış kontrolü aktarılabilir bir araştırma fikridir; learned expectation Intel SDK içine verilmez. HUD düzeltmeleri üretilmiş çıktıya erişim gerektirir.

FG için ikinci depth-aware motion resampling adayı gerçek shader gövdesiyle sınandı. Ayrık yüzey kenarı daha doğruyken sürekli eğik/eğri yüzeylerde doğru affine hareket bozuldu. Bu nedenle varsayılan ürün koduna alınmadı; `experiments/README.md` ve tekrar çalıştırılabilir negatif kontrol korunur. Üretim sahne testi kalan sınır hatalarını açıkça raporlar.
