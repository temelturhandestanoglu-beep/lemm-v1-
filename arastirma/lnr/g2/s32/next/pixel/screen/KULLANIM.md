# Aynı oyun karesinde yerel karar

## Neyin ölçüldüğü

Neverball 1.6.0 kaynak revizyonu `284c53808bd5fc29bc31f4adc6a55583f58d693f` ve önceki izinli çevrimdışı çalışma alanı gerekiyor. Her çağrı oyunu geçici dizinde yeniden derler. Mesa llvmpipe, özel Xvfb, 320×180 pencere, çevrimdışı rota 2. Oyunun kendisi ve kişiye ait ham kareler bu kayıtta bulunmaz. Bu bir açık geliştirme tanısıdır. Süre, fiziksel ekran, Silver ve yeni kilitli grup başarısı burada ölçülmüyor.

İlk düzen `PLAN.md`, ek müdahaleler `MASK.md` içindedir. Üç bölümdeki 18, 34 ve 52. oynanış kareleri tek lambalı koşulda 9, normal oyunda 9 örnek verir. Atrium ve Climb'da toplam 12 ek ardışık kare ana eşiklere katılmaz. Eşleştirme aynı süreçte, aynı kamera, fizik sayacı, sahne zamanı ve sabit pozlamada yapılır. Z ile P sunum RGB'si birebir olmalıdır. Aynı boyutlu X, D, E, B yeniden çizimleri ve yüksek örnekli T, U eşliği tam RGBA'da denetlenir. X ve Y dünya alfası korunur. Alfa biti bulunmayan pencere için yalnız yakalanan renk ve sabit alfa denetlenebilir. Kamera kararması, aynı fizik adımını iki defa sayma veya 1 kodu aşan CPU farkı geçersizdir. Görünür sayı X ile Y arasında farklı, Z ve P'de korunan orta yarıdaki RGB8 pikselleridir. En az 64 gereklidir. 96×96, dış 4 piksel, köşeler, 32'li karo eşikleri, yüksek kontrast, düz alan ve HUD etkisi ayrıca kaydedilir. HUD fark maskesi öğe kimliği vermez.

Tek lambada X ve N aynı çözünürlükte eksik ve tam ışığa karşılık gelir. L ve T aynı koşulların iki eksende iki kat örneklenmiş hedefleridir. Normal oyunda iki lamba da etkin ve X=N, T=L=U şarttır. Girdiler sRGB8'den doğrusal RGB'ye açılır. Dört örnek bu uzayda ortalanır. Ana ölçü tam kare üç kanal mutlak hata ortalamasıdır. Işık iç bölgesi için kanalların en büyük mutlak farkı T−L'de en az 0,01, L−X ve T−N'de en çok 0,01 olur. N=X ve T=L olan pikseller etkilenmeyen bölgedir. Ton tanısı tek bir parlaklık ölçeği ve kaymasıyla hedefi en küçük kareler yöntemiyle yaklaştırır, komşu parlaklık farkı hatasını önce ve sonra verir. Eşiklerde ham tam kare sonucu kullanılır.

Y oyunda çalışır. R42, R50 ve R52 bağımsız CPU yolu, F, S32 ve G32 donmuş ağırlıkları, öğrenci müdahaleleri ise eğitimdeki çıkarım kodu üzerinden aynı kayıpsız X'i alır. Ortalama müdahale ilk olarak yerel kapıyı kare içindeki kanal ortalamasına ayarlar. Etkisi CPU ile aynı yuvarlamada ölçülür. `same_as_Y` canlı piksel eşliği, `effect_T` kazanan ve kaybeden oranları, `gate` dağılımı, `intermediate` tensör kimlikleridir. Ek gölge, metal ve mermer bölgeleri çizimde fiziksel müdahale vekilleridir. Ekran koordinatındaki hareket için ardışık X'lerde en az bir doğrusal kanalda 0,025'i aşan fark, sabit alan için tam eşitlik kullanılır. `screen_motion` iki komşu karede (çıktı − hedef) değişiminin mutlak ortalamasıdır. Nesne kimliğine bağlı akış ve örtülme izi için geometriye sahip fiziksel ikizler gerekir.

## Çalıştırma

