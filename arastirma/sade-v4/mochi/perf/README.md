# Normal kare ve sıfırlama için SPIR-V maliyet incelemesi

Bu kayıt Sade gösterim kodunun **statik işlem yerlerini** karşılaştırır. Betik hiçbir ağ, Vulkan aygıtı veya sürücü başlatmaz. İşlem yeri, SPIR-V içinde bir komutun göründüğü bir konumdur. Bir yer döngüde birçok defa çalışabilir, koşul arkasında hiç çalışmayabilir. Vektör komutu ve nokta çarpımı tek yer sayılır. Toplamlar çevrim, bant genişliği, güç tüketimi, FPS veya gecikme tahmini vermez.

## Gerçek çağrı sırası

[Çekirdek](../../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp) satır 743–752, 988–1009 ve 2650–2794 ile [özel çalıştırıcının](../batch/build.json) kaynak özetleri esas alındı. Kare 320 × 320 SDR RGBA8, iki geçiş, ön işleme, derinlik, hata ayıklama ve stil kapalı, hareket vektörleri ve varsayılan örtü denetimleri açık. Çizgili ve boş eşte bu program sırası ortak, piksel dalları farklı olabilir.

| Durum | Sade shader'ında çağrılan adımlar | Ağ çağrısı | Sade iş grubu |
|---|---|---:|---:|
| Sıfırlama | Yuva 0 için 0 ve 1, sonra yuva 1 için 0 ve 1 | 2 | 1.600 |
| Normal | Etkin yuvada 0, 6, 4, ağdan sonra 2 ve 1 | 1 | 1.226 |

16 × 16 iş parçacığı. 0, 4 ve 1 için 400'er, 6 için 1, 2 için 25 grup. Adım 3 yalnız ana programda tampon seçimini değiştirir. Derinlik için ilk karedeki düz kılavuzu oluşturan adım 5 ayrı genel IL programındadır. Tablo başka shader'ları ve ağın iç adımlarını kapsamaz. Sekiz karede normal sıra 1, 0, 1, 0, 1, 0, 1 olduğunda gösterim **her iki yuvada eşit sıklıkta değildir**. İş grubu adedini statik işlem adediyle çarpmıyoruz.

## İki farklı inceleme

1. [Betik](cost.py) standart ve kapalı derecelendirme dosyalarını SHA-256 ile [eski çiftlere](../build.py), [yeni kayıtlara](../pairs41.json) ve ilgili [1,00](../one/build.json), [2,00](../two/shader.json), [3,00](../three/build.json) belgelerine bağlar. Önceki Spar, Pergel ve Simetri tam modül sayılarını doğrudan alır. Düz stilin seçtiği standart SPIR-V için `SpecId 0` adım ve `SpecId 1` blok genişliği sabitlenir. Erişilemeyen kod ayıklanır. `pipelines` alanı kademelerin ayrı sayımıdır. 2. adım için 1.440 piksel ve üstü genişlikteki 16'lık blok da ayrıca kayıtlı. Yuva ve güç burada değişken kalır.
2. Yalnız 1. adımın hangi hesapları taşıyabildiğini incelemek için ikinci, varsayımsal bir sadeleştirme yapılır. Bellekteki SPIR-V kopyasında push constant bloğunun 32, 36, 40, 44 ve 76 bayt konumları denetlenir. Bunlardan doğrudan okunan skaler değerler adım 1, yuva, iki geçiş, bayraklar ve güç−2 sabitleriyle değiştirilir. Sıfırlama bayrakları `0x10000000`, normal bayraklar `0x10013040`. Yardımcı işlevler çağrı yerlerinde açılır, sabitler yayılır ve ölü dallar yeniden temizlenir. Kalan işlev çağrısı varsa deney durur. Her geçici modül `spirv-val` ile doğrulanır. Diskteki ikili değişmez.

İkinci sayımdaki sabitlerin tamamı sürücüye derleme anında verilmez. Paylaşımlı bellek sayıları Workgroup işaretçisinden açık OpLoad ve OpStore yerleridir. Atomikler ayrıdır. Görüntü okumaları OpImageRead, getirmeler OpImageFetch olarak tutulur. Aritmetik sütunu yalnız OpFAdd, OpFSub, OpFMul, OpFDiv, OpFNegate, OpVectorTimesScalar ve OpDot toplamıdır. Örneğin ters karekök işlemi ayrıca OpExtInst içinde kalır. İki sayımın toplamları doğrudan kıyaslanamaz.

## Ölçülen farklar

**Yalnız gösterim adımında fark bulundu.** 11 yöntemin 0, 2, 4 ve 6 adımlarındaki sayılmış komut türlerinin tamamı V3 ile eşit çıktı. Bu sonuç 2. adımın iki blok genişliğinde de geçerli. Sayım eşliği aynı makine kodu garantisi vermez.

