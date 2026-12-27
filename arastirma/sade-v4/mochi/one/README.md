# 1,00 için güncel ağ yanıtını tek pikselde taşıma

**İlk temiz kare ile sonraki adım ayrı sorunlar.** Eski iki vekil işlevin altı hareket örneğinde de Lilt ilk temiz karede Chime'dan daha yakın çıktı. İkinci işlevin düz yüzeylerinde üç yöntemin de her merkezinde sonraki kareye geçerken en az bir kanal bir koddan fazla oynadı. Aşağıda arşivdeki alanlarla yapılan CPU incelemesi ve derleme kaydı var. Bu çalışma gerçek Small veya Silver ölçümü, oyun sonucu ya da yayın kararı içermiyor.

## Önceki denemeler neyi dışarıda bırakıyor?

- [Otomatik tek geçiş](../../one/RESULT.md) sabit güçte doğrudan denetimi tuttu. Yoğun güç değişiminde her vekil işlevde 432 karenin 62'sinde fazladan çağrı, toplamda 163 ek sıfırlama görüldü.
- [Önceki sınavlarda](../../README.md) C ve E'nin **her biri** düz stilde ışık açıkken 3.550, ilk temiz karede 1.700 kanal değerini tek geçişten uzaklaştırdı. H ve I merkezdeki girdi eşliğini aradı. I için yeni örneklerde bu sayılar 765 ve 75 oldu. Çözünürlükler farklı.
- [J ve K](../../area/PLAN.md) grup belleğindeki dokuz değeri de kullandı. İki işlevin 512 × 288 denetimlerinde K için gerilemeler 1.323 ve 274 kanal, J için sıfırdı. [640 × 360 sınavında](../../confirm/PLAN.md) J'nin yalnız bir ucu değişen kenarlarda kötüleştirdiği 17.858 + 16.587 = **34.445** kanalın tamamı 16 piksel sınırındaydı. Bir kenar iki komşu pikseli paylaşabilir. Bunlar bağımsız olay sayıları değildir.
- [Yönlendirici](../../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp) iki geçişte gücü 2,00 çevresinde ofset olarak verir. Spar, Keel ve Sill'in olağan 1,00 yolunda ofset −1 olduğundan `pair_strength(first,o,-1,1)` kırpılmış ilk derecelendirmeyi verir. Keel'in ek hesabı +1'deki `goT` yolunda, Sill'inki pozitif ofsette. Dolayısıyla 1,00 gösterim kuralı ortak. Buradan son ikililerin veya çıktıların bayt eşliği çıkarılamaz.

[one.json](one.json) içinde doğrudan yol, J ve K sayılarının yeniden okunmuş toplamları ve günlük özetleri bulunuyor. C, E, H ve I için yukarıda bağlanan önceki sonuçlar kullanıldı.

## Üç hipotez

X ekrandaki kaynak, I o anda ağa verilen piksel, R o çağrının yanıtı. İki yuvada da `e = I − X`, `f = R − I`. Önceki geçişin yanlış rengi I'ya girmişse R'yi doğrudan göstermek bu rengi taşır. Chime güncel artımı tam olarak X'e taşır. Doygunluğa giden bir dönüşümün artımı ikinci uygulamada küçülebilir. Swell ve Lilt bu durumda aynı yönlü fazla öncülü, büyütme için sınırlı bir ipucu sayar.

| Ad | Derecelendirme öncesi Y = R − e + g f |
|---|---|
| Chime | g = 0 |
| Swell | g = 2 max(0, f·(e−f)) / (‖e‖² + ‖f‖² + 3/255²), üç kanal için ortak |
| Lilt | gⱼ = 2 max(0, fⱼ(eⱼ−fⱼ)) / (eⱼ² + fⱼ² + 1/255²), her kanal ayrı |

I = X iken üçü de R'yi, R = I iken X'i verir. f sıfırdan farklıysa r = ‖e‖/‖f‖ için Cauchy eşitsizliğinden g ≤ 2 max(0,r−1)/(r²+1) ≤ √2−1 bulunur. Üst zarf r = 1+√2'de en büyüktür. Lilt için aynı ispat kanal başına mutlak değerle geçerli. Böylece reel hesapta derecelendirme ve kırpma öncesinde her güncel artım 1 ile √2 arasında bir çarpan alır. Bu sınır bilinmeyen temiz artıma veya işlenmiş çıkışa göre güç garantisi vermez. Lilt renk yönünü değiştirebilir.

Sill kaynak özetine bağlı [üretici](one_shader.py) her yuvada mevcut `into` değerini korur. İki geçişin yalnız negatif ofsetli gösteriminde `U=clamp(post(0,X,Y))` elde edilir. Güç p için U ile mevcut kırpılmış iki geçiş ucu arasında p−1 ağırlığıyla doğrusal geçiş yapılır. 1,00'da yalnız U gösterilir. 1,00 ile 2,00 arasındaki tüm ara ayarlar ve derecelendirmeli stil de etkilenebilir. Başka yönteme çağrı, sahneye özel karar, faz değişimi, ağ girdisi veya geçmiş yazımı eklenmedi. Yeni `post` ve aritmetik işlem maliyeti gerçek makinede ölçülmeli.

## CPU ölçümleri

[Phase25 gözlemi](../../odak/PHASEOBS.md) daha önceki 3,00 vekil çalışmalarının 384 × 216 X, I, R ve yuva kayıtlarını içerir. [Betik](one_study.py) iki ham dosyanın ve alanların SHA-256 özetlerini doğrular. 1,00 formüllerini bu hazır alanlara uygular. İlk açık yaşta olaylı piksel için hedef, aynı kaynak renginin örtücüsüz eşinde I = X olan 6. karedeki birinci yuva yanıtıdır. Bu yanıtın 2, 4, 8 ve 10. karelerde de aynı olduğu doğrulanır. Hedef adaya verilmez. Düz stil için kırpma, FP16 ve sonra 255 ile çarpıp en yakın çifte yuvarlama uygulanır. Gerçek son işleme zinciri ayrıca ölçülmelidir.

