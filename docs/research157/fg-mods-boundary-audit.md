# FG mod/proje karşılaştırması ve somut sınır bulgusu

2026-11-13. Salt okunur kod/araştırma denetimi; ürün/HLSL değiştirilmedi. NR görüntüsüne müdahale yok. Sayısal karşı örnek CPU'da çalıştırıldı; kapalı motor GPU çıktısında kalite iyileşmesi ölçülmedi.

## En uygulanabilir yeni bulgu

`OptiScaler/dlssnr/amd/LegacyFsrStage.cpp::GuideResources`, satır yaklaşık 500–511, ara boyuttaki guide'ları büyütürken:

```
OM = M.SampleLevel(linear, uv, 0) * gain;
OD = D.Load(point_source_coordinate);
```

Bu, F5'nin `TrustMask_Hlsl.h::GuideMotion` aşamasındaki depth-aware büyütmesinden **sonra ikinci bir plain bilinear motion büyütmesi**. Siluette iki ayrı yüzeyin hareketi karışırken output depth tek yüzeye ait kalıyor. İlk GuideMotion iyi çalışsa bile ikinci işlem onun yüzey ayrımını yeniden bozabiliyor. Bu bir dilation eksikliği veya reset sorunu değil; birbiriyle eşleşmeyen depth/MV resampling politikası.

### Çalıştırılan sayısal karşı örnek

Yatay render=2, display=4. Kaynak MV `[+8,-8]` render pikseli/kare, output gain=2. Reversed depth `[0.8,0.2]`; conventional karşılığı `[0.2,0.8]`.

| Output x | UV, sağ sınır clamp sonrası | Point depth (reversed) | Mevcut bilinear output MV | Point depth'in yüzeyine ait MV |
|---:|---:|---:|---:|---:|
| 0 | .125 | .8 | +16 | +16 |
| 1 | .375 | .8 | +8 | +16 |
| 2 | .625 | .2 | −8 | −16 |
| 3 | .750 | .2 | −16 | −16 |

Conventional derinlikte yüzey ataması ve MV sonuçları aynı. x1/x2'de karışmış MV iki yüzeyin de gerçek hareketi değil. Bu tablonun ispatı kılavuz tutarsızlığına aittir; XeFG'nin iç işlemlerinin bunu ne kadar telafi ettiği ölçülmedi.

### NR'den ayrılmış gerçek veri yolu

1. `PresentExperimental.h::Context::Frame` render-size motion ve color ile NR'yi yürütür.
2. `PresentExperimental.h` yaklaşık 1866–1870: `nrFirst` ise `Frame(...)` bittikten sonra `PostUpscale(...)` çağrılır.
3. `Context::PostUpscale`, yaklaşık 218–227: `fi.target=swapchain target`, `fi.motion=context.motion`, `fi.depth=context.depth`, render boyutu context boyutu, output boyutu target boyutu.
4. `LegacyFsrStage.cpp::Record`, yaklaşık 188–201: ayrı target'a renk çizer; `Guides(in)` ile motionFull/depthFull üretir.
5. `LegacyFsrStage.cpp::Guides`, yaklaşık 587–596: **`in.target` kolu yalnız output UAV'lerini COMMON'a döndürür**. Kaynak motion/depth'e geri kopyalama yoktur. Buna karşılık `!in.target` kolu output'ları source motion/depth'e `CopyResource` yapar; bu NR'yi etkileyebilir ve aynı değişiklik uygulanmamalı.
6. `PresentExperimental.h` yaklaşık 1889–1894: yalnız `nrFirst` içinde XeFG guide'ları `legacyFsr.FullMotion/FullDepth()` ile değiştirilir.

Sonuç: **yalnız `in.target` ile yapılan resample'a müdahale NR'yi koruyan gerçek bir uygulama sınırıdır.** Global GuideMotion / OpticalFlow / !target resampling değişikliği kapsam dışıdır.

### En küçük deneysel değişiklik tasarımı

