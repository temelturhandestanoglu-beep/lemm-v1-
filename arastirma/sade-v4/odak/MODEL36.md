# 36 · Tek gözlemin belirlemediği iki artım

**İki geçişte de büyümeyi gözlenen artımla sınırlayan modeli önermiyorum.** Tek bir ölçümden matematiksel olarak tutarlı bir en kötü durum sınırı çıkarılabiliyor. Fakat sıcak çizgide güvenilmeyen 26 ikinci yuva örneğinin tamamında temiz ilk yeşil katkı, gözlenen yeşil katkıdan büyük. Bu nedenle sınırın varsayımı kırılıyor. Kırmızı uçta azalan hataya karşılık yeşil ve mavi hata büyüyor.

Bu çalışma [açılmış gösterim izleri](WIRETRACE35.md) üzerinde bir CPU tanısıdır. Yeni yöntem puanı, gölgelendirici değişikliği, ağ veya Vulkan çağrısı yok. Girdi olarak yalnız merkez X, ağın girdisi I ve ağın taze artımı F kullanıldı. Temiz eş yalnız hata hesabında yer aldı. Katsayı seçimi veya sahneye göre ayarlama yapılmadı.

## Tek kanalda açık varsayımlar

X, I ve I+F birim aralıkta. F negatifse X ve I’yi 1 çevresinden yansıtıp ilk ve son görüntüleri çıkışta geri yansıtıyorum. Böylece hesap pozitif yönde. Yansıtılmış değerler x, i ve m = |F| olsun.

Aynı artım işlevi iki kez uygulansın. `T(z)=z+D(z)`, `P=T(x)`, `Q=T(P)`. Üç varsayım var.

1. Ölçüm korunur, `D(i)=m`.
2. İşaret değişmez, artım büyümez ve kutu aşılmaz, `0 ≤ D(z) ≤ min(m,1−z)`.
3. Girdinin her bir kodluk değişiminde artım en çok bir kod değişir, `|D(z)−D(w)| ≤ |z−w|`. Bu son koşul [sonlu değişim öncülünden](FINITE26-PLAN.md) geliyor. Gerçek ağ için kanıtlanmış bir özellik değil.

Tüm kanallar ve iki ara görüntü üzerindeki en büyük mutlak hatayı en aza indiriyorum. Kanal başına bağımsızlık nedeniyle üç skaler çözüm birlikte RGB için de bu amacı sağlar. Kırmızıya özel seçim yok. Bölme yalnız pozitif sabitlerledir.

## Çözüm ve sınır

Her kabul edilebilir T iki uç işlev arasında kalır.

```text
L(z) = z + max(0, m − |z−i|)
U(z) = min(1, z + m)
a = L(x)     b = U(x)
c = L(a)     d = U(b)
```

Her iki uç da sınıfa ait ve T azalmayan bir işlev. Dolayısıyla P için [a,b] ve Q için [c,d] tam aralıklar. Uç çiftleri (a,c) ve (b,d) aynı anda elde edilebilir. Ancak iki bağımsız orta noktanın aynı işlevden gelmesi garanti değil. Örneğin x=0,2, i=0,4 ve m=0,3 için kutu ortası P=0,4, Q=0,65. P=i olduğundan Q=0,7 olmalıydı.

Bir tahminin tek bir işlevle tutarlı olması için `a ≤ P ≤ b` ve `L(P) ≤ Q ≤ min(U(P),3P−2x)` gerek ve yeterli. Son terim iki artım arasındaki Lipschitz sınırından çıkar. Üç gözlem noktasının artımlarını doğrusal parçalarla bağlamak ve uçlara doğru geçerli alt zarfla uzatmak yeterli.

En küçük olası yarıçap önce `R=max((b−a)/2,(d−c)/2)`. [a,b] aralığı i’nin tek yanında kalıyorsa L bu parçada dışbükey, iki üst sınırın minimumu içbükey. Kutu orta noktası yeterli. Yalnız `a<i<b` durumunda ek kısıt gerekiyor.

```text
R = max(R, min(2(i−a), 2(b−a)/3))
P = max(a, b−R, (d−R+2x)/3, min((a+b)/2, a+R/2))
Q = clamp((c+d)/2, L(P), min(U(P),3P−2x))
```

