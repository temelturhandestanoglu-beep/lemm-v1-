# Canopy · Hareketle değişen merkez ve dışarıdan gelen renk

[Bağımsız sahne](CANOPY-SCENE.md), [karşılaştırıcı](canopy.py) ve [doğrulayıcı](test_canopy.py) yalnız 3,00 düzeyini kapsar. [Girdi sabitlemesinin](CANOPY-SCENE.md) ardından dört aday ve ölçüm kodu d2490d8 sürümünde sabitlendi. [Tam kayıt](evidence/canopy.json) her koşulun hem ham hem FP16 → RGB8 sonuçlarını içerir.

## Tasarım

Üç görüntü dizisi birbirinden bağımsız işlenir. `event` karakter, bitki ve kayanın birlikte görüldüğü olaydır. `hue` dizisinde yalnız boyalı parçalar eş parlaklıkta başka bir renge dönüşür. `wall` karakter ve bitki çıkarıldığında kalan kaya ve gölgedir. Her dizide iki boyut, iki kare hızı, iki ağ vekili, iki başlangıç fazı ve iki hareket rehberi 32 koşul oluşturur. Bir dizide 928 kare, 1.027.296 piksel ve 425.600 ölçüm merkezi vardır.

[Fern](FERN.md) ve [Ridge](RIDGE.md) ile aynı gösterim vekili kullanılır. Her karedeki hedef, o anki girdiye aynı [hesabın](../koruma/quiet/quiet.py) üç kez uygulanmasıdır. Geçmişte iki fazın katkıları ayrı tutulur. Katkılar seçili hareket vektörüyle çift doğrusal örneklenir ve güvenle çarpılır. Faz 0, X görüntüsünü işler. Faz 1, X ile eldeki ilk katkının sınırlandırılmış toplamını işler. Karşı katkıya geçici olarak 0,6 × (1 − güven) × güncel artış eklenir. Bu ekleme ve gösterilen çıktı geçmişe yazılmaz.

Yöntemlerin girdileri X, P, Q, boş alan, faz, karşı geçmiş, kendi geçmişi, güven, 1 − güven ve seçili hareket vektörüdür. Isınmadan sonraki iki karede boş alana yapay veri vermek dört yeni yöntemin sonuçlarını değiştirmemelidir. Hedef, V3 çıktısı, eş görüntüler, diğer rehber ve maskeler girişlerde yoktur. V3 karşılaştırma için son hesaplanır.

Güven tam olduğunda bu CPU vekilinde hem `gap` hem `age` sıfırdır. Elm ile Cedar, Pine ile Spruce bu merkezlerde ayrı ayrı birebir eşleşmelidir. Kenar ve zamansal değişim ölçülerinde komşu veya önceki merkezi farklı güven düzeyleri etkileyebilir. Shader’da `gap = 0` iken `g_new > 0` olabilen durumları bu CPU vekili üretmez. Önceki giriş merkezi ile fark da verilmez. Kullanılamayan geçmişin bağımsız onarım denemeleri bu sahne puanlarına katılmaz.

## Merkez değişimini renk bulaşmasından ayırma

- **Gerçek merkez değişimi** için açık ekranda kamera ötelemesi, gölgenin ilerlemesi ve iki etkinin birleşimi ayrı izlenir. `screen_error`, ardışık iki çıktının farkından üç geçişli hedeflerin aynı ekran noktasındaki farkını çıkardıktan sonra kalan ortalama mutlak RGB hatasıdır. Sabit bir merkezde bile komşunun değişmesi hedefi etkileyebilir.
- **Duvar izi** için açık merkezlerde `event` ile `wall` ve ayrıca `hue` ile `wall` karşılaştırılır. `trail` doğrudan çıktı farkının, `pair_error` iki hedefin farkı çıkarıldıktan sonra kalanın ortalama mutlak RGB değeridir. `flat_reveal` aynı fiziksel duvar parçasının ilk açılmasını, `flat_trail` önceki üç kareden birinde karakter görülen ve şimdi dört komşusu açık olan düz ekran merkezlerini izler.
- **Renk tepkisi** için güncel merkez RGB’si eşitken `event` ile `hue` çıktıları karşılaştırılır. `hue_rgb` üç kanaldaki, `hue_colour` R−G ve B−G farklarındaki ortalama mutlak değişimdir. `leak_rgb` ve `leak_colour` hesaplanırken iki hedefin farkı da çıkarılır.
- **Uzak merkezlerde** iki giriş, üç yatay veya dikey komşu adımı içindeki tüm piksellerde eşittir. `hue_remote` içindeki 223.576 merkezde ve bunun bir kare önce boya yakınında kalan 6.168 merkezlik `hue_departed` alt kümesinde hem giriş hem üç geçişli ham hedef birebir eşleşmelidir. Eşitlik denetimi yuvarlamadan önce yapılır. Bu durumda doğrudan renk tepkisi ile hedef farkından arındırılmış tepki aynı değeri verir.

## Ölçüler ve kayıt düzeni

Görüntüler ve hedefler iki kez puanlanır. Ham değerler 255 ile çarpılır. İkinci değerlendirmede önce FP16’ya, sonra RGB8’e yuvarlanır. Eşit uzaklıkta çift kod seçilir. Her koşulda başlangıçtaki dört kare ve dıştaki beş piksel çıkarılır.

RGB, ortalama mutlak kanal hatasıdır. RMS, ortalama kare hatanın kareköküdür. Zaman, işaretli hatanın doğru rehberle taşınan önceki hatadan farkının RMS değeridir. Y, 0,2126 / 0,7152 / 0,0722 ağırlıklı parlaklıktır. Sağ ve alt komşuyla hesaplanan kenar ölçüleri iki noktası da iç bölgede kalan farkları kullanır. Toplu ortalamalarda merkezler, kenar ölçülerinde ise geçerli komşu çiftleri eşit ağırlık alır. RMS birleştirilirken önce kareler ortalanır.

Yeni adım ve renk olayları, ilgili ölçü V3’te değişmezken adayda bir kodu aşan örneklerdir. RGB ve renk için sırasıyla üç kanalın ve iki kanal farkının en büyük mutlak değişimi alınır. `new_hue_*` iki farklı boya çıktısını, `new_leak_*` bu çıktıların hedef çıkarıldıktan sonraki farkını sayar. Bu iki sayaç aynı kareye ait eşler arasındadır. `new_fixed_*` ekran merkezindeki, `new_moved_*` hareketle hizalanmış değişmeyen girişteki zaman adımlarını sayar. `clear` içindeki adımlar ardışık iki karede açık olan ekran noktasında olay−duvar farkını, `final` adımları sabit bölümde doğrudan çıktıyı kullanır. Yeni alan eşiği iki kod, sayısal karşılaştırma payı 10⁻¹⁰ koddur. Kabul eşikleri değişmez.

Kayıtta `event` ana gövdedir. `hue` ile `wall` ayrı alt kayıtlardır. Koşullar boyut, kare/s, ağ, başlangıç fazı ve rehber sırasıyla adlandırılır. `cases` içinde her maske iki kodlamada ayrı saklanır. `peaks` altında her tepe ve V3’e göre en büyük artışın aynı konumdaki karşılığı bulunur. İndisler sıfırdan başlar. Konum sırası koşul, kare, x ve y’dir. Kare ölçülerinde x ve y için −1 kullanılır.

Kare hatası o karede seçili merkezlerin RGB RMS değeridir. 5 × 5 bölgede her kanalın işaretli hatası önce pencere içinde ortalanır, ardından üç ortalamanın RMS değeri alınır. Pencerenin merkezi ilgili maskede, pencerenin tamamı beş piksel iç sınırda kalır. Duruş ve yeniden başlama ayrı maskelerdir. Tepe alanında sıfır kalan yeni olay değeri bir olay adresi sayılmaz.

## Sınırlar

