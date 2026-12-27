# Drift · Duruşta açılan sıcak çizgi, 3,00

**Pinion ilk açık karede kırmızıyı gereğinden az düşürüyor.** Alt ağ, `exact/early`, dünya (221,159), ekran (197,159), sıra 11966. 11 → 12. karelerde olay−temiz eş farkının hareket enerjisi Pinion’da 273, V3’te 1 kod². +272, bu koşulun sıcak çizgisinde en büyük tek adım kaybı. Koyu alanlar bu karşılaştırmanın dışında.

Kamera 9. karede durmuş. 10. karede arka çubuk merkezde (28,162,194), hareketi (+9,+2). 11. kareden itibaren iki giriş de (252,203,164), zemin hareketi (0,0). Bu konumda hareket rehberi değiştirilmemiş.

|Yöntem|Olay RGB8, kare 11 → 12 → 13|Sabit temiz eş|İlk iki adım, kod²|
|---|---|---|---|
|V3|233,233,192 → 234,233,192 → 236,230,192|236,230,192|1 ve 13|
|Echo|227,235,190 → 230,235,192 → 231,232,191|231,232,191|13 ve 11|
|Tenon, Shuttle, Pinion|246,231,193 → 230,235,192 → 231,232,191|231,232,191|273 ve 11|

## İlk açılmada neden kırmızı kalıyor?

11. karede ikinci yuva çalışıyor. Geçmiş geçersiz, `g_new=1`, `v4_gap=0`, merkez güveni sıfır, kullanılan pay 0,000262. Yerel parlak tepe koşulu `crest26` doğru, düz renk koşulu yanlış. Eş aramasında denenen 16 ofsetin hiçbirinde aynı renk yok. Bu nedenle merkezin ikinci geçiş gözleminden iki katkı da tahmin ediliyor. Temiz akışta merkez geçmişi geçerli, `goT=0`.

|11. kare, kırmızı kod birimi|Olay|Temiz eş|
|---|---:|---:|
|Merkez X|251,887|251,887|
|İkinci ağ girdisi I|236,074|244,417|
|Taze katkı F|−10,583|−8,716|
|İlk kullanılan katkı|−1,859|−7,471|
|İlk ara görüntü|250,028|244,417|
|İkinci kullanılan katkı|−2,946|−8,716|
|İkinci ara görüntü|247,081|235,701|
|Gösterim, saklama öncesi|246,071|231,517|

Birim aralıkta `v(z)=z(1−z)+1/255²`. Gözlemin kırmızı kazancı `F/v(I)=−0,603907`. İlk taşımanın çarpanı `v(X)/v(I)=0,175675`, ikinci taşımanın çarpanı `v(ilk)/v(I)=0,278403`. X üst uca I’den çok daha yakın. İki kez küçültülen negatif katkı kırmızıyı yeterince düşürmüyor. Hiçbir kanal ortak korumayı tetiklemiyor, I tam uçta olmadığı için Pinion’ın kanal koruması da devreye girmiyor.

12. karede ilk katkı yeni ölçülüyor ve temiz eşteki −7,471 ile aynı. Diğer katkı önceki taze gözlemi taşıyor. Geçmiş geçerli ve `goT=0`. Duvar sonrası gösterim hesabı (230,234,192), merkez düzeltmesi sonrası (230,235,192). 13. karede iki merkez katkısı da temiz eşle örtüşüyor. İlk adımdaki artık değişimi (−16,+4,−1). Enerjinin 256/273’ü kırmızı kanaldan geliyor.

## Yerel karşı hesap

Yalnız ilk açık yaştaki gösterim tanı şeridinde, güven ve eş bulunmayan ikinci yuva tepe yolunda, kırmızı için taşıma yerine doğrudan F kullanıldı. İlk katkı değiştiğinde sonraki taşımanın hedefi yeni ilk görüntü. Sonuçlar gerçek gösterime veya geçmişe geri yazılmadı. Özgün ikinci yaş ve temiz eş aynı kaldı.

|Kırmızıda F kullanılan aşama|İlk RGB8|Hedef enerji|11. karede açılan 14 çizgi merkezi toplamı|
|---|---|---:|---:|
|Özgün Pinion|246,231,193|273|2.899|
|Yalnız ilk|229,230,192|26|1.103|
|Yalnız ikinci|239,231,193|98|1.247|
|İkisi|226,230,192|41|1.423|

