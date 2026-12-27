# 24. seri öncesi · İki artıştan üçüncü adımın yönünü kestirmek

[Hata ayrıştırmasında](PAIRERROR.md) son karede kalan fark yalnız aynı kare gösteriminden geldi. [İki eksende](ORCHARDJAC.md) tek kanal artışının işareti iki eğrinin farkına bağlıydı. Şimdi kanalların birlikte yön değiştirdiği dönüşü modelleyeceğiz. Bu deney yalnız 3,00 geliştirme hesabıdır. Hareket sınavları, ayrılmış 288 bölge ve Loopshade örnekleri katsayı hesabına girmeyecek.

## Yerel dönüşüm

X→P→Q geçişlerinde ardışık katkılar a=P−X ve b=Q−P olsun. Yerel işlem yaklaşık sabit doğrusal bölüm T ve sabit öteleme ise b=T a. Sıradaki katkı c=T b. a ve b tek başına T'yi belirlemez. Aynı gözlemi açıklayan üç hipotezi ayrı deneyeceğiz.

1. **Sabit**. c=b. Son katkı yönü ve boyu korunuyor.
2. **Birinci derece düzeltme**. T birim matrise en yakın ve Ta=b şartını sağlayan dönüşüm olsun. T=I+(b−a)aᵀ/(a·a). Böylece c=b+(b−a)(a·b)/(a·a).
3. **Dönüş**. a,b düzleminde yönden bağımsız büyütme ve dönme. İz 2(a·b)/(a·a), determinant (b·b)/(a·a). İkinci dereceden matris özdeşliği T²−iz(T)T+det(T)I=0 ile c=(2(a·b)b−(b·b)a)/(a·a). Eşdoğrusal durumda da aynı ifade geçerli.

İlk yöntem dışında payda, D = a·a + 3/255² + maks(0,b·b−2a·a) ile düzenlenir. Bu değişiklik yalnız c−b farkına uygulanır. a çok küçükken veya katkı bir adımda çok büyüdüğünde b etrafında sonlu bir tahmin verir. Üç hipotezin çıktısı doğrudan eklenmeyecek. Her birinde tahminin kanal ortalaması ile sıfır ortalamalı bölümüne ayrı ağırlık öğreneceğiz. Sabit yönteme göre daha fazla serbest katsayı olmadan yön bilgisini sınayacağız.

## Deney

Orchard tek ekseninin 16 ortak terimi ile altı sınırlı renk eğimi korunur. Üç modelde 17 ortak ve 7 renk terimi, toplam 24 katsayı. Katsayılar 1/8192 ızgarasında. Yalnız faz 0'daki 96 eğitim bölgesi, üç stil, 15 ölçüt ve yedi hesap aşaması. Önceki 105 koşulun tümü geçerli. Yeni iki katsayı ideal adımın 0 ile 1 katı arasında. 96 bölge dışında, yerel düzlemde tekrarlanan rastgele dönme ve ölçekle üretilen 16.384 geçerli üçlüde üçüncü adım hatası da maliyete eklenecek. Sıfır düzeltmenin hata karesiyle normalize edilen terimin ağırlıkları 0, 0,25 ve 1. Her ayarda en çok dört tur. Eğitim aşamalarında gözlenen en büyük sapma bir sonraki turun kısıtına eklenir. Son adım kaydedilir. Eğitimde geçenler içinde saklanan sentetik RMS en düşük yol yalnız ileri tanı için işaretlenir. Geçemeyen, rakip veya erken denemeler saklanır.

Daha önce görülen ikinci bir sahneye göre ağırlık seçilmeyecek. Ayrı üretilmiş doğrusal olmayan görüntü dizileriyle genelleme sonradan sınanacak. İlk deneme ek bir görüntü örneği gerektirmez. Bu, performans ölçümü sayılmaz.
