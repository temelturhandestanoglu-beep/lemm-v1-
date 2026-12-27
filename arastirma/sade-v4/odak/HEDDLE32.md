# Sade V4 · 32. tur · 3,00

**Heddle, Pinion'a göre 657 sıçramayı giderdi ve 499 yeni sıçramaya yol açtı.** Toplam 17.346'dan 17.188'e indi. Taşma işaretleri 5.723'ten 5.606'ya indi. Kazanç iki levhanın açtığı yüzeylerde yoğunlaşıyor. Çift saçakta net 49 ek sıçrama var. Hareketli kamerada 6.043 sıçramanın tamamı yerinde kaldı. Heddle bu turdaki en düşük toplam hatayı sağladı, geçiş ölçütlerini sağlayamadı.

[Hipotezler](HEDDLE32-PLAN.md) · [Üç uygulama](heddle32.py) · [İlk 44 koşul](evidence/heddle32_44.json) · [52 koşulun eşlenmiş özeti](evidence/heddle32_review.json) · [Yama incelemesi](PATCHRISK32.md)

## Aynı 613.080 merkez ve 3.065.400 geçiş

| Yöntem | V3'e göre iz azalması | Dalga azalması | Renk hatası azalması | Renk sıçraması | Taşma işareti | Pinion'a göre iyileşen / kötüleşen hareket |
|---|---:|---:|---:|---:|---:|---:|
| [Pinion](PINION31.md) | %70,822 | %30,917 | %43,040 | 17.346 | 5.723 | — |
| Heddle | %71,096 | %31,505 | %43,834 | 17.188 | 5.606 | 11.280 / 6.169 |
| Flax | %71,065 | %31,482 | %43,817 | 17.242 | 5.606 | 10.847 / 6.042 |
| Satin | %70,935 | %30,982 | %43,257 | 17.260 | 5.723 | 2.795 / 2.349 |

İz MAE, hareket RMS ve karşıt renk RMS her yöntemin kendi örtücüsüz eşi üzerinden merkez sayısıyla ağırlıklandırıldı. V3'te bu değerler 0,766915, 1,239709 ve 1,639124. Heddle'da 0,221671, 0,849141 ve 0,920625. Her üç yeni yöntem, 52 koşulun her birinde üç ortalamada da V3'ü aşan hata vermedi. İlk 44 koşul ayrı alındığında Heddle'ın V3'e göre azalmaları %74,391, %35,311 ve %47,496. Ağlar ve sahneler geliştirmede daha önce görüldü. Drift bu sayılara katılmadı.

| Heddle ile Pinion karşılaştırması | Değişen olaylı RGB | Giden / yeni renk sıçraması | Hareket kazancı / zararı (kod²) |
|---|---:|---:|---:|
| [Duvar ve doku](evidence/heddle32_old.json) | 0 | 0 / 0 | 0 / 0 |
| [İki levha](evidence/heddle32_camera.json) | 7.585 | 648 / 441 | 39.415 / 18.527 |
| [Çift saçak](evidence/rb32a_score.json) | 10.678 | 9 / 58 | 131.997 / 38.508 |
| [Gölge ve parlama](evidence/fener32a_score.json) | 0 | 0 / 0 | 0 / 0 |
| [Hareketli kamera](evidence/harbor32a_score.json) | 7 | 0 / 0 | 8 / 3 |
| Toplam | 18.270 | 657 / 499 | 171.420 / 57.038 |

Her yeni yöntemde temiz eşin ölçülen bütün RGB8 değerleri Pinion'la birebir aynı. Sıçrama V3'ün olaylı R−G ve B−G değerleri sabitken adayda en az birinin değişiminin bir kodu geçmesidir. Heddle'da 16.689 sıçrama Pinion ile aynı adreste ve zamanda. Hareket kazancı ve zararı her adresteki ardışık olay−eş RGB farkı değişiminin kareleri toplamından hesaplandı. Heddle'ın koşul ortalamalarının iyileşmesi, tüm yerel değişimlerin güvenli olduğu anlamına gelmiyor.

## Açık kalan iki farklı hata

- [İlk açık yaşta iki kez büyütülen kırmızı](SPIKE32.md) düz zeminde olduğu için kenar yöntemleriyle düzelmedi. Soğuk saçak, ikinci ağ, (200,117), 6. kare. V3 30, Heddle 1.445 kod². Titreşimli eşte V3 33.
- En yüksek mutlak 5×5 hata, parlama 30 Hz'de (224,121) merkezli 7. karede 6.292, V3 5.196. Ayrı bir karşılaştırmada ilk ağın kakma sahnesinde (158,99) merkezli 5. karede V3 402, Heddle 4.481. Aynı yama Pinion'da da 4.481. [Ayrıştırma](PATCHRISK32.md) Pinion'daki 4.079 farkın 3.976'sını çizgiler arasındaki zemine bağladı. En yüksek ortalamalı kare ikinci ağda karşı yönde kakma, 5. kare. 2.043 merkez toplamı Heddle 54.223, V3 53.934 ve Pinion 54.562.

[Statik maliyet](evidence/heddle32cost.json) optimize edilmiş SPIR-V'de V3 10.754, Pinion 11.658, Heddle ve Flax 12.047, Satin 12.050 aritmetik komut. Heddle'ın V3'e göre artışı yaklaşık %12,02. Okuma, yazma ve bariyer sayısı 674, 131 ve 15. Etkin dal, bellek, süre ve gecikme gerçek ekran kartında ölçülmedi. 6.528 yeni yazılımsal Vulkan karesi. Gerçek NVIDIA görüntüsü ve RX 9070 XT sınavı bekliyor. V3 değişmedi, güç 2,00 ve 1,00'a geçilmedi.

```bash
source /workspace/scratch/env.sh
python3 -B -m unittest test_heddle32 test_review32 test_spike32 test_patchrisk32
python3 -B review32.py /workspace/scratch --first44
python3 -B review32.py /workspace/scratch
```