Bu karede açılan 14 çizgi merkezinin tamamında ilk taşıma çarpanı 0,176–0,237. İlk karşı hesap 14’ünün de adımını iyileştirdi. İlk yaş renk hata kareleri toplamı 3.183’ten 141’e indi. Ancak aynı 14 merkezin ilk hareketi V3’te 68, Echo’da 159. Sadece ilk kırmızı katkıyı değiştirmek kalan farkı kapatmıyor. Duvar ve taşıma öncesi merkez çiftini olduğu gibi göstermek de 12/14 noktada adımı kötüleştirdi.

## Kapsam ve karşı örnek arama

Özgün kayıtta 405 çizgi merkezi var. İlk duruş karesinden **sonra** açılan 244 merkezin 102’si tek kare numarasında açılıyor. İlk adım Pinion’da bu 102 noktada 20.562, V3’te 833. Çift karede açılan 142 noktada karşılıklar 5.668 ile 801.

İç iz 11. karenin 14 çizgi merkeziyle sınırlı tutulmadı. Aynı koşu içinde duruştan sonraki diğer tek karelerden ilk Pinion adımı en yüksek 12, çift karelerden en yüksek 16 merkez de izlendi. Bu 42 merkezin hepsinde ilk yaşta tepe yolu ve eş araması var, aynı renkte denenen komşu yok. İlk kırmızı karşı hesabı seçilmiş 12 tek kare örneğinde hareketi 2.887’den 952’ye düşürüyor. Çift karede ilk katkı zaten ölçüldüğünden bu karşı hesap uygulanmıyor. Yüksek hata örnekleri sonradan seçildi. Sayılar yeni bir yöntemin kabul ölçüsü değildir.

Geometriye ayrıca bakıldığında (±2,±1) ve (±1,±2) yönlerinde 14 merkezin hepsinde aynı renkli en az bir açık komşu var. Önceki karede de açık komşusu olan yalnız 5 merkez var. Üç kare üst üste aynı renk açık komşu hiçbirinde bulunmuyor. 244 geç açılmada bu üç sayı 244, 61, 4. Görünürlük tek başına güvenilir çift kanıtı sağlamaz. Yeni bir komşu yolu yürütülmedi.

## Tekrar ve sınırlar

[Betik](wiretrace35.py) açılmış [ilk kayıt](evidence/drift31_record.json), [puan](evidence/drift31_score.json), girdi, yöntem, kaynak, orijinal SPIR-V ve ham alt ağ özetlerini denetler. [İlk puan bağlama düzeltmesi](DRIFTFIX34.md) ölçüleri değiştirmemiştir. Vulkan yalnız Pinion’ın tek koşulunda 2 × 24 kare çalıştı. llvmpipe LLVM 20.1.2 üzerinde `Answer` çıkışının 6–33. satırlarına `floatBitsToUint` ile ek iz yazıldı. İlk kayıt merkezleri y ≥ 36. Dünya hizalamasında şerit de kamera kadar kaydığından okuma adresleri buna göre düzeltildi.

16.402 merkez × 6 yaş × 2 akış × 3 kanal, toplam **590.472 bayt** ilk Pinion kaydıyla aynı. SHA-256 `83cb191b5a2fc63739436142197b51a0b7b9d8d1b2e211eb44c402bd0661374b`. [Kanıtta](evidence/wiretrace35.json) `records[0]` hedef, `match_count` aynı renk, ardından güven ve yaş sınırlarını geçen komşu sayılarıdır. `guard_first`, `guard_second`, `guard` yukarıdaki kırmızı karşı hesaplarıdır. `v4_twice` iki akışta da tüm kanalları değiştirir, temiz eşi korumadığı için tabloya katılmadı.

`odak` dizininden [altı test](test_wiretrace35.py) ve geçici izin tekrar denetimi

```sh
source /workspace/scratch/env.sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
taskset -c 4 python3 -B -m unittest -v test_wiretrace35.py
taskset -c 4 python3 -B wiretrace35.py --reuse /workspace/scratch/wiretrace35/tmp8xvban4m
```

Aynı ortamda yeni geçici çekim ve mevcut kayıtla karşılaştırma

```sh
export L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1
taskset -c 4 python3 -B wiretrace35.py
```

Kaynaklar `/workspace/scratch/drift31a/run` ve `/workspace/scratch/pinion31/pinion` dizinlerinde. Yeni çalışma `/workspace/scratch/wiretrace35` altında kalır. `--out` yalnız yeni bir dosya açar.
