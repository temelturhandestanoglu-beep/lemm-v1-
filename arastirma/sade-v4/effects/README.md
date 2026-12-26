# Efekt dönüşünde iki geçişin sırası

**E1 elendi.** Geçmişin hiç kullanılamadığı karede yalnız 3,00 çıktısına taze katkının %10'unu RGB yönünde, kanal başına en çok 1/255 ekledim. Bu hesap sadece deneyde var. Ek görüntü okuması veya ikinci ağ çağrısı gerektirmese de 97.556 sentetik örneğin 3.230'unda hata büyüdü. Çıktı ayrıca 8 bite yuvarlandığında 2.355 örnek kötüleşti. İki sayımın örnekleri kısmen örtüşür. 2,00 kontrolünün tamamı değişmedi.

## Yöntem

Depo kökünden Python 3 ve NumPy ile çalıştırılır.

```sh
python3 arastirma/sade-v4/effects/recovery.py
```

[Sonuçlar](results.json) için kullanılan il.comp, pair_boost.glsl ve tests/fast217.comp özetlerini betik doğrular. 08e6440e kaynaklarındaki denklemlerin düz renk ve sıfır güven durumunu işlemcide, çift duyarlıkla hesaplar. Ekran kartı, eğitimli model, oyun, FP16 yuvarlaması, RenoDX son dönüşümü veya hız deneyi içermez. İki deneme işlevi Small ve Silver değildir.

- [il.comp](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp) içinde `pull_both` boş piramitte sıfır verir. `joined` içinde `area = used = 0`, eski yüzey yaşı sıfır, `still = 0` ve derinlik yoksa eksik katkı tam olarak `0.6 × fresh` olur. Ton biçimi ve ek derecelendirme kapalı. Hesapta 3,00 için `pair_strength` ve `pair_boost` sınırları uygulanır.
- [fast217.comp](../../../tests/fast217.comp) içindeki iki sabit, geçmişsiz deneme işlevi RGB kanalları 16–240 arasında 8'er artan 24.389 düz renkte kullanıldı. Referans aynı rengin iki geçişi oturmuş Sade çıktısı. Hata üç kanalın ortalama mutlak farkı, 255 üzerinden. Her dönüş sırası ve güç ayrı sınandı.
- A ilk geçiş, B ikinci geçiş. Tüm bölge güvenini kaybederse B de A gibi özgün girdiyi görür. Sonraki karede tam güven geri dönerken A önce hesaplandıysa B artık doğru girdiyi alır. B önce hesaplandıysa B'nin eski cevabı bir kare daha görünür. Bu, sabit ve pürüzsüz yüzeyde `fits = 1` varsayımıyla hesaplandı.

| 3,00 denemesi | İlk temiz kare V3 → E1 | İkinci temiz kare ikisinde de | İlk karede kötüleşen |
|---|---:|---:|---:|
| fast217, A önce | 3,259 → 2,750 | 0 | 0 |
| fast217, B önce | 2,839 → 2,364 | 1,305 | 581 |
| Alternatif, A önce | 4,443 → 3,956 | 0 | 971 |
| Alternatif, B önce | 4,370 → 3,912 | 2,552 | 1.678 |

En kötü artış alternatif işlevde B önceyken RGB (152, 224, 232) için 0,266 → 0,995. Ortalama kazanç bu gerilemeyi gizler. 8 bit sonuçlar ayrı uçlara yuvarlanabildiğinden ilk satırda bile 37 gerileme var.

## Ani ışık ve yüzey açılması

Testteki beyaz perde son kareden çekildiğinde düz renklerin 24.034'ünde, kırmızı perde çekildiğinde 23.281'inde tek başına renk kontrolü güveni sıfıra indiriyor. 5 × 5 bulanıklık düz rengi değiştirmiyor. 16 ve 240 kodlu tek piksellik satranç dokusunda ise iki renkte de güven sıfırlanıyor. Bunlar üst üste gelen başka ret koşullarını saymayan ayrı kontroller.

Güvenin sıfır olması ışık değişimini tek başına ayırt edemez. Derinliksiz, iki yanında güvenilir duvar olan dikey bir açılmada, altıncı seviyenin iki yatay 64 piksellik hücresi de tamamen boş kalabilir. Ekran sınırından uzakta 64 hizanın ortalamasında W piksel genişliğin `max(W−127, 0) / W` kadarı bu koşulu sağlar. Stres örneğinde saniyede 7.680 piksel harekette 30, 60 ve 90 kaynak FPS için sırasıyla %50,39, %0,78 ve %0 çıkar. Bunlar ideal geometri oranlarıdır, oyunda karşılaşma oranı veya FPS ölçümü değildir.

[2.1.20 efekt testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/6ae68c727767bcddfbc438fad6bc8ded5e8aedf6/tests/sade217.cpp#L24) 4 ve 5. kareye efekt ekliyor. İlk temiz kare 6. kare. [Sıra hesabına](../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp#L2745-L2747) göre hareket verisinin sürdüğü kesintisiz akışta bu A'ya denk geliyor. B dönüşünü de sınamak için aynı iki karelik efekti 3 ve 4. karelere taşıyıp ilk altı temiz kareyi ayrı ölçmek gerekir. Hareket kaybının sıfırlamaya yol açtığı yol ayrıca sınanmalı.
