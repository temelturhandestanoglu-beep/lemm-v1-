# 38. seri · Davit ile Spar’ın aynı gösterimde sınanması

**Keel38, 52 açık geliştirme koşulunda Davit’in, ayrı 12 Drift tekrarında Spar’ın RGB8 sonuçlarını korudu.** Bilge ve Gunwale, en yüksek piksel hareket enerjisini düşürdü. Ancak 52 koşulun ağırlıklı üç hatası da Keel38’den yüksek kaldı. İki yöntem de daha çok renk sıçraması ve taşma üretti. V3 kullanımda kalıyor.

[Ön kayıt](KEEL38-PLAN.md) · [Kod](keel38.py) · [İlk 44](evidence/keel38_44.json) · [52 koşul](evidence/keel38_review.json) · [Drift 12](evidence/drift38a_review.json) · [Statik maliyet](evidence/keel38cost.json)

## 52 açık koşul

Güç 3,00. Yerel yazılımsal Vulkan ve iki vekil ağ (`base`, `alt`). İlk sekiz alan, 12 kamera, 16 Saçak, sekiz Fener ve sekiz Harbor koşulunda toplam 613.080 merkez, her merkezde altı yaş ve beş geçiş ölçüldü. Her yöntem kendi örtücülü ve temiz çıktısının farkıyla puanlandı. İz MAE, dalga zamansal RGB RMS, renk iki karşıt bileşenin RMS değeri. Düşük hata daha iyi. Tepe tek pikselin en büyük hareket enerjisi, birim kod².

| Yöntem | İz | Dalga | Renk | Yeni renk adımı | Yeni taşma | Tepe |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 0,766915 | 1,239709 | 1,639124 | — | — | 2.225 |
| Davit | 0,221645 | 0,848618 | 0,919873 | 17.188 | 5.606 | 1.337 |
| Spar | 0,221650 | 0,848673 | 0,919962 | 17.188 | 5.606 | 1.337 |
| Keel38 | 0,221645 | 0,848618 | 0,919873 | 17.188 | 5.606 | 1.337 |
| Bilge | 0,223744 | 0,855915 | 0,932909 | 17.346 | 5.723 | 747 |
| Gunwale | 0,223744 | 0,855915 | 0,932909 | 17.346 | 5.723 | 747 |

Üç yeni yöntemin her birinde üç ana koşul ortalamasından herhangi birinin V3’ü aştığı koşul sayısı 0/52. Buna rağmen V3’ün renk bileşenlerinin sabit kaldığı geçişlerde bir kodu aşan yeni adımlar ve 3×3 temiz çevrenin parlaklık aralığından bir kodu aşan yeni taşmalar var.

- **Keel38** Davit’in düz yüzey ve Spar’ın parlak tepe işlemini tek programda kullanıyor. İlk geçerli eksen komşusunu alıyor. [Davit](evidence/mast35_review.json) ile 52, [Spar](evidence/spar36_review.json) ile 48 koşulun hizalanmış çıktı SHA-256’ları eşleşti. Spar’a göre enerji farkı Saçak’ta dört geçişte toplam 856 kod² kazanç ve ikisinde 2 kod² kayıp. Yeni renk adımı konumları ve temiz çıktılar değişmedi.
- **Bilge** merkez uyumu yarım kodu geçmeyen ilk komşuyu, **Gunwale** bu koşulu sağlayan en düşük hatalı komşuyu alıyor. 52 koşulda bu ikisinin hizalanmış RGB8 özetleri aynı. Farklı programların bütün girdilerde aynı davranacağı sonucu çıkarılamaz. Her biri Spar’a göre 6.173 geçişte 57.894 kod² kazandı ve 11.282 geçişte 171.422 kod² kaybetti. 499 renk adımı giderildi, 657 yeni adım eklendi.

## Ortalamaların gizlediği uçlar

Keel38’in en yüksek hareket enerjisi Saçak’ta `alt/warm_near/jitter_offset`, (259,82), kare 2, yaş 2’de 1.337 kod². V3 aynı yerde 10. Bilge ve Gunwale’in Saçak tepesi 401. Bu ikisinin en yüksek değeri Harbor’da `alt/beam/fps48`, (211,152), kare 16, yaş 2’de 747. V3 aynı yerde 216.

Üçünün en yüksek 5×5 hareket toplamı Fener’de `alt/flare/fps30`, (224,121), kare 7’de 6.292 kod². V3 aynı yamada 5.196. En yüksek kare ortalamasına sahip kamera örneği `alt/inlay/counter`, kare 5. Aynı 2.043 merkezde hareket toplamı V3’te 53.934, Keel38’de 54.223, Bilge ve Gunwale’de 54.562.

[Harbor 38a](evidence/harbor38a_score.json) gölge altında 24 kare/sn’de ayrıca incelendi. [Dokuz merkezdeki iç değerler](BRAKEPROBE40.md) güvenin geri dönmesiyle iki katkının aynı anda yenilenmediğini gösterdi. Yalnız bu iki koşulda Spar ve Keel38’in 1.216.080 çıktı baytı aynı. Koyu ve giriş rengi değişmeyen frenlerdeki 1.682 renk adımının 1.509’u 3 → 4 geçişinde.

## Ayrı Drift tekrarı

12 koşul ve 196.824 merkez. Bu sahne önceki açılışından sonra geliştirme verisi olarak kullanıldı. Yöntem, çekim ve puan özetleri [Drift kaydına](evidence/drift38a_review.json) uyuyor. Üç yeni yöntem ile [Spar](evidence/drift36a_review.json) 12 koşulda aynı çıktı özetlerine sahip. Keel38 burada Davit’le altı koşulda eşleşti.

| Yöntem | İz | Dalga | Renk | Yeni renk adımı | Yeni taşma | Tepe |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 0,778362 | 0,921469 | 1,081793 | — | — | 329 |
| Üç yeni yöntemin her biri | 0,212883 | 0,743524 | 0,640235 | 4.783 | 747 | 677 |

Üç ortalamada da 12/12 koşulda düşüş var. Yine de `alt/spill/late`, (143,101), kare 11, yaş 3’te 677 kod² ölçüldü. V3 aynı pikselde 6.

İyileştirilmiş SPIR-V’de aritmetik komut sayıları Keel38 için 12.077, diğer ikisi için 12.086. Her birinde 674 görüntü okuma, 131 yazma ve 15 bariyer var. Bu statik sayım gerçek çalışma süresini ölçmez. Bu seri [PRISM37 ilk açılışında](PRISM37-RESULT.md) yer almadı. Gerçek oyun ağı, NVIDIA referansı, fiziksel RX 9070 XT, hız, gecikme, kararlılık ve 2,00 ile 1,00 güçleri bu tekrarların dışında.
