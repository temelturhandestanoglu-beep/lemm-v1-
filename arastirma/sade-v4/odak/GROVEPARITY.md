# 19. seri · Ortak parlaklık ve taşınan rengin sayısal doğrulaması

## Sonuç

Dört adayın dokuz bankadaki toplam **37.136.256 kanal karşılaştırmasında** 0,0001 kod eşiği hiç aşılmadı. FP16 üzerinden RGB8’e yuvarlandığında ayrım görülmedi. Larch’ta tek bir kanalın FP16 karşılığı değişti. [Parite kaydı](evidence/parity_grove.json) NumPy 2.3.5, glslang 15.2.0 ve llvmpipe (LLVM 19.1.7, 256 bit) ile üretildi.

| Aday | Kanal | Ham tepe (kod) | Eşik aşımı | FP16 ayrımı | RGB8 ayrımı |
|---|---:|---:|---:|---:|---:|
| Reed | 9.284.064 | 0,0000151991844 | 0 | 0 | 0 |
| Willow | 9.284.064 | 0,0000151991844 | 0 | 0 | 0 |
| Larch | 9.284.064 | 0,0000151991844 | 0 | 1 | 0 |
| Alder | 9.284.064 | 0,0000151991844 | 0 | 0 | 0 |

NumPy ve Vulkan yollarında X = P = Q iken aday başına 298.080 kanal girdiyi aynen korudu. Tam güvende Reed ile Willow ve Larch ile Alder çiftleri ayrı ayrı 1.580.112 kanalda birebir eşleşti. Dokuzuncu bankada sıfır güven için aday başına 30.720 kanalda geçmişin kullanılabilirlik işareti sonucu değiştirmedi. Bunlar sınanan girdiler için geçerli. Sahne kalitesi ve hareket kararlılığı ayrıca ölçülmeli.

### Tek FP16 ayrımının yeri

Kayıtta `results.larch.independent_raw[0].fp16` altında fark sayısı 1. Girdi ve SPIR-V özetlerini doğrulayıp aynı bankayı yeniden çalıştırınca konum **faz 0, sıfırdan başlayan 47965 numaralı merkez, kırmızı kanal** olarak bulundu. Boşluk ve yaş 0,25, geçmiş kullanılabilir, merkez değişimi 0,011701025068759918.

| Girdi | R | G | B |
|---|---:|---:|---:|
| X | 0,5828729867935181 | 0,111217200756073 | 0,515754759311676 |
| P | 0,7812901139259338 | 0,6134448647499084 | 0,38418352603912354 |
| Q | 0,07713782787322998 | 0,4448394179344177 | 0,09854000806808472 |
| Güncel katkı | −0,08917236328125 | 0,056610107421875 | −0,0794677734375 |
| Geçmiş katkı | 0,178466796875 | 0,4775390625 | −0,186279296875 |

NumPy 0,029579155147075653, Vulkan 0,02957916632294655 üretti. Ham fark 0,0000028498471 kod. Değerler iki komşu FP16 sayısının orta noktasının farklı taraflarında. FP16 bit dizileri işaretsiz tamsayı olarak 10130 ve 10131. FP16 sonrası 0,0038909912109375 kodluk farkın iki ucu da RGB8’de **8** oldu.

## Dondurulan kapsam

[Plan](GROVE-PLAN.md) uyarınca sıra Reed, Willow, Larch ve Alder. Reed ile Willow sekiz, Larch ile Alder on altı parlaklık terimi kullanıyor. Her çiftin ikinci üyesi kısmi güvende onarılan renk farkını da taşıyor. Güç 3,00 ve iki faz için [piksel çekirdeği](groveparity.py) ile [NumPy modeli](grovemodel.py) aynı FP32 girdileri alıyor. Tam görüntü hattı, grup dışı yol, sürücüye özgü çıktı saklama davranışı ve fiziksel GPU performansı kapsam dışında.

[Önceki sekiz bankanın](LOCKPARITY.md) her birinin SHA-256 özeti [18. seri kaydıyla](evidence/parity_lock.json) aynı olmalı. Aday başına 8.301.024 kanal. Dokuzuncu banka 983.040 kanal ekliyor. Tohum 1908019, girdi özeti `dc7fec3b9d6acca52cd1d43165b64b67d8bd0fcf0bd739baf037e1f7a0f8ee6e`.

