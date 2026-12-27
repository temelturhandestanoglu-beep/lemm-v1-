# Hareketli şeridin arkasında kalan iz

[Ölçüm](stripe.py) her yöntem için **hareketli şeritli görüntüden o yöntemin şeritsiz ikizini** çıkarır. Aynı ağla işlenmiş görece temiz duvar, yöntemin kendi ürettiği doku ve renk etkisini izden ayırmaya yarar. V3’ün kendi şeritsiz ikizi de ayrı verilir. Sonuçlar kabul kararı içermez.

## Girdiler ve komut

Tek çağrıda bir ağ seçin. Örnekte dosya yolları yer tutucudur. İlk üçlü V3, sonrakiler istenen yöntemlerdir. Yalnız V3 ile de çalışır.

```sh
source /workspace/scratch/env.sh
cd /workspace/sade/arastirma/sade-v4/mochi
python3 -B -m unittest -v test_stripe
python3 -B stripe.py --model small \
    --pair V3 /veri/small-v3.rgba /veri/small-v3-bare.rgba \
    --pair sill /veri/small-sill.rgba /veri/small-sill-bare.rgba \
    --out /veri/stripe-small.json
```

Silver için `--model silver` ve o ağa ait çiftleri kullanın. `--out` yeni bir dosya açar. Belirtilmezse JSON standart çıktıya yazılır.

- Girdiler [trained.cpp](../real/trained.cpp) biçiminde, başlıksız 320 × 320 RGBA8, soldan sağa ve yukarıdan aşağı, 4–28 eşit uzunlukta kare, alfa 255. Başlangıç kare numarası 0. 28 kare sınırı ikinci sıfırlamayı dışarıda bırakır.
- Olay özgün şerittir. İkiz için yalnız `stripe=false` seçilir. Böylece şerit rengi kadar şeride ait hareket vektörü de kalkar. İki çekimde temiz başlangıç, aynı yöntem, model, güç (1,00, 2,00 veya 3,00), ağ ve shader dosyaları, sürücü ve zamanlama gerekir.
- Betik kare uzunluğu, alfa, özgün C++ kimliği ve ayrı yolları denetler. JSON içinde her girdinin yolu ve SHA-256 özeti bulunur. Baytlardan yöntem, güç, ağ, sürücü veya başlangıç durumu doğrulanamaz. Bu ilişki için koşu kayıtları gereklidir. Eşli fark nesne ve vektör geçmişinin toplam etkisini ölçer. Ağ ve gösterim katmanlarının payını ayırmaz.

## Açılan duvar ve karşı örnek

Kare `t` içinde şerit `x=32+8t…55+8t`, `y=21…299`. Üst ve alt uçlardan beşer piksel çıkarılır. Düşey ölçüm aralığı `26…294` olur. İlk açılış karesi `r≥1` olan sekiz sütun `x=32+8(r−1)…39+8(r−1)`. **Yaş 0 ilk açık karedir.** `t=r+a` için yaş `a=0…5` ölçülür. Duvar sabit olduğu için aynı pikselde kalınır. Henüz gözlenmemiş yaş ve adımlar JSON’a eklenmez.

Her yaşta `2.152 × (N−1−a)` piksel-kare vardır. Geçişler ikinci uçtaki yaşa yazılır. Bu yüzden yaş ortalamaları farklı sayıda açılış içerir. Dalgalanma aynı adresin ardışık iki değerinden hesaplanır.

Karşı örnek aynı y’de şeridin önünde, aynı yatay uzaklıkta seçilir. Arkadaki uzaklık `d=32+8t−x`, karşı sütun `x′=55+8t+d`. **Kayıt boyunca hiç kapanmamış** olmak için `x′≥56+8(N−1)` gerekir. Yaş başına `2.152 × min(a+1,N−1−a)` geçerli eş kalır. Yaş 0 yalnız son kareyi kapsar. `matched.behind` ve `matched.front` bu daraltılmış kümenin aynı sayıdaki RGB mutlak toplamlarıdır. Ön örneklerin dokusu, kenar uzaklığı ve ağın çevresel etkisi farklı olabilir. Bu eşlik bir nedensellik kanıtı sağlamaz.