Çapraz durumda `L(P)=min(i+m, c+2(P−a))`. En kötü hata R olacaksa `P≥b−R` ve `L(P)≤c+R` gerekir. Birincisini ikinciye koyunca ya R≥2(i−a) ya da R≥2(b−a)/3 gerekir. Formüldeki P bu alt sınırı gerçekleştirir. P’nin son iki alt sınırı Q’nun en az d−R olmasını sağlar. Burada `c=3a−2x` ve `d−c≤2R`. Seçilen Q bu izinli aralık içindedir. Böylece R hem alt sınır hem ulaşılabilir hatadır. Her kanalda R≤m. Bu güvence yalnız varsayılan sınıfta, **gösterim öncesi** geçerlidir.

İlk uygulamada eşit yarıçaplı çözümlerden seçim, yatay parça sınırındaki kayan nokta karşılaştırması yüzünden yansıtınca değişebiliyordu. Yukarıdaki aralık hesabı bunu kaldırdı. Aşağıdaki sonuçlar son uygulamadan.

## Doğruluk ve karşı örnek

[Hesap](model36.py) açık olayda tepe ve taşıma yolu etkin, geçmiş geçersiz, boşluk sıfır, güvenilir eş ve yeniden kullanım bulunmayan örnekleri alıyor. Karşılıkta geçerli geçmiş ve kapalı taşıma yolu aranıyor. Hedef, o anki temiz eşin `first` ve `o` ara değerleri. Ölçü her ara görüntü için RGB bileşenleri boyunca RMS ve tüm P,Q bileşenlerinin en büyük mutlak hatası, 255 ile çarpılmış kod cinsinden. F satırı, aynı F’nin iki kez eklenip her defasında kutuya alınması. Gerçek son gösterimin renk veya hareket puanı buradan çıkarılamaz.

|Açık kayıt|Örnek|Yaklaşım|P RMS|Q RMS|Tepe|
|---|---:|---|---:|---:|---:|
|Drift yuva 1|26|Kayıtlı Pinion|3,499|6,385|11,381|
|Drift yuva 1|26|Doğrudan F|3,002|3,030|8,591|
|Drift yuva 1|26|Minimaks|5,132|6,577|18,054|
|Drift yuva 0|38|Kayıtlı Pinion ve F|0|4,170|7,097|
|Drift yuva 0|38|Minimaks|0|5,232|7,408|
|[Fener](SHADEPROBE30.md) yuva 0|8|Kayıtlı Shuttle|0|1,978|3,088|
|Fener yuva 0|8|Doğrudan F|0|2,328|3,611|
|Fener yuva 0|8|Minimaks|0|5,829|8,934|

Drift yuva 1’de iki ara görüntü birlikte ele alındığında kanal RMS değerleri Pinion’da (8,664, 1,860, 0,998), minimaksta (4,550, 8,288, 3,872). Tek örnekteki en büyük bileşen hatası Pinion’a göre 21 kez azalıyor, 5 kez artıyor. Doğrudan F’ye göre 26 örneğin hepsinde artıyor. Örnekler önceden seçilmiş zor merkezler. İçlerinde aynı dünya merkezinin birden fazla yaşı var.

- **Gerçek karşı örnek** (264,109), kare 17. Yeşil F=+9,463 kod. Temiz ilk katkı +17,307. İkinci görüntünün yeşil hatası −18,054 kod. Aynı kanalda kayıtlı Pinion −3,659, doğrudan F −8,591. Mutlak katkıyı |F| ile sınırlayan her yaklaşımda doğru ilk katkı izin verilen bölgenin dışında kalıyor.
- **Tanımlanabilirlik sınırı** x=0,2, i=0,6 ve m=0,2. Aynı gözlemle iki geçerli çift (0,2, 0,2) ve (0,4, 0,6). İkinci görüntü için hiçbir kestirim her iki olasılıkta da 0,2’den az hata veremez.

Kanal başına kuvvetli bir üst sınır, bilinmeyen iki gerçek ağ yanıtını tek başına açıklamıyor. Özellikle yuva 0’da ilk görüntü tam ölçülüyken, karşı katkı sıkça farklı büyüklükte. Bu nedenle aynı kuralı her iki yuvaya ve tüm renklere taşıyacak bir shader çalışması önermiyorum.

## Tekrar

[Altı sınama](test_model36.py) sonlu ızgarada uç tanıklarını, yarıçapın küçültülemeyeceğini, ölçüm uyumunu, 10.000 rastgele yansıtmayı ve sabit iki kayıt kimliğini denetler.

```sh
source /workspace/scratch/env.sh
taskset -c 3 nice -n 18 python3 -B -m unittest -v test_model36.py
taskset -c 3 nice -n 18 python3 -B model36.py
```
