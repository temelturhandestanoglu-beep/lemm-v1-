# Grup içi RGB hesabının doğrulanması

[NumPy modeli](model.py) ile üretilen GLSL hesabını Sade 3,00 için aynı FP32 girdilerle karşılaştırdık. [Betik](parity.py) her adayın `*_clean.comp` dosyasından `v4_picture` ve `v4_abs` işlevlerini değiştirmeden alır. [Vulkan programı](parity.cpp) çekirdeği yazılımsal sürücüde çalıştırıp FP32 sonuçlarını tampondan okur. Her kanalda yuvarlamadan önce **255 × |Vulkan − NumPy| ≤ 0,0001** koşulu aranır. Tek aşım bile betiğin hata koduyla çıkmasına yol açar.

## Kapsam

Her aday için 37.166 girdi üçlüsü kullandık. Bunların 16.384'ü rastgele RGB, 16.384'ü en çok 18 kodluk artış ve azalışlar, 512'si RGB küpünün köşeleri, 3.375'i gri eşik birleşimleridir. Son 511 üçlüde giriş sabit kalır. Bunlar 256 gri basamak ve 255 tam FP16 orta noktasıdır. Tüm girdiler [0, 1] aralığındadır.

Her üçlüyü iki yuvada (`slot` 0 ve 1) ve altı `gap` değeriyle denedik. Beş değer sabittir (0, ¼, ½, ¾, 1), altıncısı her üçlü için rastgele seçilir. Böylece aday başına 445.992 piksel ve **1.337.976 kanal** sınanır. `strength_delta` her pikselde 1'dir.

Bu deney yalnızca grup içindeki merkez hesabını sınar. `in_group()` doğru, `pair_detail()` 1 döndürür. İkinci turdaki grup dışı koruma çalışmaz. Geçmiş, komşu okuma, ağ, görüntüye yazma, tam kare akışı ve oyun performansı kapsam dışındadır.

## Sonuçlar

Tabloda iki yuvanın en büyük ham farkını RGB8 kod biriminde veriyoruz. FP16 sütunları kanal sayısıdır. İki FP32 değerini ayrı ayrı en yakın FP16 değerine yuvarladık. Tam ortada çift olanı seçtik. “Ortada” sütunu, farklı yuvarlanan kanallardan en az bir tarafı tam orta noktada olanları sayar. Son sütun FP16'dan sonra 255 ile çarpıp tam sayıya yuvarladığımızda farklı kalan kanal sayısıdır.

| Aday | En büyük ham fark | Farklı FP16 | Ortada | Farklı RGB8 |
| --- | ---: | ---: | ---: | ---: |
| Solo | 0,000096895 | 12 | 10 | 0 |
| Union | 0,000096895 | 14 | 14 | 0 |
| Secant | 0,000034198 | 5 | 5 | 0 |
| Plain | 0,000015199 | 6 | 5 | 1 |
| Level | 0,000022799 | 8 | 8 | 0 |
| Ratio | 0,000043698 | 15 | 15 | 0 |
| Localfit | 0,000030398 | 8 | 8 | 0 |

**Yedi adayda da ham hata sınır içinde kaldı.** FP16'ya yuvarlandığında en büyük fark 0,12451171875 koddu. Plain'de ikinci yuvanın (`slot=1`) sıfırdan başlayan 214709 numaralı örneğinde mavi kanal tek kod ayrıldı. NumPy'nin 0,993896484375 değeri tam ortadaydı ve FP16'da 0,994140625'e, ardından 254'e yuvarlandı. GLSL sonucu 0,9938964247703552 ise FP16'da 0,99365234375'e, ardından 253'e yuvarlandı. Bu yüzden ham hata sınırı RGB8'de bire bir eşitlik garantisi vermez.

[İlk tur](evidence/parity.json) ve [ikinci tur](evidence/parity_fit.json) kayıtları her yuva için en büyük ham hatanın girdilerini, orta noktaların sayısını ve kaynak özetlerini içerir. Aynı girdileri iki turda da kullandık.

## Tekrar

Linux'ta Python 3, NumPy, C++20 için g++, Vulkan-Hpp başlıkları, Vulkan yükleyicisi, Vulkan 1.3 destekli lavapipe, `glslangValidator` ve `spirv-val` gerekir. Ölçümde Khronos doğrulama katmanı ile eşzamanlama denetimini etkinleştirdik. Başlıklar varsayılan dizinin dışındaysa `LEMMYLEVNI_VULKAN_HEADERS` değişkeni `vulkan/` dizinini içeren klasörü göstermelidir.

Depo kökünde çalıştırın. Geçici dosyalar sistemin geçici dizininde üretilir.

```sh
d=arastirma/sade-v4/odak
python3 -B "$d/parity.py"
python3 -B "$d/parity.py" --candidate "$d/fitmodel.py" --shader "$d/fitshader.py" \
  --names plain level ratio localfit --out "$d/evidence/parity_fit.json"
```