Yeni bankada beş kesitin her birinde 1.024 merkez bulunuyor. X giriş, P ve Q ardışık iki geçiş, s = Q−X ve b = Q−P.

- **root4** kesiti s ve b için z / √(1 + (4z)²) hesabını sıfır, ±0,25 ve ±1 dahil farklı genliklerde zorluyor.
- **clip64** kesitinde s, iki işarette de 1/64 sınırının kendisiyle hemen altındaki ve üstündeki FP32 değerlerini alıyor.
- **median** kesitinde s'nin en az iki kanalı eşit. b'nin üç kanalında mutlak değerler eşit. Altı kanal sırası kullanılıyor.
- **transport** kesitinde iki ardışık katkı, her kanalda ters işaretli. Merkezlerin yarısında Q, RGB küpünün bir köşesinde.
- **micro** kesitinde Q, farklı RGB8 kodlarına giden komşu FP16 değerlerinin tam ortasında. X ve P en çok 2⁻¹⁰ uzaklıkta. Her dördüncü merkezde X = P = Q.

Boşluk ağırlığı 0, 2⁻²⁴, 2⁻²⁰, 2⁻¹⁴, 0,001, 0,125, 0,25, 0,5 ve bu son değerin iki FP32 komşusu, 0,75, 0,875, 0,999, 1−2⁻¹⁴, 1−2⁻²⁴ veya 1. Her ağırlıkta geçmiş hem kapalı hem açık. Sıralama her faz içinde merkez, boşluk, geçmiş. Her fazda 163.840 piksel var.

## Ölçüm ve tekrar

Her yöntemin temiz kaynağından grup içi `v4_picture` işlevi alınır. Ayrı hesaplama gölgelendiricileri SPIR-V'ye çevrilip doğrulanır ve yazılım Vulkan aygıtında çalışır. Ham fark her kanal için 255 × |NumPy − Vulkan|. Tek fark 0,0001 kodu aşarsa betik kaydı yazdıktan sonra başarısız çıkar. FP16'ya en yakın yuvarlama ve ardından 255 ile çarpıp eşit uzaklıkta çift tamsayıya yuvarlama ayrıca izlenir.

`summary.total` ilk sekiz, `summary.grove` yalnız son, `summary.overall` dokuz bankanın tümüdür. `failed_channels` ile `rounded_channels` sıfırdan başlayan konumları tutar. `first_error` ve `first_rounded` ilk ilgili kanalın X, P, Q, faz, boşluk, yaş, güncel ve geçmiş katkı, kullanılabilirlik, merkez değişimi ve iki sonuç değerini kaydeder. `invariants` altında X = P = Q özdeşliği ile tam güvende çiftlerin eşitliği ayrı denetlenir. Ek bankada sıfır güvende geçmişi açıp kapatmanın etkisi de sınanır.

Depo kökünden yerel ortamda aşağıdaki komutlar uygulanır.

```sh
source /workspace/scratch/env.sh
cd arastirma/sade-v4/odak
taskset -c 3 python3 -B test_groveparity.py TestBanks
taskset -c 3 python3 -B groveparity.py --phase grove
taskset -c 3 python3 -B test_groveparity.py
```

Adaylar ve iki sınama betiği `afc8a369f885c72d223f74f5311c9a162978f0f8` sürümünde sabitlendi. [Dört test](test_groveparity.py) geçti. Dört temiz gölgelendirici için `results[ad].clean` değeri [maliyet kaydındaki](evidence/cost-grove.json) `source` ile eşleşti. Piksel çekirdekleri ve derlenmiş SPIR-V için ayrı özetler JSON kaydında.

| Dosya | SHA-256 |
|---|---|
| `groveparity.py` | `ab505969b9bf9bc3816af5740e4bb765f1d987c8b05df128b66b420d63ee723f` |
| `test_groveparity.py` | `7236b5cccab08f339d6f27ca261276763c08f10ba0e11f47a6c2f63f26e8322b` |
| `evidence/parity_grove.json` | `1b40d2b9780ccf6dbd27a21695a64f3efa0025583b7dd6a1eadbc20d7f1ffe20` |
