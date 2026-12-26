# Yatay ince çizgi kontrolü

```sh
python -B transverse.py --candidate candidates.py --out evidence/transverse.json
```

`filament.py` aynı dizinde bulunmalıdır. Dosyalar omuz dışında tutuluyorsa `--root` ile arastirma/sade-v4 dizini verilir. Aday olmadan yalnız V3 denetlenir. `--smoke` ilk model ve ilk fazdaki 64 durumu çalıştırır. Tam koşu 256 durumdur.

Çizgi üç piksel genişliğinde ve bir piksel yüksekliğinde. İki piksel/kare hızla sağa ve sola ilerler. Üst ve alt komşulardan geçer, ölçülen beş piksele hiç dokunmaz. Dört renk çifti aynı anda ayrı bölgelerde işlenir. Yüzey örneklerinin parlaklığı 12,99 ile 20,06 kod arasındadır.

| Çift | RGB 1 | RGB 2 | Ortak parlaklık |
|---|---|---|---:|
| near17 | 27, 10, 59 | 10, 20, 10 | 17,1520 |
| near20 | 58, 10, 10 | 10, 17, 82 | 20,2048 |
| bright86 | 177, 65, 33 | 30, 109, 30 | 86,5008 |
| bright146 | 226, 119, 178 | 28, 193, 28 | 146,0080 |

Her çiftin 2126 R + 7152 G + 722 B değerlerinin eşitliği tamsayılarla denetlenir. Parlaklığa ek olarak renk yönü ve doygunluk da çiftler arasında değişir. Farkların tek nedeni olarak parlaklık gösterilemez.

Ölçü tanımları FILAMENT.md ile ortaktır. `normal` iki ortak görüntü aşamasını ve geçmişin tepkisini içerir. `isolated` yalnız çizginin geçtiği satırların temiz görüntüden farklı olmasına izin verir. Aynı satırdaki yol boyunca geçmiş korunur.

`by_pair → near17 → isolated/inside → fp16_rgb8 → hue → step` komşudaki eş parlaklıktaki iki renk arasında ölçülen renk farkının kareler arası değişimidir. Birim, 8 bit renk kodudur. Tam koşuda renk çifti ve bölge başına 16 durum × 5 nokta × 12 adım = 960 geçiş vardır. Yalıtılmış V3 farkı dört çiftte de sıfır olmalıdır. Bu koşul gerçek oyuncu görüntüsünde sıfır renk titremesi anlamına gelmez.
