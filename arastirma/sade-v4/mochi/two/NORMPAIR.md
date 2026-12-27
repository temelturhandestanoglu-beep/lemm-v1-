# 2,00 · Tek artımdan iki ölçümün toplamı çıkarılabilir mi?

[Ön kayıt](NORM-PLAN.md) · [Hesap](normpair.py) · [Sonuçlar ve bölge hataları](normpair.json) · [Denetimler](test_normpair.py)

**Ortalama hata düştü, yerel güç kaybı büyüdü.** Eğitimde nötr ve renkli katkının enerjisini ayrı ayrı korumak, görüntü genelinde gerçek iki geçişin etkisine yakın sonuç verdi. İkinci artım gözlendiğinde kenar hatası yükseldi. İki durumda da gerçek etkinin yarısına ulaşamayan piksel sayısı arttı. Bu biçimiyle yöntemi bir sonraki gerçek ağ adayı olarak önermiyorum.

## Gözlem ve sınama

[Rota ve Aralık](README.md) merkez ve çevrenin tamamı desteksizken iki kez aynı artımı kullanır. Burada bu sınır durumunun 2F hesabını sınadım. Geçerli geçmiş hesaplarını, ağın zamansal davranışını veya kamera hareketini üretmedim.

[Üçüncü geçiş araştırmasındaki](../three/fit.py) aynı Small 310.9.16 Witcher 3 sahnesinin standard, natural ve cinematic JPEG'leri kullanıldı. [Altı dosyanın](../../koruma/pins.json) SHA-256 kimliği ve ilk iki panelde girdi X’in kullanılan bölümünün aynı olduğu denetlendi. İlk 192 satır atıldı. 8×16 adet 120×120 karonun her birinde [6,114)² içi alındı. Sıfır tabanlı satır ve sütun için (2·satır+sütun) mod 4 = 0 olan 32 konum × 3 stil eğitim, kalan 96 konum × 3 stil değerlendirme için. 288 bölgenin her birinde AMD ikinci geçişinin girdiyle ortalama kare farkı [önceki kayıtla](../three/fit.json) birebir eşleşti. Toplam 3.359.232 değerlendirme merkezi var. Stiller aynı konumu paylaşıyor.

X giriş, P ve Q kaydedilmiş birinci ve ikinci AMD çıkışı. Hedef S=Q−X. İlk gözlemde F=P−X, ikincide F=Q−P. Model her defasında yalnız X ve F alır. İkinci gözlem doğru P üzerindeki ağ artımını varsayar. Hatalı ilk geçiş üzerinden hesaplanan artım farklı olabilir. JPEG kodları kayıt öncesindeki sayılara tam erişim vermez. NVIDIA ikinci çıkışı N2 yalnız değerlendirme içindir. Sahne yeni veya bağımsız bir oyun testi sayılmaz.

## Hesap ve olanaksızlık sınırı

F’yi dik iki bileşene ayırdım. L, üç kanalın ortalamasını her kanalda tekrarlıyor. C = F−L, renk yönünü veriyor. Tahmin Ŝ = k₁ L + k₂ C. Eksik artım Ŝ−F olur. Her k aynı dört özelliğin ağırlıklı toplamı. m=ortalama(X)/255, r=‖X/255−m‖² için özellikler 1, 2m−1, r/(r+0,005) ve 1/√(1+‖F‖²/192). Katsayılar iki gözlem ve iki bileşen için ayrı, üç stilde ortak. Girdide ikinci bir geçiş veya eski sürüm yanıtı yok.

Her bileşen için eğitim matrisinin sütunları gözlenen bileşenin dört özellikle çarpımıdır. Hedef bileşen s, bu sütunların uzayına dik izdüşümü p olsun. En küçük kareler p’yi verir. Enerji koşulu ‖y‖=‖s‖ iken aynı uzayda ⟨s,y⟩ = ⟨p,y⟩ ≤ ‖p‖‖s‖. Dolayısıyla en düşük kare hatalı çözüm y = p·‖s‖/‖p‖. Bu eşitlik her pikselde ayrı güç ayarlamaz. Eğitim toplamını kırpma öncesinde korur. Nötr ve renkli bileşenlerin eğitim çarpanları ilk gözlemde 1,04487 ile 1,02588, ikincide 1,05517 ile 1,05741. Son noktada yalnız [0,255] kırpması var.