Sahne sentetiktir. Kısmi kaplamada en çok alanı kaplayan düzlemin vektörü kullanılır. Bir pikseldeki farklı yüzeyler tek vektörle tam izlenemez. Gerçek ağ, oyun içi güven kestirimi, hareketli NVIDIA referansı ve donanım performansı bu ölçümde yoktur.

## Aritmetik denetimi

Aşağıdaki komut `odak` dizininde yalnız yapay sayıları kullanır.

~~~sh
source /workspace/scratch/env.sh
taskset -c 1 python3 -B test_canopy.py Arithmetic -v
~~~

## Sonuçlar

**Dört yeni aday 32 koşulun tamamında zamansal RMS’yi düşürdü. Aynı 32 koşulun tamamında genel ve duruş sonrası RGB hatasını artırdı.** FP16 → RGB8 ölçümünde V3’e göre zamansal hata %18,63 ile %19,62 arasında azaldı. Genel mutlak RGB hatası %15,88 ile %17,07 arasında, duruş sonrası hata ise %47,00 ile %47,55 arasında arttı. Dört aday da gerileme içeriyor.

- **Güven sıfırken** V3’ün ortalama mutlak RGB hatası 2,7975 koddu. Elm ve Cedar 1,9174, Pine ve Spruce 2,0248 verdi. Dört aday da bu maskede 32 koşulun tamamında iyileşti. Tam güvende dördünün de 32 koşulda hatası arttı.
- **Karakterin veya bitkinin açtığı duvarda** ilk fiziksel açılmada iz V3’te 1,1686, Cedar’da 1,2295 koddu. Cedar 30 koşulda kaybetti. Karakter geçtikten sonra dört komşusu da açık olan düz duvar merkezlerinde iz 0,1097’den 0,0997’ye düştü. Bu alt kümede 12 koşulda artış kaldı.
- **Giriş ve hedef eşitken** iki boya arasındaki uzak renk farkı V3’te 0,0013083 koddu. Elm, Cedar, Pine ve Spruce sırasıyla 0,0011227, 0,0011182, 0,0011160 ve 0,0011137 verdi. Ortalamaları daha düşük olsa da V3’ün renk farkı sıfırken bir kodu aşan 4, 4, 5 ve 5 yeni olay görüldü. Bunların tamamı bir önceki karede boya yakınında olan alt kümedeydi. Ham ölçümün kendi V3 sabitlik koşulunda bu eşik hiç aşılmadı. Ham ve yuvarlanmış sabitlik kümeleri farklı olabileceği için bu karşılaştırma tek başına nedenin yuvarlama olduğunu göstermez.
- **Yerel gerileme** 45 × 30, 30 kare/s, ince ağ, faz 0, 4. karenin (7, 14) merkezinde en yüksek düzeye ulaştı. Doğru rehberle Elm ve Cedar 5 × 5 alan hatasını 0,3816’dan 2,6972’ye, bozuk rehberle Pine ve Spruce 0,7909’dan 3,1060’a çıkardı. Kameranın yeniden başladığı sıradaki en büyük alan gerilemesi dört adayda da 45 × 30, 45 kare/s, ince ağ, faz 0, doğru rehber, 22. kare ve (27, 14) merkezindeydi.

Kayıttaki sıra V3, Shield, Galena, Mica, Jasper, Willow, Larch, Elm, Cedar, Pine ve Spruce’tur. [Dondurulan eğitim planında](CROWN-PLAN.md) Elm ve Cedar 7,46, Pine ve Spruce 7,38 sınırıyla seçildi. Cedar ve Spruce geçerli geçmişin ağırlığı ve yeni yüzey miktarı aynı anda sıfırdan büyük olduğunda ek düzeltme uygulayabilir. Kısmi güvenli bir merkezde geçmiş katkısı bulunduğu halde aynı fazın önceki artışı güncel hareket düzeltmesi için geçersiz olabilir.

### Olay görüntüsü

İlk tablo FP16 → RGB8, ikinci tablo ham 8 bit birimindedir. R−G, B−G ve Y sütunlarında ortalama mutlak hata gösterilir.

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,0337 | 2,5964 | 1,2974 | 1,4715 | 0,8730 | 1,8194 |
| shield | 2,0411 | 2,6073 | 1,3587 | 3,3765 | 1,6079 | 1,1021 |
| galena | 3,0771 | 3,8301 | 1,1666 | 2,3288 | 1,1833 | 2,6586 |
| mica | 3,0583 | 3,8341 | 1,0187 | 2,1844 | 1,1268 | 2,6858 |
| jasper | 2,6836 | 3,2813 | 1,0814 | 3,0984 | 1,1595 | 1,9901 |
| willow | 1,9881 | 2,4816 | 1,0434 | 1,6235 | 0,8638 | 1,7060 |
| larch | 2,4220 | 2,9397 | 1,1243 | 1,8561 | 0,9650 | 2,0826 |
| elm | 2,3570 | 2,8525 | 1,0557 | 1,8321 | 0,9693 | 2,0135 |
| cedar | 2,3566 | 2,8519 | 1,0546 | 1,8312 | 0,9689 | 2,0133 |
| pine | 2,3808 | 2,8674 | 1,0442 | 1,6583 | 0,8944 | 2,0792 |
| spruce | 2,3805 | 2,8668 | 1,0429 | 1,6572 | 0,8940 | 2,0791 |

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,0164 | 2,5461 | 1,2162 | 1,4729 | 0,8351 | 1,7870 |
| shield | 2,0486 | 2,5737 | 1,2781 | 3,4004 | 1,5426 | 1,0733 |
| galena | 3,0730 | 3,8117 | 1,0846 | 2,3226 | 1,1780 | 2,6381 |
| mica | 3,0645 | 3,8196 | 0,9146 | 2,1788 | 1,1309 | 2,6664 |
| jasper | 2,6725 | 3,2469 | 0,9929 | 3,1087 | 1,1417 | 1,9555 |
| willow | 1,9706 | 2,4353 | 0,9438 | 1,5968 | 0,8077 | 1,6902 |
| larch | 2,3864 | 2,8829 | 1,0328 | 1,8939 | 0,9172 | 2,0463 |
| elm | 2,3419 | 2,8087 | 0,9526 | 1,8562 | 0,8973 | 2,0082 |
| cedar | 2,3415 | 2,8080 | 0,9513 | 1,8550 | 0,8969 | 2,0080 |
| pine | 2,3550 | 2,8130 | 0,9457 | 1,6839 | 0,8328 | 2,0609 |
| spruce | 2,3547 | 2,8123 | 0,9443 | 1,6827 | 0,8324 | 2,0608 |

### Diğer iki girdi

Buradan sonraki tablolar FP16 → RGB8 ölçüleridir. Önce aynı parlaklıktaki diğer boya, ardından karakter ve bitki çıkarılmış duvar gösterilir.

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,1304 | 2,7806 | 1,4981 | 1,4464 | 0,9085 | 1,9084 |
| shield | 2,0985 | 2,6925 | 1,4470 | 3,2994 | 1,6901 | 1,1598 |
| galena | 3,1468 | 3,9065 | 1,2940 | 2,2205 | 1,2274 | 2,7396 |
| mica | 3,1197 | 3,8952 | 1,1417 | 2,0588 | 1,1624 | 2,7615 |
| jasper | 2,7916 | 3,4481 | 1,2875 | 3,0436 | 1,2093 | 2,0844 |
| willow | 2,0680 | 2,6072 | 1,1918 | 1,5706 | 0,8960 | 1,7861 |
| larch | 2,4967 | 3,0442 | 1,2503 | 1,7900 | 1,0046 | 2,1504 |
| elm | 2,4414 | 2,9696 | 1,2007 | 1,7853 | 1,0071 | 2,0837 |
| cedar | 2,4408 | 2,9684 | 1,1983 | 1,7844 | 1,0067 | 2,0834 |
| pine | 2,4634 | 2,9849 | 1,1934 | 1,6107 | 0,9278 | 2,1481 |
| spruce | 2,4629 | 2,9838 | 1,1908 | 1,6097 | 0,9273 | 2,1479 |

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,9084 | 2,4225 | 1,0146 | 1,2154 | 0,7504 | 1,6857 |
| shield | 1,9689 | 2,5023 | 1,1946 | 3,2625 | 1,6138 | 0,9976 |
| galena | 2,9696 | 3,7131 | 0,8233 | 2,0590 | 1,0836 | 2,5451 |
| mica | 2,9548 | 3,7326 | 0,6470 | 1,9046 | 1,0169 | 2,5748 |
| jasper | 2,5898 | 3,1518 | 0,7425 | 2,8621 | 1,0469 | 1,8718 |
| willow | 1,8793 | 2,2742 | 0,6839 | 1,3439 | 0,7373 | 1,6081 |
| larch | 2,3182 | 2,7601 | 0,7662 | 1,5426 | 0,8369 | 1,9899 |
| elm | 2,2599 | 2,6871 | 0,7173 | 1,5588 | 0,8535 | 1,9180 |
| cedar | 2,2597 | 2,6869 | 0,7174 | 1,5583 | 0,8533 | 1,9180 |
| pine | 2,2825 | 2,7050 | 0,6957 | 1,3746 | 0,7712 | 1,9810 |
| spruce | 2,2823 | 2,7048 | 0,6957 | 1,3740 | 0,7710 | 1,9810 |