`g2` dizininden, önceden hazırlanmış yerel oyun SDK'sı ve Python ortamıyla çalışılır. Yalnız yeni özel dosya isimleri kabul edilir. Örnekteki model yolları araştırma ağacındaki donmuş ağırlıklardır. Genel okuma aracı için eğitim çıktısı gerekmez.

```sh
export PYTHONPATH="$PWD/s32/next/pixel:$PWD/s32/next:$PWD/s32:$PWD"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1
export MESA_SHADER_CACHE_DISABLE=true GALLIUM_DRIVER=llvmpipe
PY=../.work/fresh/bin/python3
K=s32/next/pixel/screen
D=.work/pixel/screen
M=s32/next/pixel/models/p07m.lnr
mkdir -p "$D"
"$PY" -B -m unittest screen.test_screen screen.test_review screen.test_viewjs screen.test_tracks
"$PY" -B -m screen.analyse "$K/p00.json"
"$PY" -B -m screen.analyse "$K/p06.json.gz"
"$PY" -B -m screen.p00 "$D/tekrar00.json"
"$PY" -B -m screen.paired s32/next/pixel/models/p01.lnr p01 "$D/tekrar01.json.gz"
"$PY" -B -m screen.paired s32/next/pixel/models/p06.lnr p06 "$D/tekrar06.json.gz"
"$PY" -B -m screen.extended "$M" p07m "$D/tekrar.json.gz" --viewer "$D/oyun.html"
"$PY" -B -m screen.analyse "$D/tekrar.json.gz" --model "$M"
"$PY" -B -m screen.review "$M" "$D/ikiz.html" --index 0
```

## Yerel karşılaştırıcı

Bir modern tarayıcıda üretilen HTML dosyasını doğrudan açın. Kaynaktaki `review.html` yalnız şablondur. Ağ erişimi, depolama ve ölçüm toplama yoktur. Oyun kayıtlı sayfa özel klasörde kalır. Örnek butonları `PLAN.md` kuralını izler, uygun kayıt bulunmazsa kapalıdır. Yöntemleri seçin ve ok tuşlarıyla ya da ortak zaman çubuğuyla iki paneli aynı anda ilerletin. Piksele tıklayıp büyütmeyi seçtiğinizde yatay veya dikey ±16 piksel parlaklık profili ham değerlerle güncellenir. Farklarda 1× ham değer, 4×, 16× ve 64× yalnız görüntü büyütmesidir. Yerel hata azalması yeşil, artışı kırmızıdır. Silver bulunmadığı için R paneli boştur.

`screen.review` yalnız `field.stage` fiziksel geliştirme ikizlerini kullanır. Gerçek oynanışta nesnesiz tam ikiz bulunmadığından iz panelleri boş kalır. Fiziksel ikizdeki düz ve ters izler `measure2` ile aynı yüzey, yaş, ışık değişmezliği ve eski renk yönüyle hesaplanır. Eski renge doğru izdüşüm kırmızı, karşı yön mavi, yetersiz destek gri gösterilir. 0 numaralı geliştirme örneğinde P07m ile 24 kare ve 18.701 geçerli iz pikseli üretildi. HTML özel çalışma dizininde doğrulanıp kaldırıldı. JavaScript sınaması yapay pikseller ve geçici bellek kullanan bir canvas taklidiyle çalışır. Bu test insan tercihi veya gerçek tarayıcı görüntü onayı vermez.

## Yardımcı P06 kaydı

`checkpoint.py` ek rotaların her birinde P07m oturumunun henüz kapatılmamış geçici ölçüm dizinindeki aynı 6 X üzerinde ayrıca P06'yı hesaplar. Bu çalışmada yalnız sayısal yardımcı dosyalar `atrium06.json.gz` ve `climb06.json.gz` kaldı. `screen.test_tracks` iki kaydın tüm kare özetlerini P07m ile karşılaştırır. Yeni bir eşli denemede özel dizini izlemek gerekmez. Aşağıdaki dar kapsamlı tekrar komutu bir kez yakalanan X'i iki yol için de kullanır. Yeni kamera süresi önceki oturumla birebir aynı olmak zorunda değildir. Yeni kayıtta ana 18 örnek bulunmaz.

```sh
"$PY" -B -m screen.replay_tracks "$M" s32/next/pixel/models/p06.lnr "$D/rotalar.json.gz"
```
