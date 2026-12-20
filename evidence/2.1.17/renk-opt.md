# 2.1.17 · Eski oyunlarda parlaklık, renk ve dönüş izleri

Call of Duty 2’nin dört SDR kaydında parlak grubun kaynak ve son görüntü ortalamaları sırasıyla 211,7 → 167,2, 210,4 → 161,0, 217,9 → 192,6 ve 203,8 → 176,1 koddu. Örnek başına 26–138 parlak piksel var. Bu sayılardan görüntünün tamamını veya tek tek gerçek piksel çiftlerini çıkarmak mümkün değil.

## Uygulama

[Yükseltmesiz NR koruması](../../OptiScaler/dlssnr/amd/GoruntuKoruma.h) 8 bit SDR’de hale koruması ve sıfırdan büyük ton ve renk eşleme birlikte seçildiğinde yeni düzeltmeyi uygular. Yeni menü seçeneği yok. Etki, mevcut eşleme gücüyle ayarlanır. 10 bit, HDR ve tek başına kullanılan ortak RGB eşlemesi bu ek adımı kullanmaz. Eski siyah ve renk seçenekleri geçiş kurallarını korur.

- Kaynak ile NR arasındaki renk farkı, merkez ve yakın renkteki komşularla tahmin edilir. Hem yatay hem dikey destek aranır. Her kanal oyunun koduna doğru sınırlanır. Parlaklık hatasını veya kanallar arasındaki farkın hatasını büyüten adım reddedilir. Parlak bölgede üst sınır 28, gölgede 5, bağımsız renk düzeltmesinde 4 koddur.
- O karede HUD maskesi uygulanan piksel yerel renk düzeltmesine girmez. Güvenilir geç referans yoksa işlem atlanır. Renk katkısı zamansal geçmiş yazıldıktan sonra eklenir.
- Zamansal koruma da seçildiğinde, 5×5 bölgenin hemen dışında hareket görülürken kaybolan ya da yön değiştiren NR kalıntısının önceki kareden geri taşınması azaltılır. Hale korumasının kaldırdığı parlak izler için de geçmişin ağırlığı düşer.
- Ek doku, geçiş, komut kuyruğu veya GPU beklemesi yok. Aday piksellerde dört komşu çiftinin okunması ek maliyet getirir. Yerel renk düzeltmesi komşu kod farklarını değiştirebilir. Tek başına çalıştırılan ortak RGB eşlemesinin [ayrıntı garantisi](../2.1.16/renk-ayrinti.md) birleşik işlemin tamamına uygulanmaz.

## Denetimler

[Yeni test](../../tests/lemmylevni2/sdr_quality217.py) gölgelendiricideki iki sayısal fonksiyonu doğrudan C++ olarak çalıştırır. 1.310.720 düzeltme, 129.022 ters hareket ve 131.585 koruma durumu geçti. Önceki quality211, quality212, scene213, guard_pool, warm217, cost216 ve strict216 testleri de geçti.

Yerel denemede HLSL Apply, Scene, Surface, Grid, Cells ve MatchApply için glslang ve SPIR-V doğrulaması yapıldı. Apply, Vulkan lavapipe üzerinde 97×67 yapay sahnenin ileri ve geri hareket ettiği yedi kareyle çalıştırıldı. Karşılaştırılan üç durum 4b70075, ek düzeltme kapalı ve tam güçtü. Zamansal koruma kapalı ve açık tekrarlandı. Ek düzeltme kapalıyken önceki çıktı birebir korundu.

| Yapay örnek | Oyun | Önce | Yeni |
|---|---:|---:|---:|
| Parlak yüzey | 211 | 167 | 194 |
| Koyu yüzey | 10 | 15 | 12 |
| Renkli yüzey | 155, 122, 105 | 145, 122, 115 | 149, 122, 111 |
| Tek piksellik parlama | 230 | 185 | 185 |
| Yakın hareketten sonra açılan zemin, ilk kare | 94 | 97,4 | 94 |

Yazılımsal Vulkan denemesinde RGBA32F ara yüzeyler kullanıldı. Windows için testin ikinci komutu ürünün D3D12 yolunu WARP ve FP16 çıkışla sınar. Yerel ölçümler fiziksel kartta maliyeti, oyun görüntüsündeki iyileşmeyi veya DLSS 5’e benzerliği ölçmez.

```sh
python3 -B tests/lemmylevni2/sdr_quality217.py
python -X utf8 -I -B tests/lemmylevni2/sdr_quality217.py --warp
```

## 2,00 üzerindeki Hızlı 2 Geçiş için ek koruma

Yeni denetim yalnız yükseltmesiz, eşlenmiş 8 bit SDR karelerde, hale ve pozitif seviye eşlemesi birlikte çalışırken, Hızlı 2 Geçiş gücü 2,00 üzerinde ve en fazla 3,00 olduğunda kullanılır. Gecikmiş olabilecek sonuçlar dışarıda tutulur. 2,00 ve altı, gerçek geçişler ve HDR için bu ek bayrak kapanır. Yeni işlem zamansal geçmiş yazıldıktan sonra, mevcut komşu okumalarını kullanır.

- Kaynakta 1–4 kodluk ve NR sonucunda aynı yönde kalmış ince farkın büyüklüğü değişiyorsa, iki tarafın farklı yerel kaydırmalar almasını önlemek için o bölgede yerel renk düzeltmesi atlanır. Düz renk kaymasında kaynak ve NR farkı aynıysa düzeltme çalışabilir.
- Siyahın tam korunması yalnız bütün dört komşuda aynı saf siyah ve aynı küçük NR yükselmesi görüldüğünde denenir. Kalan hata renksiz ve en fazla beş kod olmalıdır. Mevcut kullanıcı gücü uygulanır. Gölgelerin bütünü koyulaştırılmaz.
- [Sayısal denetim](../../tests/lemmylevni2/sdr_quality217.py) 2.032 simetrik ince fark reddi ve 983.040 siyah eşiği koşulunu doğruladı. HLSL dokuz girişle shaderc üzerinden derlendi. Yerel renk fonksiyonunun GLSL uyarlamasında Mesa llvmpipe ile yapılan ayrı denemede, ek bayrak kapalıyken 6.291.456 sentetik piksel eski fonksiyonla eşleşti. Bu yalnız yerel renk fonksiyonunun karşılaştırmasıdır. Windows sürücüsünde tüm zincirin veya gerçek oyun görüntüsünün doğrulandığı anlamına gelmez.