| Kare | Açık piksel-kare | Ardışık adım | Uzaklık eşli karşı örnek |
|---:|---:|---:|---:|
| 4 | 12.912 | 6.456 | 8.608 |
| 28 | 316.344 | 258.240 | 45.192 |

## Sayıların anlamı

`methods[ad]` içinde `summary` tüm geçerli örnekler üzerinde ağırlıklı özeti, `ages` ve `steps` ise tam sayı toplamları ile paydaları verir. Birim saklanan RGB8 kodudur. Farklar işaretlidir. [Odak alan ve adım hesabı](../odak/phaseveilscore.py) ile ortak ölçülerde aynı tanımlar kullanılır.

- `e=olay−ikiz`. `absolute` RGB mutlak toplamı, `squared` kareleri toplamı, `chroma` ise `(R−G,B−G)` fark vektörünün kareleri toplamıdır. `area2` herhangi bir kanalda iki kodu aşan piksel-kare sayısıdır. MAE ve RMS bileşen başınadır.
- `trail` ve `reverse` bu deneyin yönlü ölçüleridir. Girdi duvarı `X=32+(x%32,y%32,(x XOR y)%32)`, şerit `S=(240,190,100)`. `e·(S−X)/‖S−X‖₂` değerinin pozitif kısmı şerit yönünde izi, negatif kısmının büyüklüğü ters taşmayı verir. Yaş kayıtları toplam, özet piksel-kare başına ortalamadır. Dik renk hataları bu iki ölçüden kaçabilir.
- `movement` artık adımlarının RGB kareler toplamı, `temporal_rms` bunun kanal başına kareköküdür. `tv` adımların mutlak toplamıdır. Ardışık artık işaret değiştirirse `cross` küçük mutlak uç kadar artar. Bu miktarı mutlak kalıntının artışına ve azalışına ayrı eklemek `away` ve `toward` verir. Toplamları `tv` ile aynıdır.
- `scene` şeritli, `control` şeritsiz, `paired` artık akışıdır. Her birinde RGB ve karşıt renk adımının en büyük mutlak bileşeni alınır. `over1` bir kodu aşan adım sayısıdır. `stable` aynı sinyalde V3 adımı sıfır olan payda, `new` bu paydada bir kodu aşan olaydır. Özet `new_colour` yalnız şeritli görüntüye aittir.
- Hale göstergesi için `2126R+7152G+722B` kullanılır. Şeritli merkez, ikizin aynı açılma yaşındaki tam 3×3 komşuluğunun aralığını 10.000 birimden fazla aşarsa sayılır. V3 aynı yerde sınır içindeyse `new_halo` olur. Bu, saklanmış kodlara dayalı bir göstergedir.
- `texture` aynı anda açılmış yatay ve düşey komşu çiftleri bir kez sayar. Girdi duvarı, ikiz ve olay için RGB ve karşıt renk kenar RMS değerleri ile karşıt renk düzeyi RMS verilir. `lost`, `weaker`, `reversed` ve `new` ikize göre kaybolan, zayıflayan, skaler çarpımı negatif olan ve düz yerden doğan kenarlardır. `added_*` V3’te bulunmayanları sayar. İkizin kendi kaybını görmek için `bare_lost_vs_v3`, `bare_reversed_vs_v3` ve RMS değerlerini birlikte okuyun. Düşük iz tek başına ayrıntı veya renk korumasını kanıtlamaz.
- `vs_v3` açılmada RGB mutlak toplamı, adımda hareket enerjisi üzerinden kötüyü ve iyiyi ayrı sayar. `loss` ve `gain` pozitif büyüklüklerdir. `peaks` sıfır tabanlı kare ve koordinat verir. `loss5` aynı anda açılan tam 5×5 alanın işaretli fark toplamıdır, adres merkezdir. Pozitif örnek yoksa değer `null` kalır.

[Testler](test_stripe.py) sentetik duvar, yaş kesilmesi, tüm sürelerde karşı örneğin geçmişi, ters taşma, RGB uçları, hale sınırı, koordinatlar ve bozuk dosyaları sınar. Gerçek ağ çalıştırmaz.
