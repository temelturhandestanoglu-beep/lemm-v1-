# 21. seri öncesi · Yeni yüzey, boşluk ve güven

**Yeni yüzey işareti, geçmiş geri geldikten sonra da etkin kalabiliyor.** Açılan duvardaki 95.508 merkezin tamamında altı kare boyunca `n>0` ve `b=0` gözlendi. Dördüncü kareden itibaren hepsinde geçmiş geçerliydi. Aynı durum koyu yüzey aydınlanınca da görüldü. Yalnız bu üç işaretle aydınlanmayı açılan duvardan kesin olarak ayırmak mümkün değil.

[Ortak sayımlar](evidence/freshtrace.json), [Occupancy](OCCUPANCY.md) çalışmasının Larch için ürettiği [yerel yazılımsal Vulkan kaydından](evidence/occupancy.json) çıkarıldı. Bu kayıt Mesa 25.0.7 ve llvmpipe LLVM 19.1.7 ortamına ait. Üç işaret aynı pikselin aynı 24 bitlik kelimesinde bulunduğundan yeni Vulkan koşusu gerekmedi. Cedar için temiz kaynak karşılaştırması yapıldı. Mesa 25.2.8 ve LLVM 20.1.2 üzerinde Cedar’a ait ayrı sayısal ölçüm yok.

## Değişkenlerin ilişkisi

* `valid=v4_valid=usable` için [merkezin Trust değeri en az 0,999 ve üçüncü düzey çevre desteği 0,998’in üzerinde](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L747) olmalı. Koşul doğruysa erken dönüşte boşluk başlangıç değeri sıfırda kalır. Uzun yolda da `used=1`, dolayısıyla `b=0`.
* `b=v4_gap`, [yakın güven ortalaması ve geniş destekten](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L804) hesaplanır. Gerçek sayılarda `1−mix(wide,1,used)=(1−wide)(1−used)`. Geniş destek tam olduğunda merkezin geçmişi geçersizken de boşluk sıfır olabilir. Kayıtta karşılaştırma gerçek FP32 değeri üzerindedir.
* `n=g_new`, [beş konumun açılma bilgisinden](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L756) gelen `min(1,1.5 g_late)` ile başlar. Geçersiz merkezde geniş ve yakın desteğe göre yükselebilir. Gösterim aşamasında [çizgi bilgisi yoksa sıfırlanır](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L2063). Buradaki ölçüm bu son işlemden sonra, `v4_picture` içindedir.
* [Cedar](crownshader.py) ek katsayıyı `n(1−b)ρ` biçiminde kurar. Sinyal oranı ρ sıfır olabilir. İşaretlerin açık olması tek başına son pikselde değişim veya kalite kazancı anlamına gelmez.

[Denetim](freshtrace.py) Larch ve Cedar temiz kaynaklarının SHA-256 özetlerini kendi parite kayıtlarına bağlar. `v4_picture` gövdesi çıkarıldığında iki kaynak arasındaki tek fark, Cedar’ın tam uyumda erken dönüşten hemen önce `v4_change=0` yazmasıdır. Bu atama dışarıda tutulduğunda kalan kaynak metinleri birebir eşleşti. Bu karşılaştırma işaretlerin nasıl üretildiğini kapsar. Sürücüler arası sayısal özdeşliği veya iki adayın piksel çıktıları arasında eşitliği kanıtlamaz.

## Olaydan sonraki ilk altı kare

Kareler ışık değişiminden veya merkezde duvarın ilk kez tam görünmesinden itibaren sayıldı. Tablodaki bütün sütunlar **yalnız `n>0, b=0`** alt kümesini verir. Duvar sayıları iki hız, üç yüzey ve iki vekil ağdan geliyor. Işıkta bu koşula yalnız koyu yüzeyin aydınlanması girdi. Bu yüzey iki ağda toplam 154.088 merkez içeriyor. Geçerli ve geçersiz sütunları `valid` değerine göre ayrıldı. `n=1` sütunları iki grubun tam işaretli alt kümelerini birlikte verir.

