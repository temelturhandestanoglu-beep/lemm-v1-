# Koyu yüzeyin yanından geçen ince çizgi

```sh
python -B filament.py --candidate candidates.py --out evidence/filament.json
```

NumPy yeterli. Aday verilmezse yalnız V3 denetlenir. `--smoke` ilk modelin ilk fazındaki 16 durumu çalıştırır. Tam koşuda iki model, iki başlangıç fazı, iki hareket yönü, sağ ve sol komşu, iç bölge ve kenar için iki ayrı ölçümle toplam 64 durum vardır. Betik yuvarlak dışında tutuluyorsa `--root` ile arastirma/sade-v4 dizini verilir.

Her karede 1 × 3 piksellik renkli çizgi, sabit koyu piksellerin bir sütun yanından geçer. Ölçülen 22 pikselin hiçbirinin üstünü örtmez. Her pikselde çizginin merkeziyle hizalanmadan önceki dört kare, hizalanma anı ve sonraki sekiz kare alınır. Aynı doku hem panelin iç kısmında hem açık renkli yüzeye komşu kenarında tekrarlanır.

Her koşuda boş yüzey ile iki ayrı renk geçişi karşılaştırılır. RGB (176,32,12) ve (15,63,179) seçildi. Bu iki renk, testteki 0,2126 R + 0,7152 G + 0,0722 B hesabında aynı parlaklığa sahiptir. Bu eşitlik başka parlaklık formülleri için varsayılmaz.

- **Normal** akışta iki ortak görüntü aşamasının ve geçmişin çizgiye doğal tepkisi korunur.
- **Isolated** ölçümünde çizginin yolu dışındaki ara görüntüler ve geçmiş, boş yüzeyle birebir eşitlenir. Bu yapay kontrol son aşamanın komşuya tepkisini ayırır. V3 yalnız karşılaştırma için hesaplanır. Adaya V3 çıktısı verilmez.

## Sonuçlar nasıl okunur?

`groups` içinde ölçüm türü ile konum ayrı tutulur. `hue` eş parlaklıktaki iki renkli koşunun tam farkıdır. `empty` her renkli koşunun boş yüzeyden farkıdır. İlk ölçüm tek bir çizginin hata genliği olarak yorumlanmamalıdır. `raw` kesirli kodlarla, `fp16_rgb8` sonuç FP16’ya ve ardından en yakın 8 bit koda yuvarlanınca hesaplanır.

- `step` iki kare arasındaki R−G ve B−G fark değişiminin kareli ortalamasının kareköküdür. Küçük değer daha az renk oynaması demektir. `peak_step` en büyük tek adımı gösterir.
- `tail` hizalanmadan sonraki 3–6. karelerde kalan renk farkını, `last` 8. karedeki en yüksek farkı verir.
- `new_over1` V3 aynı renk farkını korurken adayın en az bir renk ekseninde bir kodu aştığı piksel geçişlerini sayar. `hue` için her grupta 16 × 22 × 12 = 4.224 geçiş, `empty` için iki katı vardır. `_worse` son ekli alanlar V3’ün aşıldığı durum sayılarıdır.
- Gruplarda adım ve fark ölçüleri durum ortalamasıdır. Tepe ve son kare değerlerinde en büyük sonuç, geçiş sayılarında toplam verilir.

Denetimler her karede V3 için aynı ara durumların bağımsız yeniden üretimini, dört sütun uzaktaki sabit noktaları ve eş parlaklık kontrolünü sınar. Yalıtılmış renk karşılaştırmasında V3 sıfır verdi. Ayrı bir pozitif kontrolde görüntüye sol ve sağ komşu ortalamasının sekizde biri karıştırılınca kısa koşu içte 4,224 ve kenarda 4,241 kod renk adımı saptadı. Bu bir CPU duyarlılık testi. Gerçek oyundaki görülme sıklığını, FPS’yi ve gecikmeyi ölçmez.
