# Light32, fiziksel ışık ve malzeme çiftleri

[Ön kayıttaki](isik-on-kayit.md) sekiz eğitim ailesinden ikişer, sekiz geliştirme ailesinden birer dizi üretildi. Her biri 96×64 ve 24 kare. Toplam 384 eğitim ve 192 geliştirme karesi, her kareye ait nesnesiz ikiz ve ayrı nötr denetimler var. [Üretim denetimi](../evidence/light32.json) bu iki bölümü kapsar. Kör veri bu aşamada oluşturulmadı. [İlk üretim hatası](../evidence/light32-failures.md) ayrı tutuldu.

## Hedef

Özgün C++17 CPU çizicisi ortografik kameradan çıkan ışınlarla kutu ve elipsoitlerin en yakın kesişimini bulur. Arka plan, birleştirilmiş metal ve taş gövdeler, yüzü ve kıyafeti olan stilize bir büst, bitki, tel ve hareketli bir örtücü içerir. Her ailenin orta gövde kurulumu ayrıdır. Malzeme sınıfları ve çizici ortaktır. Fiziksel kamera konumu, zaman, örnek merkezi, malzeme, ışık rengi, pozlama ve kanal başına z/(1+z) ton dönüşümü aynı tutulur. Tışık, X'ten bir görüntü filtresiyle türetilmez. İki değer aynı yüzey kesişiminden hesaplanır. Törnek veya Silver R/R2 yerine kullanılamaz.

X doğrudan ışık, tek yönlü sert gölge, dolgu ışığı, sabit ortam terimi ve temel parlama kullanır. Tışık aşağıdaki altı bileşeni birlikte etkinleştirir. Tablodaki değerler sekiz geliştirme ailesinin sıfırıncı karesinde yalnız belirtilen bileşen açıldığında X'e göre ortalama mutlak RGB farkıdır. Doğrusal olmayan terimler nedeniyle toplanamazlar.

|Bileşen|Yöntem|Fark|
|---|---|---:|
|Gölge|Alan kaynağının beş yönünde doğrudan görünürlük|0,018349|
|Dolaylı ışık|Üç yarımküre ışınının gördüğü yüzeylerden tek sıçrama|0,004603|
|Pürüzlülük|Yerel pürüzlülükle değişen parlama üssü|0,002386|
|Yansıma|Metalde ayna yönünde görülen yüzey veya çevre|0,003093|
|Temas|Beş dünya biriminden yakın ikincil kesişimde ortam ışığı azalması|0,000258|
|Mikro ayrıntı|Saç, kumaş, taş ve bitkide değişen yüzey normali|0,004155|

Bu yaklaşık aydınlatma modeli tam çoklu sıçramalı yol izleme doğruluğu sağlamaz. Işık yönleri sabit örneklenir. Tüm ışınlar ikinci kez hesaplandı. Eğitim ve geliştirmede en büyük tekrar farkı 0 oldu. Bu sonuç sistematik örnekleme yanlılığını dışlamaz. Eğitimde tüm kanallara ortak 256 aralıklı monoton ton eğrisi uyduruldu. Geliştirme RGB hatası hamda 0,021191, eğride 0,024545 oldu.

## Hareket ve etiketler

0–2 sabit kamera, 3–6 kesirli kayma, 7–9 hızlı yatay dönme, 10–12 duruş, 13–15 ters hareket, 16 kararma, 17 flaş, 18 yaralanma rengi, 19 patlama, 20 hareket bulanıklığı, 21 parçacıklar, 22 duman, 23 kesme ve menü. Son dört görüntü olayı kontrollü görsel benzetimdir. 0 ve 23 sıfırlama. Kamera ve hareketli prizmanın birleşik rotası kümeler arasında ayrıdır. Tek kamera katsayısı 19 adımda tekrar edebilir. Düşey kamera hareketi bulunmadığından düşey yön alt grupları bu dizilerle doğrulanmaz.