| Kare | Duvar geçersiz | Duvar geçerli | Duvar n=1 | Koyu aydınlanma geçersiz | Koyu aydınlanma geçerli | Koyu aydınlanma n=1 |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 95.508 | 0 | 92.030 | 72.164 | 0 | 67.036 |
| 2 | 61.520 | 33.988 | 88.416 | 0 | 127.626 | 53.808 |
| 3 | 3.782 | 91.726 | 39.744 | 0 | 114.102 | 0 |
| 4 | 0 | 95.508 | 0 | 0 | 105.408 | 0 |
| 5 | 0 | 95.508 | 0 | 0 | 96.702 | 0 |
| 6 | 0 | 95.508 | 0 | 0 | 86.598 | 0 |

* Koyu aydınlanmanın ilk karesinde tablonun dışında kalan 81.924 merkezin tamamında geçmiş geçersiz, `n>0` ve `0<b<1`. İkinci kareden başlayarak geçmişin tamamı geçerli ve boşluk sıfır. Dolayısıyla `b=0` kesişiminin büyümesi, yeni yüzey işaretli merkez sayısının arttığı anlamına gelmez.
* Diğer iki yüzeyin aydınlanması, üç kararma ve üç kısa parlama koşulunda ilk karedeki 1.232.704 merkezin tamamında `b=1,n=0`. Bir kare ötelenmiş parlama da aynı sonucu verdi (462.264 merkez). İzleyen beş karede bu koşullarda `valid=1,b=n=0`.
* Tüm olaysız eşlerde altı kare boyunca `valid=1,b=n=0`. İki ağın dört değişkenli sınıf sayıları her koşul, eş ve karede ayrı ayrı eşleşti. Bu sayımlar aynı konumdaki piksellerin her iki ağda da birebir eşleştiğini göstermez.

## Hangi ayrım mümkün?

İlk karede `n=1,b=0,valid=0` üçlüsü duvarda 92.030, koyu aydınlanmada 67.036 kez gözlendi. Bu kesin uç değerler aynı olduğundan yalnız üç girdiden kurulan bir karar iki gruba aynı yanıtı verir. Ayrıca `!valid` koşulu dördüncü kareden itibaren bütün duvar örneklerini dışlar.

Merkez Trust değeri ilk karedeki ayrımı güçlendiriyor. `n>0, b=0` alt kümesinde duvarın 95.508 merkezinin tamamında Trust sıfır. Koyu aydınlanmanın aynı alt kümesinde 7.776 merkezin Trust değeri sıfır, 64.388’inin sıfırla bir arasında. Trust eklendiğinde de `n=1,b=0,valid=0,Trust=0` hücresinde **92.030 duvar ve 7.760 ışık** gözlemi çakışıyor. İkinci kareden itibaren tablonun iki tarafında da merkez Trust bir. Bu nedenle merkez Trust ve çevreye de bakan `valid` farklı soruları yanıtlıyor. Bu çalışma yeni aday, görüntü kalitesi veya hız sonucu içermiyor.

## Tekrar

Odak dizininde `python3 -B freshtrace.py` arşiv özetlerini, 216 olası sınıf birleşimi için çözümleyiciyi, dört ayrı değişkenin önceki kenar toplamlarını ve yeni kaydın tamamını denetler. `cells` sırasıyla boşluk sınıfı, yeni yüzey sınıfı, geçerlilik, Trust sınıfı ve adet içerir. İlk iki alanın sıfır ve bir değerleri tam, araları dört aralıkta kayıtlıdır. Trust için sıfır, açık aralık ve bir ayrı tutulur. Geçerliliğe göre çift sayılarda ilk değer geçersiz, ikincisi geçerlidir.

İki temiz kaynakla ek denetim ve aynı kaydı yeniden üretme komutları aşağıdadır. İlgili kopyalar yoksa depo kökünde `crownshader.py` için geçici hedef vererek her iki kaynağı yeniden üretmek mümkündür.

```bash
source /workspace/scratch/env.sh
cd arastirma/sade-v4/odak
taskset -c 3 python3 -B freshtrace.py --clean \
    /workspace/scratch/init20/larch_clean.comp \
    /workspace/scratch/init20/cedar_clean.comp --write
taskset -c 3 python3 -B freshtrace.py
```
