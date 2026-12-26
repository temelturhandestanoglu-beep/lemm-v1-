# Ek CPU sınaması · sönen iz ve tekrar yükselen hata

```bash
python3 -B flicker_cpu.py --lab ../isik --self-check
python3 -B flicker_cpu.py --lab ../isik --candidate aday.py --batch hesapla --out flicker_cpu.json
```

İkinci komuttaki aday dosyasını ve işlev adını gerçek karşılığıyla değiştir. Tek çağrıda `hesapla(t)` işlevi aday adlarından son RGB dizilerine eşleme döndürüyor. Ayrı işlevler için `--batch hesapla` yerine `--names ad1,ad2` verilir. Bu durumda `ad1(*t)` ve `ad2(*t)` çağrılır. Girdiler isik/light.py ile aynı. V3 ve weave zaten yer alır.

- Her dizi 46 × 88 pikseldir. Dünya koordinatlarına bağlı 29 × 32 = 928 nokta, gerçek kayma kadar ters yönde hareket ettirilip her karede tek doğrusal örneklemeyle ölçülür. Piksel kilitli hareket ve sabit görüntü denetimleri, dört kesirli kayma (1/8, 3/8, 5/8 ve 7/8 piksel), duruş ve geri dönüş, düşük parlaklık salınımı, sabit 0,25 R + 0,50 G + 0,25 B ağırlığında renk salınımı ve hareketli ışık şeridi var. Düşük düzey ve renk uyaranlarının periyotları birbirinden farklıdır.
- İki vekil işlev ve iki güncelleme sırası ile 10 × 4 = 40 akış. Her biri 6 hazırlık ve 24 ölçüm adımından oluşur. Üç ve iki tam vekil geçişine göre kalan hatalar ayrı tutulur. Bunlar NVIDIA ölçümü değildir. Analitik sahnede kesirli kaymanın örnekleme etkisi de sonuca katılabilir.
- Dört ışık geçmişi × iki işlev × iki başlangıç sırası = 16 çift. Bir eş ışık alır, diğeri almaz. Her çiftin iki üyesi altı hazırlık adımından geçer. Daha sonra aynı girdiyi aldıkları altı kare boyunca çıkış farkı ölçülür. Kodda ilk ölçüm indeksi 0. flashA, partial ve moving için darbe −2 ve −1 adımlarında. Kısmi ışık sağ yarıda, moving kamerası sürekli 5/8 piksel gider. flashB için aynı darbe −3 ve −2 adımlarında, −1 ilk ortak kare olduğu için ölçüm bir ortak kare geç başlar. İki başlangıç sırası da her iki parlama dizisinde bulunur.
- Toplam 1.584 hesaplama adımı. 960 hedef karşılaştırması ve 96 eş fark. Hazırlık karelerinden ölçüm bölümüne geçiş ilk farka dahil edilmez. Akış başına 23, eş başına 5 geçiş, toplam 1.000 geçiş. Yöntemler ayrı kare sayılmaz.
- İşaretli hata e için away = (|eₜ − eₜ₋₁| + |eₜ| − |eₜ₋₁|) / 2. Tek yönde sıfıra yaklaşan ize sıfır, işaret değişimine sıfırı geçtikten sonraki büyüklük, önce sıfıra inip dönen ize dönüş şiddeti yazılır. Sabit kalan büyük hata da sıfır away verebilir. Bu nedenle level (RMS), step (geçiş RMS) ve last (son kare RMS) birlikte okunur. away değerleri kanal ve geçiş başına ortalama artıştır. Tek yönde büyüme de ölçülür, bu tek başına görünür titreme anlamına gelmez.
- luma_away için 0,2126 R + 0,7152 G + 0,0722 B ve color_away için R−G ile B−G kullanıldı. rounded_away ve rounded_step ayrıca her iki görüntü RGB8’e yuvarlanınca aynı ölçümü tekrarlar. Diğer değerler 0–255 ölçeğinde kesirli kodlardır. Özetler dört koşul puanını eşit ağırlıkla ortalar. Ham koşul değerleri cases bölümündedir.
- V3 duvar onarımı, geniş destek kaybı, Look geçmişi ve gerçek ağ çıkarımı burada yoktur. Bu vekil modelde değişikliklerin kolayca tetiklenmesi veya görüntüye pahalıya mal olması araştırılır. Kare süresi ve gecikme bu deneyden çıkarılamaz.