### Geometri ve hareket evreleri

İlk tabloda iki katmanın örtüşmesi ile kaplaması çok küçük olan yapı ayrı tutulur. İnce sütunu 16 alt noktadan en çok dördü ön plan olan merkezleri, sınır ise kısmi kaplamaların tümünü içerir. Düz sütunu gölgesiz düz duvardır.

| Yöntem | Karakter | Saç | Bitki | Örtüşme | İnce | Sınır | Düz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,9098 | 2,2235 | 2,1245 | 3,1108 | 2,2403 | 2,3217 | 1,9441 |
| shield | 2,4912 | 2,0130 | 2,0851 | 2,6203 | 2,2234 | 2,1990 | 2,2948 |
| galena | 3,7430 | 3,1114 | 3,0747 | 4,0350 | 3,3793 | 3,2673 | 3,2530 |
| mica | 3,6413 | 3,1036 | 3,0182 | 3,8239 | 3,3989 | 3,2068 | 3,2253 |
| jasper | 3,1974 | 2,5183 | 2,6522 | 3,2481 | 2,8245 | 2,7819 | 2,8376 |
| willow | 2,9658 | 2,0578 | 1,9965 | 3,1222 | 2,1504 | 2,2305 | 2,0668 |
| larch | 3,3625 | 2,4580 | 2,3916 | 3,4905 | 2,5699 | 2,6276 | 2,5416 |
| elm | 3,2490 | 2,4152 | 2,3285 | 3,2945 | 2,5031 | 2,5547 | 2,4156 |
| cedar | 3,2474 | 2,4145 | 2,3280 | 3,2936 | 2,5021 | 2,5538 | 2,4154 |
| pine | 3,2809 | 2,4387 | 2,3446 | 3,3627 | 2,5231 | 2,5748 | 2,4930 |
| spruce | 3,2794 | 2,4385 | 2,3442 | 3,3646 | 2,5223 | 2,5740 | 2,4929 |

Bekleme sırasında yalnız kamera durur. Başlama, kameranın titreşimden sonra yeniden harekete geçtiği bölümdür. Duruş bütün sahnenin ilk sabit karesi, sabit sonraki bölüm ve son yalnız dizinin son karesidir.

| Yöntem | Fren | Bekleme | Titreşim | Başlama | Duruş | Sabit | Son |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,0192 | 2,0459 | 2,1317 | 2,1531 | 2,0861 | 1,7686 | 1,7975 |
| shield | 1,8701 | 1,9634 | 2,0421 | 2,0924 | 2,0796 | 2,3350 | 2,3083 |
| galena | 2,8610 | 2,9680 | 3,0865 | 3,1933 | 3,1800 | 3,3675 | 3,3972 |
| mica | 2,8317 | 2,9467 | 3,0673 | 3,1759 | 3,1670 | 3,3675 | 3,3972 |
| jasper | 2,4744 | 2,6002 | 2,7121 | 2,8208 | 2,8067 | 2,8901 | 2,9184 |
| willow | 1,8415 | 1,9075 | 2,0038 | 2,0692 | 2,0359 | 2,1806 | 2,2060 |
| larch | 2,2669 | 2,3420 | 2,4356 | 2,5129 | 2,4870 | 2,6159 | 2,6465 |
| elm | 2,2036 | 2,2662 | 2,3555 | 2,4250 | 2,3927 | 2,6095 | 2,6435 |
| cedar | 2,2031 | 2,2659 | 2,3550 | 2,4245 | 2,3927 | 2,6095 | 2,6435 |
| pine | 2,2267 | 2,2947 | 2,3874 | 2,4623 | 2,4365 | 2,5998 | 2,6280 |
| spruce | 2,2263 | 2,2943 | 2,3871 | 2,4618 | 2,4367 | 2,5998 | 2,6280 |

Sıfır, kısmi ve tam güvenli merkezler ayrı ölçülür. Karışık sütunu açık duvarda, seçilen vektörle önceki rasterden alınan örneğe herhangi bir ön plan katkısı karışan merkezlerin ortalama mutlak RGB hatasıdır.

| Yöntem | Eksik | ¼ | ½ | ¾ | Ara | Tam | Karışık |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,7975 | 2,5579 | 2,3562 | 2,0799 | 2,3313 | 1,7334 | 2,0911 |
| shield | 1,3560 | 1,4530 | 1,6697 | 1,9402 | 1,6877 | 2,3574 | 1,8616 |
| galena | 2,8043 | 2,9345 | 3,0464 | 3,1172 | 3,0327 | 3,1506 | 2,8887 |
| mica | 2,7180 | 2,8919 | 3,0118 | 3,0925 | 2,9987 | 3,1524 | 2,9051 |
| jasper | 2,5751 | 2,6385 | 2,7181 | 2,7455 | 2,7007 | 2,6940 | 2,5253 |
| willow | 1,6341 | 1,8483 | 2,0055 | 2,0890 | 1,9810 | 2,0562 | 1,8389 |
| larch | 2,2360 | 2,3388 | 2,4422 | 2,4863 | 2,4225 | 2,4555 | 2,2661 |
| elm | 1,9174 | 2,1609 | 2,3625 | 2,4874 | 2,3370 | 2,4476 | 2,1946 |
| cedar | 1,9174 | 2,1606 | 2,3611 | 2,4855 | 2,3358 | 2,4476 | 2,1939 |
| pine | 2,0248 | 2,2340 | 2,3970 | 2,4837 | 2,3716 | 2,4505 | 2,2104 |
| spruce | 2,0248 | 2,2338 | 2,3957 | 2,4824 | 2,3707 | 2,4505 | 2,2098 |

### Merkez değişimi

Tabloda hedef değişimi çıkarılmış ekran adımının ortalama mutlak hataları yer alır. Sabit merkezler ardışık iki karede de tamamen açıktır. Yakın alt kümede boyalı bir komşu bulunur. Uzak alt kümede dört komşu da duvardır. Kamera ve gölge, değişimin bu iki kaynaktan yalnız biriyle açıklandığı merkezleri kapsar. İkisi, her iki etkinin aynı anda görüldüğü yerlerdir. Kaplama, ön planın piksel içindeki payı değişen merkezlerdir.