Ürün varsayılanı yapılmadan önce sınanacak öneri:

* Sadece `in.target != nullptr && in.realDepth && renderSize != outputSize` için surface-aware MV resample.
* Color ve OD'nin hesaplanışı aynı kalsın; source motion/depth'e yazılmasın.
* Dört bilinear donor'a mevcut F5 `GuideMotion` derinlik yakınlığı ağırlığını uygula; anchor depth, OD'nin point seçtiği gerçek source örneği olsun. Kamera-nearest yüzeyi seçmek bu durumda **yanlış** olabilir: hedef arka plan pikselini foreground vektörüne çevirmek amaç değil.
* Mevcut shader 12 DWORD root constant kullanıyor: `scale,limit,gain,inv,source,pad`. Son `pad.xy` boş; enable/reversed için kullanılabilir. Yeni kaynak/descriptor/AI modeli gerekmiyor.

Mevcut F5 ile aynı yumuşak test:

```
z(d) = min(1 / max(reversed ? d : 1-d, 1e-6), 1e6)
rel_i = abs(z_i-z_anchor) / max(min(z_i,z_anchor), 1e-6)
w_i = bilinear_i * exp(-(rel_i*rel_i) / .01)
MV = gain * sum(w_i*MV_i)/sum(w_i)
```

Bu metrik **ikili aynı-yüzey kanıtı değildir**; var olan F5 yaklaşımıyla tutarlı yumuşak yakınlıktır. Yeni hard `%depth` eşiğini literatürden kesin bir değer gibi getirmek doğru değil. Eğik yüzeylerde doğru yumuşak motion gradyanını bozma, yakın depth'li farklı nesneleri karıştırma ve transparan içerikte opaque depth'i yanlış yorumlama riski devam eder. 2→4 örneğinde z oranı büyük olduğundan diğer yüzeyin ağırlığı float'ta sıfıra iner ve beklenen ±16 elde edilir; bu yalnız kontrollü örnek.

Korunması gereken kaçışlar:

* `!in.target`: aynı baseline shader aritmetiği ve source geri kopyalama davranışı aynen kalmalı.
* `!in.realDepth`: eski `SampleLevel*gain` aynen. `PrepareGuides` yaklaşık 779'da gerçek depth yokken texture'ı .5 ile temizliyor; bunun geometrik kanıt sayılması yanlış.
* Dört depth eşitse: eski tek `SampleLevel*gain` ifadesine erken dönüş. Böylece uniform .5 fallback dahil düz yüzeyde sırf yeniden yazılmış aritmetik yüzünden fark üretilmez.
* render=display: eski yolun aynısı; native1x için yeni iş veya yeni davranış gerekmiyor.
* Donor depth NaN/Inf veya normalize aralık dışındaysa: baseline fallback; invalid değeri sahte bir yüzeye dönüştürme.
* Donor kaynak indeksleri **geçerli render bölgesine** clamp edilmeli; !target full-size canvas'in eski/stale padding'i örneklenmemeli.
* Anchor bilinear footprint içinde, ağırlığı normal durumda en az .25; ekstra ağırlık floor'u gerekmiyor. Toplam ağırlık geçersiz/sıfırsa baseline fallback.
* x/y gain birer kez ve kendi eksenlerinde uygulanmalı; motion birimleri render→display piksel dönüşümüdür, güven ile hız azaltma değildir.

Depth convention bu rotada otomatik bulunmuyor: `PrepareGuides` ve `PostUpscale` `FGXeFGDepthInverted` ayarını kullanıyor. Shader'ın terslik sabitini aynı kaynaktan almak gerekir; yeni depth algılama eklenmemeli. Daha sağlam metadata aktarımı ayrıca `lastGuideDepthReversed` üzerinden yapılabilir ama ayrı konu olarak incelenmeli.

### Mevcut kaynak ömrü

