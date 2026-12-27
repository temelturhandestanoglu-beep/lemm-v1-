# İlk açıklığı değiştirmenin getirdiği serbestlik

**Yalnız geç işlemi değiştirmekle ulaşılamayan düşük toplam hata, erken işlem de değişince artık matematiksel olarak dışlanamıyor.** Denenen yedi sabit davranıştan hiçbiri bütün koşulları sağlamadı. Yeni bir yöntem aynı adresteki erken ve geç yanıtları tutarlı kılmalı.

[Ön kayıt](PATHLIMIT-PLAN.md) f47523f · [Alt sınır hesabı](pathlimit.py) · [Tam sayım](test_pathlimit.py) · [Sekiz koşulun tüm ölçümleri](evidence/pathlimit.json)

## Deney neyi gösteriyor?

Aynı pikselde aynı yaşta [erken](EARLYCONTRAST.md) ve [geç](WALLCONTRAST.md) müdahale aynı anda etkili olamıyor. Plum’ın iki tekrarı da eş. Yedi farklı hesap, verilen bir adres ve yaşta en çok dört ayrı RGB değeri sunuyor. Her adımda bütün RGB üçlüsü alındı. Deney, her tercihin gelecekteki beş hata değişimini bilebilen bir hesap için yalnızca mümkün en düşük toplam maliyeti buldu. Hangi çıktının seçileceğini gösteren bir harita üretilmedi.

A mutlak iz, T hareketin kareleri, C iki renk farkının hata kareleri toplamı. Bunları ayrı ayrı, A + 2ᵏ T ailesinde −6 ile 6 arasındaki 13 tam k için ve A + T + C birlikte ölçtük. Kesirli ağırlıklar ortak payda ile tam sayıya çevrildi. Her biri farklı karar dizileri gerektirebilir. Bu toplamlar geçiş ölçütlerinin yerine kullanılamaz.

| Koşul | V3 T | Yalnız geç dört seçenek T | Yedi seçenek T | V3 A | Yedi seçenek A | A + T + C yerel kayıp |
|---|---:|---:|---:|---:|---:|---:|
| İlk düz 30 | 6.312 | 3.034 | 1.118 | 24.993 | 1.449 | 462 |
| İlk düz 60 | 1.366 | 1.809 | 754 | 13.155 | 1.131 | 237 |
| İlk doku 30 | 62.316 | 46.624 | 13.629 | 180.172 | 21.888 | 112 |
| İlk ışık | 2.066.221 | 735.543 | 420.152 | 1.269.534 | 259.938 | 161 |
| İkinci düz 30 | 10.734 | 6.954 | 2.603 | 15.356 | 2.725 | 807 |
| İkinci düz 60 | 2.967 | 4.448 | 1.898 | 4.841 | 2.118 | 861 |
| İkinci doku 30 | 72.343 | 48.837 | 27.486 | 145.312 | 26.362 | 256 |
| İkinci ışık | 1.368.978 | 492.802 | 293.089 | 956.098 | 184.291 | 4.413 |

**Sekiz koşul ve 17 ayrı toplamın hiçbirinde alt sınır V3’ü aşmadı.** Bu sonuç, çalışan bir seçicinin varlığını ya da aynı kararlarla bütün ölçülerin iyileştiğini göstermez. İkinci düz 60’ta 4.746 merkezin 861'inde A + T + C hesabı, seçeneklerden en iyi sırayı kullansa bile V3'ten yüksek kaldı. (48, 70) konumunda 2. karede başlayan altı yaş için V3 toplamı 0, alt sınır 5. Bu yerel hatalar yalnız mevcut yedi RGB çıktısından birini seçerek giderilemez.

Yeni araştırma sorusu, girişte aynı yüzeye ait iki katkının yön ve ölçek ilişkisini, ilk açılıştan güvenilir geçmişin yerleşmesine kadar korumak. Çözümün, özellikle yerel kaybın kaçınılmaz olduğu adreslerde gerçekten farklı sayısal yanıt üretmesi gerekiyor. Hareket sınavı için ayrılmış [Returnlight](RETURNLIGHT-SCENE.md) hâlâ kullanılmadı.