| Yöntem | Sabit | Yakın | Uzak | Kamera | Gölge | İkisi | Kaplama | Yeniden |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,6135 | 0,5246 | 0,6192 | 1,0213 | 0,7039 | 0,7890 | 1,7143 | 1,0269 |
| shield | 0,7585 | 0,6316 | 0,7724 | 1,0561 | 0,8753 | 0,9420 | 1,6472 | 1,1180 |
| galena | 0,4221 | 0,4381 | 0,4156 | 0,8711 | 0,5831 | 0,7048 | 1,7106 | 0,8516 |
| mica | 0,2621 | 0,3411 | 0,2473 | 0,7371 | 0,4444 | 0,5660 | 1,5942 | 0,6783 |
| jasper | 0,3445 | 0,4112 | 0,3324 | 0,8532 | 0,5217 | 0,6440 | 1,6241 | 0,7738 |
| willow | 0,3066 | 0,3828 | 0,2912 | 0,7700 | 0,4880 | 0,6039 | 1,5354 | 0,7100 |
| larch | 0,3882 | 0,4265 | 0,3792 | 0,8352 | 0,5435 | 0,6638 | 1,6294 | 0,7993 |
| elm | 0,3398 | 0,3847 | 0,3297 | 0,7866 | 0,4961 | 0,6192 | 1,5524 | 0,7377 |
| cedar | 0,3400 | 0,3846 | 0,3299 | 0,7861 | 0,4966 | 0,6193 | 1,5505 | 0,7373 |
| pine | 0,3069 | 0,3745 | 0,2934 | 0,7830 | 0,4850 | 0,6156 | 1,5426 | 0,7161 |
| spruce | 0,3069 | 0,3737 | 0,2934 | 0,7827 | 0,4851 | 0,6156 | 1,5406 | 0,7157 |

### Karakterin ardından kalan iz

İlk tablo olay−duvar farkının mutlak değerini gösterir. Düz, karakterin açtığı düz duvardaki 3.872 fiziksel açılma merkezidir. Ardıl, yakın geçmişinde karakter olan 4.560 açık ekran merkezidir. İlk üç görünür kare için 7.464 duvar noktası izlenir. İkinci tablo aynı farktan iki hedefin farkı çıkarıldığında kalan ortalama mutlak RGB hatasıdır.

| Yöntem | Açılma | Karakter | Bitki | Düz | Ardıl | İlk | İkinci | Üçüncü |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,1686 | 1,2668 | 1,0138 | 1,1877 | 0,1097 | 1,0667 | 0,5514 | 0,4344 |
| shield | 0,9813 | 0,9354 | 1,0536 | 0,8883 | 0,0637 | 0,8942 | 0,5171 | 0,4234 |
| galena | 1,0396 | 1,0901 | 0,9600 | 1,0326 | 0,1004 | 0,9426 | 0,4967 | 0,3908 |
| mica | 1,0366 | 1,0929 | 0,9479 | 1,0440 | 0,1036 | 0,9422 | 0,4965 | 0,3892 |
| jasper | 1,0416 | 1,0941 | 0,9589 | 1,0343 | 0,0743 | 0,9552 | 0,4875 | 0,3867 |
| willow | 1,2354 | 1,3313 | 1,0843 | 1,2546 | 0,0928 | 1,1253 | 0,5603 | 0,4349 |
| larch | 1,1858 | 1,2697 | 1,0537 | 1,1889 | 0,0801 | 1,0839 | 0,5442 | 0,4286 |
| elm | 1,2309 | 1,3148 | 1,0988 | 1,2557 | 0,0996 | 1,1208 | 0,5753 | 0,4425 |
| cedar | 1,2295 | 1,3123 | 1,0993 | 1,2541 | 0,0997 | 1,1193 | 0,5756 | 0,4429 |
| pine | 1,2316 | 1,3222 | 1,0888 | 1,2451 | 0,0947 | 1,1200 | 0,5682 | 0,4427 |
| spruce | 1,2302 | 1,3195 | 1,0896 | 1,2429 | 0,0944 | 1,1186 | 0,5678 | 0,4428 |

| Yöntem | Açılma | Düz | Ardıl | Yakın | Uzak | Sabit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,8823 | 0,8409 | 0,1185 | 0,4798 | 0,0123 | 0,0806 |
| shield | 0,7975 | 0,7586 | 0,0715 | 0,6108 | 0,0110 | 0,1078 |
| galena | 0,8514 | 0,8129 | 0,1085 | 0,5889 | 0,0118 | 0,1081 |
| mica | 0,8287 | 0,7744 | 0,1112 | 0,5884 | 0,0119 | 0,1080 |
| jasper | 0,8945 | 0,8409 | 0,0834 | 0,6123 | 0,0109 | 0,1035 |
| willow | 0,8969 | 0,8802 | 0,1007 | 0,5077 | 0,0118 | 0,0916 |
| larch | 0,9533 | 0,9559 | 0,0886 | 0,5479 | 0,0115 | 0,0972 |
| elm | 0,9236 | 0,9394 | 0,1083 | 0,5366 | 0,0116 | 0,0973 |
| cedar | 0,9212 | 0,9361 | 0,1085 | 0,5362 | 0,0116 | 0,0973 |
| pine | 0,9343 | 0,9417 | 0,1034 | 0,5254 | 0,0117 | 0,0984 |
| spruce | 0,9321 | 0,9393 | 0,1031 | 0,5249 | 0,0117 | 0,0984 |

### Komşudan renk bulaşması

İlk tablo iki boya arasındaki doğrudan renk tepkisini gösterir. Açık sütunu tamamen açık duvarı, komşu ve diğer sütunları bu duvarın boyalı komşu içeren ve içermeyen bölümlerini kapsar. Sabit sütunu boyalı komşu varken merkez rengi değişmeyen alt kümedir. Ayrılan ve uzak sütunlarında üç adımlık güncel çevrenin tamamı eşittir.

| Yöntem | Açık | Komşu | Diğer | Sabit | Ayrılan | Uzak |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,2274 | 2,2849 | 0,0238 | 2,1661 | 0,0410 | 0,0013 |
| shield | 0,1701 | 1,7451 | 0,0142 | 1,5930 | 0,0227 | 0,0007 |
| galena | 0,2009 | 2,0404 | 0,0188 | 1,8886 | 0,0308 | 0,0010 |
| mica | 0,2036 | 2,0759 | 0,0183 | 1,9171 | 0,0306 | 0,0010 |
| jasper | 0,1947 | 1,9830 | 0,0177 | 1,7925 | 0,0259 | 0,0008 |
| willow | 0,2297 | 2,3325 | 0,0216 | 2,1487 | 0,0329 | 0,0011 |
| larch | 0,2277 | 2,3096 | 0,0216 | 2,1402 | 0,0315 | 0,0010 |
| elm | 0,2280 | 2,3144 | 0,0215 | 2,1468 | 0,0352 | 0,0011 |
| cedar | 0,2279 | 2,3140 | 0,0215 | 2,1474 | 0,0349 | 0,0011 |
| pine | 0,2316 | 2,3564 | 0,0214 | 2,1769 | 0,0348 | 0,0011 |
| spruce | 0,2315 | 2,3557 | 0,0213 | 2,1781 | 0,0345 | 0,0011 |

Aşağıdaki değerlerde hedefler arasındaki meşru fark çıkarılır. Çıktı hedefi doğru izliyorsa yakındaki boya değişse bile hata sıfırdır.

| Yöntem | Komşu | Sabit | Kamera | Gölge | İkisi | Düz | Ardıl | Uzak |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,2142 | 1,0136 | 0,1159 | 0,2235 | 0,2461 | 1,1480 | 0,1413 | 0,0013 |
| shield | 1,4494 | 1,4508 | 0,1251 | 0,2515 | 0,2702 | 0,8869 | 0,0775 | 0,0007 |
| galena | 1,3531 | 1,2615 | 0,1176 | 0,2326 | 0,2602 | 1,0764 | 0,1193 | 0,0010 |
| mica | 1,3240 | 1,2550 | 0,1152 | 0,2276 | 0,2551 | 1,0189 | 0,1135 | 0,0010 |
| jasper | 1,4540 | 1,3847 | 0,1188 | 0,2408 | 0,2708 | 1,1497 | 0,1158 | 0,0008 |
| willow | 1,2250 | 1,0869 | 0,1109 | 0,2165 | 0,2413 | 1,1716 | 0,1308 | 0,0011 |
| larch | 1,2727 | 1,1270 | 0,1146 | 0,2205 | 0,2496 | 1,2024 | 0,1315 | 0,0010 |
| elm | 1,2313 | 1,1047 | 0,1109 | 0,2146 | 0,2430 | 1,1643 | 0,1354 | 0,0011 |
| cedar | 1,2295 | 1,1035 | 0,1108 | 0,2143 | 0,2429 | 1,1572 | 0,1355 | 0,0011 |
| pine | 1,2152 | 1,0748 | 0,1113 | 0,2116 | 0,2406 | 1,1874 | 0,1317 | 0,0011 |
| spruce | 1,2135 | 1,0739 | 0,1112 | 0,2118 | 0,2405 | 1,1788 | 0,1309 | 0,0011 |