`GuideResources` resource/PSO cache'i device + output width/height ile anahtarlanıyor; source/render boyutları her `Guides` çağrısında constant olarak güncelleniyor. Output boyutu sabitken render boyutu değişimi için yeni texture gerekmiyor. `PostUpscale` kendi postFence'ini bekledikten sonra allocator/list/descriptors'ı tekrar kullanıyor; çalışmayı aynı queue'ya gönderip postFence'i signal ediyor. Bu öneri yeni kaynak veya yeni queue gerektirmez. XeFG guide lease'in var olan daha uzun ömür kuralları korunmalı; yeni resampling'i fırsat bilip yaşam döngüsü değiştirilmemeli.

### Anlamlı regression doğrulamaları

* Yukarıdaki iki-yüzey örneği normal ve reversed depth'te aynı yüzey MV'sini üretmeli.
* !target, no-real-depth, flat-depth ve native1x koşullarında baseline bitleri korunmalı.
* Uniform motion'da depth edge olsa da output aynı uniform motion*gain olmalı.
* Eğik düzlemde sürekli depth ve affine motion: istenmeyen basamak/aliasing artışı ölçülmeli; bu bir negatif sahne.
* Nonuniform x/y upscale ve padding sentinel: doğru eksen gain, tam output coverage, padding'den donor alınmaması.
* Kaynak NR texture'larının hash/readback'i değişmemeli; yalnız motionFull output'u değişebilir. Color ve depthFull baseline ile aynı olmalı.
* Gerçek FG capture: ince direk, karakter çevresi, kayan çit; çarpanlar ayrı. Shader/gpu timestamp ölçülmeden ms veya FPS sözü yok.

## Projelerden gerçekten çıkanlar

| Kaynak ve sabitleme | Gerçek mekanizma / düzeltme | Bu projeye aktarılabilen | Aktarılamayan / negatif sonuç |
|---|---|---|---|
| Nukem9/dlssg-to-fsr3, `0e253f63c3c66ee7582406bfa3dec698df7ab2c1` | NGX resource+MV/depth/jitter/scale metadata'sını FFX'e çevirir; FFX Prepare üretir; eski DL2 HUD-less'ın yanlış resource / untonemapped olduğunu belirterek belirli kaynak için kullanmaz. Interpolation rectangle/format değişiminde context flush yapar. | Input semantiği/resource doğrulama; görüntü düzeltme iddialarını actual kaynakla kontrol etme. | FSR algoritması XeFG'nin içine kopyalanamaz. Oyun-özel HUD-less reddi bütün oyunlarda HUD protection'ı kapatmaya dönüştürülmemeli. |
| optiscaler/dlssg-to-fsr3, `38085655984a99318c6d7b83459b420861d0628a` | Yukarıdaki Nukem commit'ine göre tek ek commit; workflow, NoLoader paketleme, CMake ve isim/lisans dağıtım düzeni. Core FFInterpolator shader/algoritma farkı yok. | Bir ek paketleme/integration varyantı. | Ayrı yeni anti-ghosting motoru diye sunulamaz. |
| lzlrd/dlssg-to-fsr3, `4fc31b0da17cc7d7aad5582f40adf38f1d0a5093` | Karşılaştırma source/maindll kalite algoritması eklemedi: build flags + FidelityFX submodule fork/revision değişimi. | Alt SDK değişiklikleri ayrıca incelenirse anlamlı olabilir. | Fork adından daha iyi FG veya yeni mask yöntemleri çıkarılamaz; alt SDK farkı burada exhaustive incelenmedi. |
| AMD FidelityFX-SDK, `7539ae8b6568ad29ed78a753404351daf3b5cca7` | ReconstructAndDilate nearest-depth koordinatını seçer ve MV'yi **aynı koordinattan** alır; game-motion field depth/color önceliği ve iki disocclusion yönü ile sentezler. | Depth/MV'nin aynı yüzeye ait olması gerektiğine somut reference implementation; local resample kusuruyla doğrudan ilgili. | Genel nearest-camera dilation'ı bizim hedef-point yüzey resampling'ine kör uygulamak aynı işlem değildir. FFX özel mask/splat/repair XeFG API'sinde expose değil. |
| OptiScaler upstream fix `899cd37cb86ad66b3286320be7445f2521cc157e` | FSR-FG'ye özgü HUD-less mismatch fixup'ı Cyberpunk dışında Death Stranding2'ye de uygular; noisy/vignetted veya yanlış colormapped HUD-less için threshold farklıdır. | HUD-less isimli texture'ın gerçekten final postprocess/color-space eşleşmesi sağlaması gerektiğine somut kusur örneği. | Bu issue'deki “XeFG superior” yorumları genel kalite kanıtı değil. .01/.03 fark eşiklerini tüm oyunlara dayatmak false HUD detection yaratabilir. |
| AFMF2 official preview notes | High Search fast-motion consistency; Quality/Performance overhead tradeoff; engine dışı FG, DX11/12/Vulkan/OpenGL, sunum koşulları. | Aynı sayıdaki görüntü FPS'nin kalite veya latency kanıtı olmadığı; fast-motion testleri. | Core implementasyonu açık değil. AFMF'nin kapalı arama/AI optimizasyonunu elde ettiğimiz iddia edilemez. |
| LSFG official announcements | 3.1 border handling/UI detection/ghosting değişiklikleri; 2.2 over-detection azaltır; 2.3 performance UI detection'ı her4 kare yerine her kare yapar; flow scale motion input bilgisini azaltır. | HUD korumasının yanlış pozitifleri gerçek sahneyi dondurabilir; detection cadence ve source frame identity önemlidir. | “LSFG bunu çözdü, bizim shader'a aynı filtreyi ekleyelim” sonucuna ulaştıran core source yok. Yeni learned mask veya output replacement davranışı sırf release note'tan türetilemez. |

