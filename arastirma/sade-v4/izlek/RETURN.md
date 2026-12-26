# Aynı konuma dönen örnekte Sade 3.00 kararlılığı

Beş Witcher 3 fotoğrafının her birinde, ilk görüntünün ortalama parlaklığına göre 27. ve 73. yüzdelik dilimden iki bölge seçilir. İkinci görüntü aynı koordinatları kullanır. Kaynak bilgisi ve on JPEG özeti `sources.json` içinde sabittir. `before` ve `after` ayrı koşulur. Bunlar aynı beş sahneyi gösterir. İkincisi, ilk görüntünün üç geçiş hedefi veya bağımsız bir oyun değildir.

```sh
d=arastirma/sade-v4/izlek
python3 -B "$d/return_test.py" --candidate "$d/axis.py" --textures ../next-5080 --smoke
python3 -B "$d/return_test.py" --candidate "$d/axis.py" --textures ../next-5080 --side before
python3 -B "$d/return_test.py" --candidate "$d/axis.py" --textures ../next-5080 --side after
```

Her fotoğraf grubunda 10 bölge × 2 yapay CPU dönüşümü × 2 başlangıç fazı, toplam 40 akış vardır. Her akışta altı sabit kare, bir veya iki karelik çapraz piksel altı hareketlerle dört dönüş ve beş sabit kare bulunur. Her kare doğrudan aynı JPEG'den örneklenir. Yalnız iki ham katkının geçmişi taşınır. Adaylar dördüncü alanda `None` alır. İlk bölgede bazı çağrılarda bu alanın değişmesiyle sonucun değişmediği de sınanır. V3 karşılaştırması ayrı hesaplanır. Değişmeyen konumda başlangıç ve son değerlerin aynı fazda eşit olması zorunludur.

Her dönüşte merkezdeki 26 × 64 piksel aynı yöntemin aynı fazdaki hareketsiz sonucuyla karşılaştırılır. Bir grupta 266.240 piksel gözlemi vardır. Aynı piksel birden çok kez ölçülür. `rgb`, `color` ve `gradient` sırasıyla RGB, R−G ve B−G, yatay ve dikey parlaklık farklarının RMS sapmalarıdır. Ölçek 0–255'tir. `still_color` ve `still_gradient` sabit görüntüdeki büyüklükleri gösterir. Tek başlarına iyileşme ölçüsü değiller. `rgb8` ve `peak8` FP16 ve ardından en yakın 8 bit koda dönüşüm sonrasındadır. `new1` ve `new2` üç kanalda da sabit kalan V3 gözlemlerinde adayın en az bir kanalda ≥1 veya ≥2 kod değiştiği gözlem sayılarını verir. Toplam sayı için `cases` içindeki değerleri topla. `mean` akış ortalamasını, `worse` V3'ü geçen hata sayısını, `max_excess` en yüksek akış farkını verir.

Bu deneme, gerçek dokular üzerinde sentetik hareket ve yaklaşık CPU dönüşümleri kullanır. Gerçek Mochi ağ çıktısı, hareketli oyun kaydı, görüntü kalitesi hedefi, GPU süresi ve giriş gecikmesi ölçmez. Renk doygunluğunu veya ayrıntıyı azaltan bir yöntem de düşük sapma üretebilir. Düşük sapma kabul kararı için yeterli değildir.