Uzak ve ayrılan merkezlerde iki güncel giriş ve üç geçişli hedefler ham değerlerde birebir doğrulanmıştır. İlk dört sütun bütün uzak merkezlere, diğer dördü bir kare önce boyaya yakın olan alt kümeye aittir. Her bölümde ilk iki değer ortalama mutlak fark, son iki değer V3’ün tepki vermediği merkezlerde bir kodu aşan yeni olay sayısıdır.

| Yöntem | Uzak-RGB | Uzak-renk | RGB-adım | Renk-adım | Ayrılan-RGB | Ayrılan-renk | RGB-adım | Renk-adım |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,0008 | 0,0013 | 0 | 0 | 0,0243 | 0,0410 | 0 | 0 |
| shield | 0,0005 | 0,0007 | 0 | 0 | 0,0147 | 0,0227 | 0 | 0 |
| galena | 0,0006 | 0,0010 | 0 | 2 | 0,0177 | 0,0308 | 0 | 2 |
| mica | 0,0006 | 0,0010 | 0 | 2 | 0,0176 | 0,0306 | 0 | 1 |
| jasper | 0,0005 | 0,0008 | 0 | 5 | 0,0156 | 0,0259 | 0 | 5 |
| willow | 0,0006 | 0,0011 | 0 | 11 | 0,0187 | 0,0329 | 0 | 10 |
| larch | 0,0006 | 0,0010 | 0 | 3 | 0,0183 | 0,0315 | 0 | 3 |
| elm | 0,0006 | 0,0011 | 0 | 4 | 0,0198 | 0,0352 | 0 | 4 |
| cedar | 0,0006 | 0,0011 | 0 | 4 | 0,0198 | 0,0349 | 0 | 4 |
| pine | 0,0006 | 0,0011 | 0 | 5 | 0,0199 | 0,0348 | 0 | 5 |
| spruce | 0,0006 | 0,0011 | 0 | 5 | 0,0198 | 0,0345 | 0 | 5 |

### Ekran ve hareket adımları

İlk üç sütunda açık duvarda yeni alan, RGB ve renk adımları bulunur. Sabit çifti komşuda boya varken ekran merkezindeki giriş değişmemişse, hareket çifti doğru rehberle eşleştirilmiş giriş değişmemişse sayılır. Son çift duruşun ardından giriş sabitken ortaya çıkan adımlardır.

| Yöntem | Alan | RGB | Renk | Sabit-RGB | Sabit-renk | Hareket-RGB | Hareket-renk | Son-RGB | Son-renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 1082 | 466 | 1584 | 168 | 402 | 656 | 3879 | 356 | 1233 |
| galena | 564 | 185 | 1152 | 107 | 119 | 795 | 1693 | 19 | 121 |
| mica | 564 | 144 | 1070 | 23 | 46 | 26 | 521 | 18 | 223 |
| jasper | 858 | 182 | 1080 | 18 | 48 | 3 | 156 | 23 | 70 |
| willow | 2088 | 273 | 1301 | 38 | 84 | 45 | 401 | 11 | 268 |
| larch | 1496 | 213 | 1195 | 24 | 58 | 14 | 219 | 14 | 139 |
| elm | 1639 | 261 | 1245 | 34 | 76 | 62 | 167 | 14 | 115 |
| cedar | 1635 | 262 | 1238 | 36 | 78 | 62 | 167 | 14 | 115 |
| pine | 1791 | 250 | 1242 | 34 | 102 | 55 | 235 | 13 | 181 |
| spruce | 1787 | 249 | 1237 | 34 | 102 | 55 | 240 | 13 | 181 |

### Kenar ve renk kaybı

İlk üç sütunda RGB, kanal farkları ve parlaklık kenar hataları bulunur. Kayıp ve ek, çıktıdaki kenar büyüklüğünün hedefe göre azalmasını ve artmasını ölçer. Solma ve artış aynı ayrımı merkezin en yüksek ve en düşük kanalları arasındaki farkta gösterir. Son üç sütun saç, bitki ve ince kaplamadaki RGB kenar hatalarıdır.

| Yöntem | Kenar | Renk | Y | Kayıp | Ek | Solma | Artış | Saç | Bitki | İnce |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,8590 | 0,9794 | 0,7743 | 0,5153 | 0,3230 | 0,9458 | 0,3510 | 1,2080 | 1,3797 | 1,3712 |
| shield | 0,9277 | 1,1667 | 0,7158 | 0,4836 | 0,4161 | 2,1610 | 0,7132 | 1,1962 | 1,5267 | 1,5200 |
| galena | 0,9701 | 1,1110 | 0,8841 | 0,5637 | 0,3853 | 1,4521 | 0,4731 | 1,2633 | 1,6602 | 1,6470 |
| mica | 0,9509 | 1,0975 | 0,8833 | 0,5777 | 0,3535 | 1,3545 | 0,4718 | 1,2432 | 1,6827 | 1,6747 |
| jasper | 1,0224 | 1,2331 | 0,8763 | 0,6131 | 0,3897 | 2,2160 | 0,3917 | 1,2723 | 1,6828 | 1,6231 |
| willow | 0,8483 | 1,0167 | 0,7595 | 0,4694 | 0,3643 | 1,0028 | 0,3849 | 1,2257 | 1,3893 | 1,3797 |
| larch | 0,9219 | 1,0932 | 0,8287 | 0,5198 | 0,3843 | 1,1888 | 0,4401 | 1,2847 | 1,5064 | 1,4789 |
| elm | 0,8908 | 1,0547 | 0,8150 | 0,5119 | 0,3639 | 1,1911 | 0,3986 | 1,2337 | 1,4596 | 1,4314 |
| cedar | 0,8903 | 1,0541 | 0,8145 | 0,5116 | 0,3637 | 1,1905 | 0,3984 | 1,2317 | 1,4588 | 1,4299 |
| pine | 0,8869 | 1,0407 | 0,8206 | 0,5052 | 0,3668 | 1,0830 | 0,3843 | 1,2419 | 1,4548 | 1,4318 |
| spruce | 0,8864 | 1,0401 | 0,8202 | 0,5049 | 0,3666 | 1,0824 | 0,3840 | 1,2400 | 1,4540 | 1,4303 |

### V3’e karşı gerileyen koşullar

Her sayı 32 koşulda ilgili ölçünün V3’ten yüksek kaldığı koşul sayısıdır. Düz iz için ardıl merkezler, uzak sütunu için eş hedefli uzak merkezlerin renk farkı kullanılır.

| Yöntem | RGB | Zaman | R−G | B−G | Kenar | İnce | Başlama | Son | İz | Düz iz | Uzak |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 16 | 16 | 32 | 32 | 32 | 16 | 16 | 16 | 0 | 1 | 2 |
| galena | 32 | 10 | 32 | 32 | 32 | 32 | 32 | 32 | 0 | 13 | 11 |
| mica | 32 | 0 | 32 | 32 | 32 | 32 | 32 | 32 | 0 | 15 | 10 |
| jasper | 32 | 0 | 32 | 32 | 16 | 32 | 32 | 32 | 7 | 7 | 5 |
| willow | 16 | 0 | 16 | 16 | 16 | 16 | 16 | 32 | 32 | 10 | 11 |
| larch | 32 | 2 | 16 | 32 | 28 | 32 | 32 | 32 | 24 | 7 | 6 |
| elm | 32 | 0 | 16 | 32 | 16 | 28 | 24 | 32 | 31 | 10 | 10 |
| cedar | 32 | 0 | 16 | 32 | 16 | 28 | 24 | 32 | 30 | 12 | 10 |
| pine | 32 | 0 | 16 | 16 | 16 | 32 | 32 | 32 | 31 | 10 | 7 |
| spruce | 32 | 0 | 16 | 16 | 16 | 32 | 32 | 32 | 31 | 10 | 9 |