## NODIX-TECH/MFG-SUPER-MOTION: ek istenen proje

Sabitlenen commit: **65d80dec85644a1cda9288253d260516864a8936**.

Bu proje yalnız README olarak taranmadı: `Engine/msm_fg.h`, `Engine/lf_estimate_shader.h`, `Engine/xe_mfg.inl`, `Engine/lf_fg_still.inl`, `Engine/sm_rebuild.inl`, `Engine/sm_hud.h` ve thin-object araştırma notu okundu.

* `msm_fg.h::WarpMain`, yaklaşık1224–1260: bilinear karışmış hareket endpoint renklerini eşleştirmiyorsa dört ayrı komşu hareketinin her biriyle renk warp eder; renk katkılarını endpoint-fit/spatial weight ile birleştirir. **Vektörleri kör ortalamak yerine ayrı hareket hipotezlerinin görüntülerini değerlendiren gerçek motor kodu.** Bu, local ikinci resampling bulgusunu destekler; fakat kapalı XeFG'nin internal warping aşamasına eklenemez.
* `lf_estimate_shader.h` coarse-to-fine görüntü hareketi, zero-motion ve neighboring candidates, texture/confidence kullanır. Projedeki `.w` benzeri güvenin mutlak doğru motion olduğunu varsaymak yine uygun değil.
* `xe_mfg.inl` kendi motion texture'ıyla **flat .5 depth** kullanır, nominal camera; varsayılan CPU 6x4 hareket, opsiyonel GPU estimate. Bizde gerçek depth varken bu yaklaşıma dönmek bir iyileştirme kanıtı değil.
* `sm_hud.h` küçük ONNX modelini pair başına çalıştırır, generated-frame çıktılarını maskeyle en yakın gerçek endpoint'in HUD piksellerine çevirir. Source'taki GPU maliyet ve detection oranları **yazarın kendi ölçümü**, bağımsız bizim benchmark'ımız değil. Bu yolu taşımak learned model, output interception, format/alpha ve frame-time alignment çalışması ister; küçük adapter düzeltmesi değil.
* `SUPER-MOTION-POLES-20261008.md` ve `lf_fg_still/sm_rebuild`: önceki still-protection'ın bir endpoint'teki benzer rengi yanlış stationarity kanıtı sayarak hareket eden direği sildiğini belgeler. Düzeltme iki motion-aligned endpoint kanıtı gerektirir ve generated thin feature'ı unconditional endpoint-copy ile silmez. Not WARP shader fixture'larını anlatır; canlı iki capture'ın scene phase'leri farklı olduğundan karşılaştırmalı kalite sonucu olmadığını ayrıca kabul eder. Bu, “değişmeyen pikselleri koru” türü FG patch'lerin ciddi negatif transfer örneği.