Tabloda ilk sayısal sütun adım 1'in sabit güç seçilmeden önceki aritmetik yerlerini, sonraki sütunlar sabitlenmiş gösterim incelemesini verir. Tüm eğik çizgilerde sıra yuva 0 / yuva 1. Normal karede yalnız biri, sıfırlamada ikisi de çalışır. Okuma, paylaşım ve dal sütunları yalnız normal kare içindir.

| Güç ve yöntem | Genel adım 1 | Normal aritmetik | Sıfırlama aritmetik | Görüntü okuma | Paylaşımlı yük | Koşullu dal |
|---|---:|---:|---:|---:|---:|---:|
| 1,00 V3 | 457 | 319/319 | 87/87 | 49/55 | 40/40 | 78/78 |
| Chime | 918 | 328/328 | 93/93 | 49/55 | 40/40 | 81/81 |
| Swell | 928 | 338/338 | 103/103 | 49/55 | 40/40 | 81/81 |
| Lilt | 928 | 338/338 | 103/103 | 49/55 | 40/40 | 81/81 |
| 2,00 V3 | 457 | 321/321 | 88/88 | 49/55 | 40/40 | 78/78 |
| Aralık | 169 | 76/76 | 3/3 | 21/26 | 20/20 | 28/28 |
| Rota | 142 | 41/41 | 3/3 | 21/26 | 13/13 | 26/26 |
| 3,00 V3 | 457 | 354/354 | 121/121 | 49/55 | 48/48 | 79/79 |
| Spar | 908 | 763/798 | 407/410 | 49/55 | 75/78 | 149/151 |
| Keel | 917 | 772/807 | 407/410 | 49/55 | 76/79 | 150/152 |
| Sill | 930 | 785/820 | 407/410 | 49/55 | 76/79 | 153/155 |
| Pergel | 596 | 483/515 | 133/133 | 49/55 | 71/74 | 142/144 |
| Simetri | 592 | 466/498 | 117/117 | 49/55 | 71/74 | 142/144 |

- **1,00.** Chime'ın genel adımı Sill'in güçlü seçeneklerini de içeriyor. Gücü sabitleyince V3'e göre normalde 9, sıfırlamada yuva başına 6 ek aritmetik yeri kalıyor. Çarpanı sıfır olan ifadeleri koruyabilen derleyici bu sayılara etki edebilir. Swell ve Lilt'in toplamları aynı. Normal yuva 1'de Lilt'in üç nokta çarpımı eksik ve üç çarpma yeri fazla.
- **2,00.** Aralık ve Rota'da sıfırlama sırasında grup yolu kapalı. Yuva başına dört görüntü okuma yeri kalıyor. Normal karede Aralık'ın [sekiz komşuyu dolaşan döngüsü](../two/display.glsl) girdiye göre farklı sayıda işlem yapabilir. Rota'dan 35 fazla aritmetik ve yedi fazla paylaşımlı yük yeri içeriyor. Daha küçük bir genel programın gerçek kare süresinde ne getireceği buradan belirlenemez.
- **3,00.** [Önceki tam modül ölçümünde](../three/README.md) Spar'a göre Pergel ve Simetri'nin görüntü okuması 102'den 100'e iniyordu. Normal yolda üçünde de 49/55 yer var. Sıfırlamada ise Spar ve V3'te 31/31, Pergel ve Simetri'de 27/27. Bu iki adayın normal karesinde Spar'a göre daha az aritmetik yeri kalmasına rağmen V3'e göre fazladan 23/26 paylaşımlı yük ve 63/65 koşullu dal yeri bulunuyor. Donanım ölçümünde bu yüzden düz yüzey, açılan örtü kenarı ve sıfırlama ayrı incelenmeli.

[Sayısal kayıt](cost.json) geçerli güçte V3 farklarını `display_delta` ve `pipeline_delta` altında tutar. Farkı sıfır olan anahtarlar atlanır. Yalnız mevcut koşullarda kullanılan standart programın yolları ayrıldı. Kapalı stil sürümü için kimlik denetlendi. Yeni bir gerçek ağ ölçümü, zamanlama eşiği veya kabul kararı üretilmedi.

## Tekrar

Dondurulmuş shader dizinleri ve SPIRV-Tools 2025.1 gerekir. Dosya özetleri, kullanılan araçlar ve optimizasyon sırası sayısal kayıtta. İkinci komut mevcut sonucu baştan hesaplayarak doğrular. İlk kayıt için kullanılan `--write` yalnız dosya henüz yoksa yazabilir.

```bash
cd /workspace/sade/arastirma/sade-v4/mochi/perf
source /workspace/scratch/env.sh
taskset -c 0 nice -n 12 python3 -B -m unittest -v test_cost
taskset -c 0 nice -n 12 python3 -B cost.py /workspace/scratch/mochi40
```

Altı CPU testi geçti. Ayrı disassembly ile komut kodları, tek konum kaydırılmış sahte push alanının reddi, çalışma çizelgesi, bellek içi dönüşümde kaynağın değişmemesi ve kayıt farklarının bütün satırlarda tersine doğrulanması sınandı.