### Seçilen hareket vektörünün etkisi

D doğru, B bozuk vektördür. Ardıl ve uzak sütunları aynı fiziksel örneklerdeki duvar izi ve iki boya arasındaki renk farkını verir. Son sütun çiftinde karışık yüzey maskeleri seçili rehbere göre değişir.

| Yöntem | RGB D | RGB B | Ardıl D | Ardıl B | Uzak D | Uzak B | Karışık D | Karışık B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,0317 | 2,0357 | 0,1155 | 0,1039 | 0,0014 | 0,0012 | 2,0775 | 2,1202 |
| shield | 2,0382 | 2,0440 | 0,0645 | 0,0630 | 0,0007 | 0,0007 | 1,8358 | 1,9164 |
| galena | 3,0760 | 3,0781 | 0,1034 | 0,0975 | 0,0011 | 0,0010 | 2,8637 | 2,9417 |
| mica | 3,0574 | 3,0592 | 0,1050 | 0,1022 | 0,0011 | 0,0010 | 2,8779 | 2,9629 |
| jasper | 2,6822 | 2,6851 | 0,0776 | 0,0711 | 0,0009 | 0,0008 | 2,4924 | 2,5950 |
| willow | 1,9879 | 1,9884 | 0,0969 | 0,0886 | 0,0012 | 0,0010 | 1,8255 | 1,8673 |
| larch | 2,4217 | 2,4223 | 0,0854 | 0,0749 | 0,0011 | 0,0009 | 2,2519 | 2,2961 |
| elm | 2,3569 | 2,3572 | 0,1051 | 0,0940 | 0,0012 | 0,0010 | 2,1865 | 2,2116 |
| cedar | 2,3565 | 2,3567 | 0,1051 | 0,0943 | 0,0012 | 0,0010 | 2,1859 | 2,2109 |
| pine | 2,3806 | 2,3811 | 0,0993 | 0,0901 | 0,0012 | 0,0010 | 2,1998 | 2,2329 |
| spruce | 2,3802 | 2,3809 | 0,0984 | 0,0904 | 0,0012 | 0,0011 | 2,1992 | 2,2325 |

### Aynı noktadaki aday farkları

Her satırda soldaki yöntemden sağdaki yöntem çıkarılır. RGB ve renk sütunları ortalama mutlak hata farklarıdır. Faz sütunları yalnız o fazın RGB farkını, son iki sütun hata azalan ve artan merkez sayılarını verir.

| Bölge | Çift | RGB | Faz 0 | Faz 1 | Renk | İyileşen | Gerileyen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tümü | elm−willow | 0,3689 | 0,3608 | 0,3770 | 0,1570 | 16561 | 293028 |
| Tümü | cedar−willow | 0,3685 | 0,3599 | 0,3771 | 0,1564 | 16605 | 292795 |
| Tümü | pine−willow | 0,3927 | 0,3949 | 0,3906 | 0,0327 | 10788 | 278317 |
| Tümü | spruce−willow | 0,3924 | 0,3941 | 0,3907 | 0,0319 | 10906 | 278160 |
| Tümü | elm−larch | -0,0650 | -0,0730 | -0,0570 | -0,0098 | 120049 | 67129 |
| Tümü | cedar−larch | -0,0654 | -0,0739 | -0,0569 | -0,0105 | 120279 | 67046 |
| Tümü | pine−larch | -0,0412 | -0,0389 | -0,0434 | -0,1342 | 69632 | 42505 |
| Tümü | spruce−larch | -0,0415 | -0,0396 | -0,0433 | -0,1349 | 69862 | 42534 |
| Tümü | cedar−elm | -0,0004 | -0,0009 | 0,0001 | -0,0007 | 731 | 256 |
| Tümü | spruce−pine | -0,0003 | -0,0007 | 0,0001 | -0,0008 | 687 | 319 |
| Kısmi | elm−willow | 0,3560 | 0,3477 | 0,3643 | 0,1826 | 5568 | 92849 |
| Kısmi | cedar−willow | 0,3548 | 0,3449 | 0,3646 | 0,1805 | 5612 | 92616 |
| Kısmi | pine−willow | 0,3906 | 0,3890 | 0,3922 | 0,0415 | 2773 | 87367 |
| Kısmi | spruce−willow | 0,3897 | 0,3867 | 0,3927 | 0,0391 | 2891 | 87210 |
| Kısmi | elm−larch | -0,0855 | -0,0940 | -0,0769 | -0,1389 | 40860 | 13801 |
| Kısmi | cedar−larch | -0,0867 | -0,0968 | -0,0766 | -0,1410 | 41090 | 13718 |
| Kısmi | pine−larch | -0,0508 | -0,0527 | -0,0490 | -0,2799 | 25182 | 13572 |
| Kısmi | spruce−larch | -0,0518 | -0,0550 | -0,0485 | -0,2824 | 25412 | 13601 |
| Kısmi | cedar−elm | -0,0012 | -0,0028 | 0,0004 | -0,0021 | 731 | 256 |
| Kısmi | spruce−pine | -0,0010 | -0,0024 | 0,0005 | -0,0024 | 687 | 319 |
| Başlama | elm−willow | 0,3558 | 0,3467 | 0,3649 | 0,1646 | 3678 | 58284 |
| Başlama | cedar−willow | 0,3552 | 0,3456 | 0,3649 | 0,1636 | 3700 | 58225 |
| Başlama | pine−willow | 0,3930 | 0,3953 | 0,3907 | 0,0261 | 2390 | 55783 |
| Başlama | spruce−willow | 0,3925 | 0,3943 | 0,3908 | 0,0250 | 2426 | 55728 |
| Başlama | elm−larch | -0,0879 | -0,0974 | -0,0784 | -0,0666 | 26306 | 12205 |
| Başlama | cedar−larch | -0,0884 | -0,0985 | -0,0784 | -0,0675 | 26371 | 12174 |
| Başlama | pine−larch | -0,0506 | -0,0488 | -0,0525 | -0,2051 | 14328 | 8439 |
| Başlama | spruce−larch | -0,0511 | -0,0498 | -0,0525 | -0,2061 | 14396 | 8433 |
| Başlama | cedar−elm | -0,0006 | -0,0011 | 0,0000 | -0,0009 | 194 | 57 |
| Başlama | spruce−pine | -0,0005 | -0,0010 | 0,0000 | -0,0010 | 186 | 65 |
| Uzak | elm−willow | 0,3706 | 0,3583 | 0,3830 | 0,1692 | 6220 | 152158 |
| Uzak | cedar−willow | 0,3704 | 0,3578 | 0,3831 | 0,1688 | 6205 | 152074 |
| Uzak | pine−willow | 0,4109 | 0,4150 | 0,4067 | 0,0201 | 1777 | 146140 |
| Uzak | spruce−willow | 0,4107 | 0,4145 | 0,4069 | 0,0196 | 1792 | 146089 |
| Uzak | elm−larch | -0,0830 | -0,0932 | -0,0728 | 0,0063 | 70319 | 30476 |
| Uzak | cedar−larch | -0,0832 | -0,0937 | -0,0727 | 0,0059 | 70389 | 30453 |
| Uzak | pine−larch | -0,0428 | -0,0365 | -0,0491 | -0,1428 | 37351 | 19552 |
| Uzak | spruce−larch | -0,0429 | -0,0369 | -0,0489 | -0,1433 | 37424 | 19557 |
| Uzak | cedar−elm | -0,0002 | -0,0005 | 0,0001 | -0,0004 | 240 | 107 |
| Uzak | spruce−pine | -0,0001 | -0,0005 | 0,0002 | -0,0005 | 211 | 111 |
| Sabit | elm−willow | 0,4288 | 0,4239 | 0,4337 | 0,1502 | 1122 | 48929 |
| Sabit | cedar−willow | 0,4288 | 0,4239 | 0,4337 | 0,1502 | 1122 | 48929 |
| Sabit | pine−willow | 0,4192 | 0,4205 | 0,4179 | 0,0469 | 1229 | 45115 |
| Sabit | spruce−willow | 0,4192 | 0,4205 | 0,4179 | 0,0469 | 1229 | 45115 |
| Sabit | elm−larch | -0,0064 | -0,0102 | -0,0026 | 0,2597 | 15120 | 13254 |
| Sabit | cedar−larch | -0,0064 | -0,0102 | -0,0026 | 0,2597 | 15120 | 13254 |
| Sabit | pine−larch | -0,0160 | -0,0136 | -0,0185 | 0,1565 | 9666 | 6131 |
| Sabit | spruce−larch | -0,0160 | -0,0136 | -0,0185 | 0,1565 | 9666 | 6131 |
| Sabit | cedar−elm | 0,0000 | 0,0000 | 0,0000 | 0,0000 | 0 | 0 |
| Sabit | spruce−pine | 0,0000 | 0,0000 | 0,0000 | 0,0000 | 0 | 0 |