Repo **source-available, PolyForm Strict**; serbestçe kopyalanabilir açık kaynak varsayımı yapılamaz. Kaynak kod kopyalanmadı. İncelenen davranışlar çalışma mekanizması/negatif örnek olarak kullanıldı.

## Birincil, sabitlenmiş bağlantılar

* Nukem core: https://github.com/Nukem9/dlssg-to-fsr3/blob/0e253f63c3c66ee7582406bfa3dec698df7ab2c1/source/maindll/FFFrameInterpolator.cpp
* Nukem FFX wrapper: https://github.com/Nukem9/dlssg-to-fsr3/blob/0e253f63c3c66ee7582406bfa3dec698df7ab2c1/source/maindll/FFInterpolator.cpp
* OptiScaler fork exact diff: https://github.com/optiscaler/dlssg-to-fsr3/compare/0e253f63c3c66ee7582406bfa3dec698df7ab2c1...38085655984a99318c6d7b83459b420861d0628a
* lzlrd compare: https://github.com/lzlrd/dlssg-to-fsr3/compare/0e253f63c3c66ee7582406bfa3dec698df7ab2c1...4fc31b0da17cc7d7aad5582f40adf38f1d0a5093
* AMD exact paired depth/MV implementation: https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/blob/7539ae8b6568ad29ed78a753404351daf3b5cca7/Kits/FidelityFX/framegeneration/fsr3/include/gpu/frameinterpolation/ffx_frameinterpolation_reconstruct_dilated_velocity_and_previous_depth.h
* OptiScaler mismatch fix commit: https://github.com/optiscaler/OptiScaler/commit/899cd37cb86ad66b3286320be7445f2521cc157e
* AFMF official notes: https://www.amd.com/en/resources/support-articles/release-notes/RN-RAD-WIN-AFMF2-TECH-Preview.html
* LSFG developer announcements: https://store.steampowered.com/news/?appids=993090&appgroupname=Lossless+Scaling+-+Integer+Scaling+for+Games&feed=steam_community_announcements
* NODIX motor: https://github.com/NODIX-TECH/MFG-SUPER-MOTION/blob/65d80dec85644a1cda9288253d260516864a8936/Engine/msm_fg.h
* NODIX XeFG input: https://github.com/NODIX-TECH/MFG-SUPER-MOTION/blob/65d80dec85644a1cda9288253d260516864a8936/Engine/xe_mfg.inl
* NODIX thin-object correction evidence: https://github.com/NODIX-TECH/MFG-SUPER-MOTION/blob/65d80dec85644a1cda9288253d260516864a8936/Engine/docs/research/SUPER-MOTION-POLES-20261008.md
* NODIX learned HUD: https://github.com/NODIX-TECH/MFG-SUPER-MOTION/blob/65d80dec85644a1cda9288253d260516864a8936/Engine/sm_hud.h
* NODIX license: https://github.com/NODIX-TECH/MFG-SUPER-MOTION/blob/65d80dec85644a1cda9288253d260516864a8936/LICENSE

Ürün kodu değiştirilmedi. Yeni FG kalite iddiası veya GPU maliyet tahmini üretilmedi. Yerel repro yalnız resampling matematiğinin tutarsızlığını gösteriyor.