| Vekil / sahne | Merkez | Chime | Swell | Lilt |
|---|---:|---:|---:|---:|
| base düz 30 | 11.172 | 0,2995 | 0,3219 | 0,1320 |
| base düz 60 | 4.746 | 0,2784 | 0,3406 | 0,0846 |
| base koyu 30 | 11.172 | 0,3924 | 0,3422 | 0,2475 |
| alt düz 30 | 11.172 | 0,7475 | 0,5017 | 0,4628 |
| alt düz 60 | 4.746 | 0,6910 | 0,4897 | 0,4469 |
| alt koyu 30 | 11.172 | 0,7709 | 0,6236 | 0,5976 |
| base ve alt koyu ışık, her biri | 77.044 | 0 | 0 | 0 |

Tablo ilk açık yaşta kanal başına mutlak kod farkıdır (`first.absolute / (3 × n)`). Hatanın tümü ikinci yuvada. Koyu ışık ilk yaşta birinci yuvaya denk gelir. İkinci yaşa geçişte bir kodu aşan merkez sayıları base ışıkta Chime 77.031, Lilt 1.270 ve alt ışıkta sırasıyla 75.179, 66.593. Bu sayım doğrudan iki görüntü arasındadır. V3'e göre yeni hata ölçüsü içermez.

- Aynı yaşta olaysız eşin de aynı formülle işlenmesine göre `paired` farkı base koyu 30'da Chime'dan Lilt'e 0,1565 → 0,1697 yükseldi, alt koyu 30'da 0,3435 → 0,2520 düştü.
- İlk yaş hatasının aynı anda açılan yatay ve dikey komşular arasındaki farkı alt koyu 30'da 16 piksel sınırında 0,2085 → 0,2844, içte 0,1990 → 0,2540 oldu. Doku ve sınır konumları bağımsız seçilmedi. Girişin kendisindeki farklılıklar da bu ölçüye girer.
- Ayrı, indirgenmiş J örneğinde x = 32…63 için merkez düzeyi 6'nın yerel iki hücresi boş. Yalnız 2. sütunda destek var. Grubun üç sütunluk penceresi x = 48'de bu desteği kapsıyor. Eş X,I,R ile boş yerde tam, diğer yerde 0,6 artım kullanıldığında 47→48 en büyük farkı 10 kod. Üç yeni tek piksel hesabında sıfır. Bu örnek J'nin tamamını veya farklı girişlerle oluşan çizgileri ölçmüyor.

### Küçük ton karşı örneği

Tohum 40, 16.384 piksel, kaynak kanalları 16…239 kod, d kanalda ±2 kod içinde. FP16 girdiyle R(I) = FP16(I + d + s(I−X)), hedef X + d. Tablodaki sayılar 49.152 kanalın **mutlak kod farkları toplamı**. I sütunu FP16 öncesini gösterir.

| I | s | Chime | Swell | Lilt |
|---|---:|---:|---:|---:|
| X | 0 | 0 | 0 | 0 |
| X+d | 0 | 7 | 7 | 5 |
| X+d | −0,25 | 15.776 | 7.059 | 7.086 |
| X+d | +0,25 | 10.337 | 10.337 | 10.337 |
| X+2d | 0 | 25 | 15.967 | 15.710 |

Her pikselde rastgele bir I kanalını FP16 öncesi bir kod artırınca testte bir kodu aşan çıkış adımı olmadı. Buna rağmen son satırda yanlış öncül büyütülüyor. Aynı X,I,R için I çevresinden farklı eğimlerle geçen iki dönüşüm X'te farklı yanıt verebilir. Bu sebeple Chime'ın parametresiz aktarımı ve Lilt'in büyütmesi, sabit 1,00'da gerçek ağın birinci geçiş kontrolüne, iki yuva arasındaki değişime ve küçük ton farklarına karşı ayrı sınanmalı.

## Tekrar

Bu dizinde NumPy, glslangValidator, spirv-val ve sabit özel kaynaklar gerekir. Aşağıdaki yollar kullanılan çalışma alanına aittir. Son komutlar yalnız yeni bir dizine derler. [Derleme özeti](build.json) her adayın kaynak, standart ve kapalı derecelendirme SPIR-V özetini içerir. 41 destek dosyası ayrıca sabit özetle korunur.

```bash
source /workspace/scratch/env.sh
W=/workspace/scratch/mochi40
export TMPDIR="$W/one"
taskset -c 0 nice -n 15 python3 -B -m unittest -v test_one
taskset -c 0 nice -n 15 python3 -B one_study.py /workspace/scratch/phase25
taskset -c 0 nice -n 15 python3 -B one_shader.py /workspace/scratch/sill39/sill/v.comp \
  "$W/assets/small/dlssnr-amd/shaders/renodx" "$W/one/rebuild"
cmp build.json "$W/one/rebuild/record.json"
```

Dokuz test ve sekiz koşulun kayıt karşılaştırması geçti. Altı SPIR-V modülü Vulkan 1.3 için statik doğrulamadan geçti. Standart sürümlerde Sill ve üç aday için statik sayım aynı kaldı. Her birinde 102 OpImageRead, 71 OpImageFetch, 47 OpImageWrite ve 18 OpControlBarrier var. Bu sayımlar çalıştırılan komut adedi, hız veya görünür kalite ölçmüyor.