### En yüksek mutlak hata

Koşul anahtarları boyut, hız, ağ, başlangıç fazı ve vektör düzenindedir. Piksel ve renk satırları en büyük mutlak kanal ve kanal farkı hatasını, zaman satırı en yüksek zamansal kare RMS’sini gösterir. Alan, ince ve yeniden satırları 5 × 5 bölge hatasıdır. Açılma ve ardıl satırları tek merkezdeki iz tepesidir. Uzak satırı eş hedefli merkezin iki boya arasındaki en büyük kanal farkı değişimini gösterir. Son satırı duruş sonrası en kötü karedir.

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Aday | Fark |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| elm | Piksel | `36x24/30/fine/0/broken` | 11 | 16, 10 | 23,0000 | 27,0000 | 4,0000 |
| elm | Renk | `45x30/30/fine/0/broken` | 20 | 33, 13 | 37,0000 | 37,0000 | 0,0000 |
| elm | Kare | `36x24/30/wide/0/exact` | 22 | — | 2,9194 | 3,8165 | 0,8971 |
| elm | Zaman | `36x24/30/fine/1/broken` | 12 | — | 1,9456 | 1,8776 | -0,0680 |
| elm | Alan | `45x30/30/fine/1/broken` | 9 | 17, 14 | 3,6390 | 5,0338 | 1,3948 |
| elm | İnce | `45x30/30/fine/0/broken` | 14 | 26, 14 | 3,7310 | 4,6834 | 0,9523 |
| elm | Yeniden | `45x30/30/fine/1/broken` | 16 | 29, 14 | 3,4719 | 4,8003 | 1,3285 |
| elm | Açılma | `45x30/30/fine/0/exact` | 10 | 16, 14 | 11,0000 | 13,0000 | 2,0000 |
| elm | Ardıl | `45x30/30/fine/1/exact` | 10 | 15, 14 | 8,0000 | 9,0000 | 1,0000 |
| elm | Uzak | `36x24/30/fine/0/exact` | 10 | 9, 10 | 1,0000 | 2,0000 | 1,0000 |
| elm | Son | `36x24/30/wide/0/exact` | 22 | — | 2,9194 | 3,8165 | 0,8971 |
| cedar | Piksel | `36x24/30/fine/0/broken` | 11 | 16, 10 | 23,0000 | 27,0000 | 4,0000 |
| cedar | Renk | `45x30/30/fine/0/broken` | 20 | 33, 13 | 37,0000 | 37,0000 | 0,0000 |
| cedar | Kare | `36x24/30/wide/0/exact` | 22 | — | 2,9194 | 3,8165 | 0,8971 |
| cedar | Zaman | `36x24/30/fine/1/broken` | 12 | — | 1,9456 | 1,8773 | -0,0683 |
| cedar | Alan | `45x30/30/fine/1/broken` | 9 | 17, 14 | 3,6390 | 5,0338 | 1,3948 |
| cedar | İnce | `45x30/30/fine/0/broken` | 14 | 26, 14 | 3,7310 | 4,6834 | 0,9523 |
| cedar | Yeniden | `45x30/30/fine/1/broken` | 16 | 29, 14 | 3,4719 | 4,8003 | 1,3285 |
| cedar | Açılma | `45x30/30/fine/0/exact` | 10 | 16, 14 | 11,0000 | 13,0000 | 2,0000 |
| cedar | Ardıl | `45x30/30/fine/1/exact` | 10 | 15, 14 | 8,0000 | 9,0000 | 1,0000 |
| cedar | Uzak | `36x24/30/fine/0/exact` | 10 | 9, 10 | 1,0000 | 2,0000 | 1,0000 |
| cedar | Son | `36x24/30/wide/0/exact` | 22 | — | 2,9194 | 3,8165 | 0,8971 |
| pine | Piksel | `36x24/30/fine/0/exact` | 11 | 16, 10 | 22,0000 | 26,0000 | 4,0000 |
| pine | Renk | `45x30/30/fine/0/broken` | 20 | 33, 13 | 37,0000 | 37,0000 | 0,0000 |
| pine | Kare | `36x24/30/wide/0/exact` | 22 | — | 2,9194 | 3,8385 | 0,9191 |
| pine | Zaman | `36x24/30/fine/1/broken` | 12 | — | 1,9456 | 1,8792 | -0,0664 |
| pine | Alan | `45x30/45/wide/0/broken` | 4 | 8, 14 | 3,3781 | 5,0898 | 1,7116 |
| pine | İnce | `45x30/45/wide/0/broken` | 4 | 7, 14 | 3,2155 | 4,7249 | 1,5094 |
| pine | Yeniden | `45x30/45/wide/1/broken` | 22 | 20, 17 | 3,3030 | 4,7543 | 1,4513 |
| pine | Açılma | `36x24/45/fine/1/exact` | 5 | 6, 12 | 14,0000 | 13,0000 | -1,0000 |
| pine | Ardıl | `45x30/30/fine/1/exact` | 10 | 15, 14 | 8,0000 | 9,0000 | 1,0000 |
| pine | Uzak | `36x24/30/fine/0/exact` | 14 | 15, 10 | 1,0000 | 2,0000 | 1,0000 |
| pine | Son | `36x24/30/wide/0/exact` | 22 | — | 2,9194 | 3,8385 | 0,9191 |
| spruce | Piksel | `36x24/30/fine/0/exact` | 11 | 16, 10 | 22,0000 | 26,0000 | 4,0000 |
| spruce | Renk | `45x30/30/fine/0/broken` | 20 | 33, 13 | 37,0000 | 37,0000 | 0,0000 |
| spruce | Kare | `36x24/30/wide/0/exact` | 22 | — | 2,9194 | 3,8385 | 0,9191 |
| spruce | Zaman | `36x24/30/fine/1/broken` | 12 | — | 1,9456 | 1,8781 | -0,0675 |
| spruce | Alan | `45x30/45/wide/0/broken` | 4 | 8, 14 | 3,3781 | 5,0898 | 1,7116 |
| spruce | İnce | `45x30/45/wide/0/broken` | 4 | 7, 14 | 3,2155 | 4,7249 | 1,5094 |
| spruce | Yeniden | `45x30/45/wide/1/broken` | 22 | 20, 17 | 3,3030 | 4,7543 | 1,4513 |
| spruce | Açılma | `36x24/45/fine/1/exact` | 5 | 6, 12 | 14,0000 | 13,0000 | -1,0000 |
| spruce | Ardıl | `45x30/30/fine/1/exact` | 10 | 15, 14 | 8,0000 | 9,0000 | 1,0000 |
| spruce | Uzak | `36x24/30/fine/0/exact` | 14 | 15, 10 | 1,0000 | 2,0000 | 1,0000 |
| spruce | Son | `36x24/30/wide/0/exact` | 22 | — | 2,9194 | 3,8385 | 0,9191 |