|Anahtarlar|Anlam|
|---|---|
|x, t, x0, t0|FHWC doğrusal Rec.709 SDR float32. Son ek 0 hareketli prizmanın çıkarıldığı eş.|
|id, material, part|Örtücü kimliği 1, malzemesi 0. Malzemeler 1 ten, 2 saç ve tel, 3 kumaş, 4 metal, 5 taş, 6 bitki. Ayrıntı kimlikleri sırasıyla ten, göz, dudak, saç, kumaş, metal, taş, bitki, tel ve örtücü.|
|depth, depth0, uv|Kamera ışınında uzaklık, nesnesiz uzaklık, hareketi çıkarılmış dünya x ve y koordinatları.|
|mv, mv0, valid|Şimdiki pikselden önceki konuma x ve y piksel farkı ve ekran içi geçerlilik.|
|occluded, mixed, old, age|Önceki izdüşümde prizma tarafından kapanma, karışık örnek, en yakın eski X rengi, ilk açılıştan başlayarak geçerli yüzey yaşı.|
|shadow, contact, roughness|En az bir engelli ana ışık örneği, kısa ikincil kesişim ve yüzey pürüzlülüğü.|
|changed, hud, skin, ambiguous|Prizma dışında nesnesiz eşe göre gerçek X veya T farkı, arayüz, arayüz dışı ten, eğitim dışlama maskesi. Bu sürümde ambiguous yalnız HUD'ı dışlar.|
|time, camera, cut, flash, event|Saniye, kamera açısı ve merkez ötelemesi, sıfırlama, flaş ve olay aralığı.|

Yaş, önceki koordinata projeksiyon, derinlik ve yüzey kimliğiyle taşınır. Önceki pozitif ağırlıklı komşular çelişiyorsa örnek dışlanır. Tüm dizilerde ölçerin bağımsız yaş hesabı piksel piksel aynı çıktı. Geliştirme ailesi başına en az 3.327 yaş 1, 2.349 yaş 2, 4.005 geçerli 2→3, 12.273 yaş 7+ ve 3.673 koyu titreşim örneği var. Her malzemede en az 3.450 piksel var. Ham ikizlerin iki yönlü yaş 1 izi sıfırdı. Kusursuz kılavuzlar yalnız etiket. Stilize göz ve dudaklar gerçek insan kimliği veya mimik koruma kanıtı sağlamaz.

## Görüş alanı sınırı

Geliştirmede metal gövdeyi iki farklı yansıtma rengiyle tekrar çizdik. 5×5 X penceresi birebir aynı ve 17×17 penceresindeki en yüksek fark 0,01'den büyük 6.653 merkez bulundu. 2.580 merkezde T'nin en az bir kanalındaki fark 0,001'i geçti. İki görüntüye aynı yanıtı veren bir ağın ortalama mutlak hatası bu merkezlerde en az |T₁−T₂|/2 olur. Bölümlere eşit ağırlıkla ortalama alt sınır 0,001533. Bu iki özel görüntü eğitimde yer almaz.

Yüz ve merkez için 1920×1080 ile 2560×1440 görünümün doğal yatay örnek aralığında 96×64 ışın kırpmaları hesaplandı. Sekiz geliştirme sahnesi ve iki konumda iki çözünürlük için toplam 32 çiftin tekrarı aynıydı. Bunlar büyük kare sınırları içinde yeniden ışın izlenmiş bölgeler. Tam ekran oyun performansı veya modelin büyük çözünürlükteki kalitesi hakkında hüküm vermez.

## Yeniden üretim

`light32.py` ile `light32_rt.cpp` aynı dizinde olmalı. `g2` içinden Linux'ta NumPy ve g++ içeren yalıtılmış ortamda aşağıdaki komutlar kullanılabilir. Üreteç tek CPU iş parçacığı kullanır. Dosya ve kaynak özetleri doğrulanır. Tamamlanmış bölüm kayıtları kesinti sonrasında yeniden kullanılabilir.

```sh
export PYTHONPATH=s32:. PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -c 'import light32 as l; from pathlib import Path; [l.generate(s,Path(".work/light32-veri")/s) for s in ("train","dev")]'
python3 s32/light32_checks.py .work/light32-veri
python3 -m unittest discover -s s32/tests -p test_light32.py
```

`light32.neutral()` yedi X=T denetimi döndürür. Nötr basamak, ton merdiveni, mat yüzey, yüksek frekanslı ayrıntı ve renk ayrımını kapsar. `light32.components(spec)` tek tek aydınlatma yollarını denetler. Manifestteki `LicenseRef-LNR-Research-Generated` yalnız bu araştırmada sıfırdan üretilen sahneleri belirtir. Harici doku, karakter, oyun varlığı veya üçüncü taraf lisanslı veri kullanılmadı. Bu işaret kamuya yeniden dağıtım izni vermez.