Daha iyimser bir tanıda her merkezde gerçek hedefi bilen iki bağımsız skaler katsayıya izin verdim. Bir gözlem bileşeni u ve hedefi v için kaçınılmaz kare hata ‖v‖²−⟨u,v⟩²/‖u‖². u sıfırsa hata ‖v‖². Bu çerçevede ham RMS alt sınırı ilk gözlem için 1,207, ikinci için 1,754 kod. Sınır aynı iki yönü kullanan kırpma öncesi tahminler için geçerlidir. Diğer yöntemlere veya RGB8 sonucuna genellenemez. F tamamen sıfırken gerçek toplamın sıfır olmadığı 72.646 ve 183.635 merkezde böyle bir kestirim eksik artımı üretemez.

## Ölçüler

Tabloda RMS hataları RGB8 kodu ölçeğinde, son kırpma sonrası ve depolama öncesinde. A2 hatası Q'ya, renk hatası Q'nun R−G ve B−G farklarına, kenar hatası Q'nun yatay ve düşey farklarına göre. Etki çıkışın X'e uzaklığı. Hedef Q etkisi **12,776**, doğrudan Q ile N2 arasındaki fark **1,715**. Son sütun 2F'ye göre A2 karesel hatası artan bölge sayısı.

| Gözlem | Hesap | A2 | N2 | Renk | Kenar | Etki | Kayıp / 288 |
|---|---|---:|---:|---:|---:|---:|---:|
| İlk | 2F | 4,286 | 4,376 | 4,283 | 3,668 | 14,846 | — |
| İlk | En küçük kareler | 3,311 | 3,406 | 2,786 | 3,038 | 12,451 | 17 |
| İlk | Enerji eşit | 3,353 | 3,449 | 2,828 | 3,123 | 12,909 | 13 |
| İkinci | 2F | 4,305 | 4,841 | 4,237 | 3,597 | 11,866 | — |
| İkinci | En küçük kareler | 4,090 | 4,615 | 3,973 | 3,440 | 11,989 | 65 |
| İkinci | Enerji eşit | 4,123 | 4,670 | 4,080 | 3,623 | 12,659 | 67 |

* Girişin üç kanalı da en fazla 48 kod olan gölgelerde A2 hatası enerji koşuluyla 2,901'den 2,359'a ve 2,828'den 2,707'ye indi. Buna rağmen standard stilinde satır 4, sütun 13 her iki gözlemde en yüksek bölge hatasını verdi. Tüm görüntüde tepe kanal hatası 63,200 ve 67,111 kod.
* Çıkış etkisinin RGB normu hedefin yarısı altında kalan merkezler ilk gözlemde 107.276'dan 181.210'a, ikincide 321.881'den 410.743'e yükseldi. Hedef yönüne ters etki sayıları 46.844'ten 66.731'e ve 99.311'den 125.872'ye çıktı. En az bir kanalı kırpılan merkezler 188.350'den 243.000'e ve 345.357'den 347.264'e yükseldi.
* Enerji eşitlenirken ikinci gözlemin kenar hatası üç stilden ikisinde arttı. Natural için 3,547→3,586, cinematic için 3,374→3,428, standard için 3,855→3,841. Ortalama etkinin korunması tek tek bölgelerin korunduğunu göstermiyor.
* Aynı X'te ilk ve ikinci gözlemden elde edilen iki tahmin arasındaki RMS fark 2F için 8,542, en küçük karelerde 6,894, enerji eşitlenince 7,192. FP16→RGB8 sonrası bir koddan büyük karşıt renk ayrımı son yöntemde 2.962.384 merkezde kaldı. Bu statik gözlem duyarlılığıdır. Kareler arası olay veya iz sayısı değildir.

Bir sonraki olası araştırma yalnız tek merkezde ölçek öğrenmek yerine komşularda aynı fazın gerçekten ölçülmüş artımını ve yerel yön uyumunu kullanabilir. Uygulanmadan önce doğru iki gerçek geçişin hareketli karşılığıyla yerel kayıp ve yön ayrı doğrulanmalıdır.

## Tekrar

```bash
cd /workspace/sade/arastirma/sade-v4/mochi/two
source /workspace/scratch/env.sh
ulimit -v 285000
taskset -c 0 nice -n 19 python3 -B -m unittest -v test_normpair
taskset -c 0 nice -n 19 python3 -B normpair.py /workspace/scratch/data --verify
```

Yedi birim testi enerji eşitliğini, kapalı çözümü, ham alt sınırı, eksik mertebeyi, kanal sırası ve sıfır ölçümü, faz ayrımını, kayıt ve örnek ayrımını denetler. Kaynak ve girdi özetleri [veride](normpair.json) kayıtlıdır. Yöntem yalnız işlemci tanısı olarak bırakıldı.