### V3’e göre en büyük artış

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Aday | Fark |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| elm | Piksel | `36x24/45/fine/1/broken` | 5 | 8, 11 | 12,0000 | 19,0000 | 7,0000 |
| elm | Renk | `36x24/30/fine/0/exact` | 21 | 27, 10 | 8,0000 | 14,0000 | 6,0000 |
| elm | Kare | `36x24/30/fine/0/exact` | 22 | — | 1,2492 | 2,3278 | 1,0786 |
| elm | Zaman | `36x24/30/wide/0/broken` | 22 | — | 0,0000 | 0,3130 | 0,3130 |
| elm | Alan | `45x30/30/fine/0/exact` | 4 | 7, 14 | 0,3816 | 2,6972 | 2,3156 |
| elm | İnce | `45x30/45/fine/0/exact` | 22 | 26, 14 | 0,5820 | 2,6324 | 2,0505 |
| elm | Yeniden | `45x30/45/fine/0/exact` | 22 | 27, 14 | 0,8567 | 2,9832 | 2,1265 |
| elm | Açılma | `36x24/30/fine/0/exact` | 5 | 6, 11 | 8,0000 | 11,0000 | 3,0000 |
| elm | Ardıl | `36x24/30/fine/1/exact` | 18 | 23, 11 | 5,0000 | 7,0000 | 2,0000 |
| elm | Uzak | `36x24/45/fine/1/broken` | 19 | 14, 11 | 0,0000 | 2,0000 | 2,0000 |
| elm | Son | `36x24/30/fine/0/exact` | 22 | — | 1,2492 | 2,3278 | 1,0786 |
| cedar | Piksel | `36x24/45/fine/1/broken` | 5 | 8, 11 | 12,0000 | 19,0000 | 7,0000 |
| cedar | Renk | `36x24/30/fine/0/exact` | 21 | 27, 10 | 8,0000 | 14,0000 | 6,0000 |
| cedar | Kare | `36x24/30/fine/0/exact` | 22 | — | 1,2492 | 2,3278 | 1,0786 |
| cedar | Zaman | `36x24/30/wide/0/broken` | 22 | — | 0,0000 | 0,3130 | 0,3130 |
| cedar | Alan | `45x30/30/fine/0/exact` | 4 | 7, 14 | 0,3816 | 2,6972 | 2,3156 |
| cedar | İnce | `45x30/45/fine/0/exact` | 22 | 26, 14 | 0,5820 | 2,6324 | 2,0505 |
| cedar | Yeniden | `45x30/45/fine/0/exact` | 22 | 27, 14 | 0,8567 | 2,9832 | 2,1265 |
| cedar | Açılma | `36x24/30/fine/0/exact` | 5 | 6, 11 | 8,0000 | 11,0000 | 3,0000 |
| cedar | Ardıl | `36x24/30/fine/1/exact` | 18 | 23, 11 | 5,0000 | 7,0000 | 2,0000 |
| cedar | Uzak | `36x24/45/fine/1/broken` | 19 | 14, 11 | 0,0000 | 2,0000 | 2,0000 |
| cedar | Son | `36x24/30/fine/0/exact` | 22 | — | 1,2492 | 2,3278 | 1,0786 |
| pine | Piksel | `45x30/30/fine/0/broken` | 18 | 32, 13 | 14,0000 | 21,0000 | 7,0000 |
| pine | Renk | `36x24/30/fine/0/broken` | 14 | 19, 10 | 8,0000 | 13,0000 | 5,0000 |
| pine | Kare | `36x24/30/fine/1/exact` | 22 | — | 1,2492 | 2,2373 | 0,9881 |
| pine | Zaman | `36x24/30/wide/0/broken` | 22 | — | 0,0000 | 0,3231 | 0,3231 |
| pine | Alan | `45x30/30/fine/0/broken` | 4 | 7, 14 | 0,7909 | 3,1060 | 2,3151 |
| pine | İnce | `45x30/45/fine/0/exact` | 22 | 26, 14 | 0,5820 | 2,6060 | 2,0241 |
| pine | Yeniden | `45x30/45/fine/0/exact` | 22 | 27, 14 | 0,8567 | 2,9238 | 2,0672 |
| pine | Açılma | `45x30/45/fine/1/exact` | 19 | 22, 11 | 1,0000 | 5,0000 | 4,0000 |
| pine | Ardıl | `45x30/45/fine/0/exact` | 15 | 17, 14 | 5,0000 | 8,0000 | 3,0000 |
| pine | Uzak | `36x24/30/fine/0/exact` | 18 | 21, 12 | 0,0000 | 2,0000 | 2,0000 |
| pine | Son | `36x24/30/fine/1/exact` | 22 | — | 1,2492 | 2,2373 | 0,9881 |
| spruce | Piksel | `45x30/30/fine/0/broken` | 18 | 32, 13 | 14,0000 | 21,0000 | 7,0000 |
| spruce | Renk | `36x24/30/fine/0/broken` | 14 | 19, 10 | 8,0000 | 13,0000 | 5,0000 |
| spruce | Kare | `36x24/30/fine/1/exact` | 22 | — | 1,2492 | 2,2373 | 0,9881 |
| spruce | Zaman | `36x24/30/wide/0/broken` | 22 | — | 0,0000 | 0,3231 | 0,3231 |
| spruce | Alan | `45x30/30/fine/0/broken` | 4 | 7, 14 | 0,7909 | 3,1060 | 2,3151 |
| spruce | İnce | `45x30/45/fine/0/exact` | 22 | 26, 14 | 0,5820 | 2,6060 | 2,0241 |
| spruce | Yeniden | `45x30/45/fine/0/exact` | 22 | 27, 14 | 0,8567 | 2,9238 | 2,0672 |
| spruce | Açılma | `45x30/45/fine/1/exact` | 19 | 22, 11 | 1,0000 | 5,0000 | 4,0000 |
| spruce | Ardıl | `45x30/45/fine/0/exact` | 15 | 17, 14 | 5,0000 | 8,0000 | 3,0000 |
| spruce | Uzak | `36x24/30/fine/0/exact` | 18 | 21, 12 | 0,0000 | 2,0000 | 2,0000 |
| spruce | Son | `36x24/30/fine/1/exact` | 22 | — | 1,2492 | 2,2373 | 0,9881 |

## Kayıt doğrulaması

Ana hesap, CPU 1 üzerinde tek iş parçacığıyla 17 dakika 42 saniye sürdü. Süre tüm görüntüleri, adayları, ölçümleri ve dosya yazımını kapsar. Bu süre oyun performansı ölçüsü olarak kullanılamaz. [Kayıt](evidence/canopy.json) SHA-256 özeti `a9c14b0e4148f08a9f73f451667f9592f63289603c00980bfa641c49deca8163`.

Altı koşul yeniden çalıştırıldı. Bu koşullar dört adayın V3’e göre en yüksek bölge, kare, uzak renk ve yeniden başlama bölgesi gerilemelerini kapsar. Üç akışın her birinde koşul kayıtları ve bu koşullara ait tepe adresleri birebir eşleşti. Tekrar 4 dakika 4 saniye sürdü. Tam ölçüm bir kez yapıldı.

~~~sh
source /workspace/scratch/env.sh
taskset -c 1 python3 -B test_canopy.py
taskset -c 1 python3 -B test_canopy.py --case 45x30/30/fine/0/exact 45x30/30/fine/0/broken 36x24/30/fine/0/exact 36x24/30/fine/1/exact 36x24/45/fine/1/broken 45x30/45/fine/0/exact
taskset -c 1 python3 -B canopy.py --check
~~~

Son komut tüm ölçümü mevcut kayıtla karşılaştırır. Yeni kayıt oluşturmak için ayrı bir kopyada `--check` kaldırılır.
