# Hızlı 2 Geçiş · Renk kartı

[Ek test betikleri ve çıkarma komutu](YONTEM.md)

Sabit kartta **61.341.696 kanal örneğinin tamamı** yeni 2.2 ile 2.1.17’de aynı çıktı.
İlk kare hariç tüm görüntü, renk dönüşümünden önce karşılaştırıldı.

## Hızlı hareket

Her satırda 24 renk yamasının 6×6 merkezleri, iki filtre ve iki yönde toplam 10 kare var. Yama sütunları yeni 2.2 ile ilgili Hızlı sürümün ortalama yama renkleri arasındaki mutlak farkı gösterir. Örnek sütunlarında her kanalın mutlak farkı ayrı hesaplanıp ortalaması alınır. Gerçek karşılaştırması 2,00 için iki, 3,00 için üç geçiş kullanır.

| Kart | Biçim | Güç | Yama · 2.1.17 | Yama · Eski 2.2 | Yama · 2.2.1 | Örnek · 2.1.17 | Örnek · Gerçek | Ek siyah / beyaz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Düz | SDR | 2,00 | 0,005 | 0,091 | 0,648 | 0,005 | 0,273 | 108 / 0 |
| Düz | SDR | 3,00 | 0,005 | 0,207 | 0,923 | 0,005 | 2,575 | 0 / 0 |
| Düz | FP16 | 2,00 | 0,001 | 0,041 | 0,321 | 0,002 | 0,636 | 0 / 0 |
| Düz | FP16 | 3,00 | 0,001 | 0,112 | 0,751 | 0,002 | 2,315 | 0 / 0 |
| Dokulu | SDR | 2,00 | 0,004 | 0,092 | 0,445 | 0,004 | 0,399 | 86 / 223 |
| Dokulu | SDR | 3,00 | 0,004 | 0,174 | 0,637 | 0,004 | 4,112 | 0 / 4 |
| Dokulu | FP16 | 2,00 | 0,001 | 0,041 | 0,365 | 0,002 | 0,948 | 0 / 0 |
| Dokulu | FP16 | 3,00 | 0,001 | 0,062 | 0,547 | 0,002 | 3,590 | 0 / 0 |

Son sütun, Gerçek geçişe göre yeni 2.2’de fazladan sınıra ulaşan kanal sayısını verir (satır başına 51.840 örnek). SDR sınırları 0 ve 255. Göreli FP16’da 0 ve referans beyazı 2,5375 kullanıldı. FP16’da beyaza ulaşmak tek başına kırpılma kanıtı sayılmaz.

## Duruştaki en büyük sıçrama

Kart durduğunda yama merkezinde Hızlı ile aynı güçteki Gerçek geçiş arasındaki farkın bir kareden diğerine değişimi ölçüldü. Tablo, her sürüm için iki duruş, iki filtre ve tüm renk kanallarındaki en büyük mutlak değişimi gösteriyor.

| Kart | Biçim | Güç | 2.1.17 | Eski 2.2 | 2.2.1 | Yeni 2.2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Düz | SDR | 2,00 | 3,86 | 2,00 | 5,00 | 2,00 |
| Düz | SDR | 3,00 | 5,50 | 2,00 | 5,00 | 4,31 |
| Düz | FP16 | 2,00 | 3,58 | 1,28 | 57,25 | 3,28 |
| Düz | FP16 | 3,00 | 8,18 | 7,36 | 58,07 | 8,12 |
| Dokulu | SDR | 2,00 | 3,53 | 1,67 | 4,08 | 2,86 |
| Dokulu | SDR | 3,00 | 3,56 | 2,36 | 3,61 | 3,08 |
| Dokulu | FP16 | 2,00 | 2,73 | 1,45 | 0,90 | 2,53 |
| Dokulu | FP16 | 3,00 | 6,17 | 4,66 | 1,56 | 3,90 |

**Mavi yamanın B kanalı** · Düz kart, göreli FP16, `sharp` filtresi. İkinci duruşun 32 → 33 → 34 numaralı kareleri, ilk kare 0.

- 2,00 güçte yeni 2.2 **188,40 → 188,93 → 188,89**, Gerçek 191,38 → 191,38 → 191,38.
- 3,00 güçte yeni 2.2 **187,86 → 188,66 → 188,60**, Gerçek 193,01 → 193,01 → 193,01.

Farklar 0–255 ölçeğindedir. Yama ortalamaları kısa parlamaları gizleyebilir. İki sentetik filtreyle yapılan bu Vulkan deneyi, oyundaki görünürlüğü veya eğitilmiş modelin davranışını ölçmez.

## Tekrar çalıştırma

Linux’ta Python 3.10+, NumPy, g++, GNU ld, Vulkan, glslangValidator ve spirv-val gerekir. Her kaynak klasörünün `spv` altına kendi derlenmiş RenoDX dosyalarını koyun. Üç betiği aynı klasörden çalıştırın. Ham JSON dosyaları yerel olarak üretilir.

```bash
args=(--ref217 v217 v217/spv --ref22 v22 v22/spv --ref221 v221 v221/spv --candidate aday aday/spv)
python3 -B chroma.py "${args[@]}" > chroma.json
python3 -B chroma.py "${args[@]}" --texture > texture.json
python3 -B summary.py chroma.json texture.json
```
