# Önceki renk için Trust içinde boş bit var mı?

**Mevcut tüketicilerin okuduğu güven değeri aynen kalacaksa genel bir ek bit yok.** Bu sonuç tek pikselin R16F sözcüğü içindir. Depolama biçimini ve bütün okuyucuları değiştirmek ayrı bir tasarım gerektirir. Dahası, dolgu açıkken tam güvenli grupta Adım 1 bu sözcüğü okumayabilir.

## Aynı güven, farklı renk

[Ağ öncesi hesap](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1774-L1813) zaten taşınmış önceki RGB'yi `pq` olarak buluyor. Düz bir iç bölgede hareket 4 piksel/kare, çevredeki vektörler aynı, güncel RGB üç kanalda 0,5 olsun. Önceki giriş ya aynıdır ya da yalnız kırmızı 0,515625 olur. Her durumda önceki görüntünün hareketli ve sabit örnekleri kendi aralarında eşit olduğundan `stay=0`. İkinci durumda parlaklık farkı 0,003322 ve en büyük kanal farkı 0,015625. İkisi de [varsayılan kutu](../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp#L2526) ve renk kontrollerinin güveni azaltacağı sınırların altında kalıyor.

Derinlik de uyuşuyorsa iki durumda güven 1, fakat taşınmış en büyük fark sırasıyla 0 ve 3,984375 RGB kodu. Salt güvenden “üç kodu geçti mi?” bilgisi bile elde edilemiyor.

## Sayısal sınır

[Trust R16F, derinlik R32F](../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp#L693-L705). Sonlu [0,1] aralığında 15.361 farklı binary16 değeri ve iki sıfır dahil 15.362 bit deseni bulunuyor. **Pozitif her değerin tek kodu var.** Hiçbir alternatif temsil gerektirmeyen 0,5 değeri bile ikinci bir bağımsız durum taşıyamaz.

Bu sayıların tamamının üretildiğini varsaymaya gerek yok. İki renk örneği için de [derinlik karşılaştırması](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1892-L1907) etkin, güncel yakınlık 0,5 ve önceki 2 × 2 alan sabit alınabilir. Önceki yakınlık 0,5 ile 0,625 arasında 2⁻²⁰ adımla değişirken güven `1 − smoothstep(0,05, 0,20, (önceki − 0,5) / 0,5)` olur.

[CPU denetimi](transportcost.py) 131.073 FP32 girdiyi taradı. En yakına yuvarlama ve [piramit için as_stored kesmesi](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L136-L138) aynı girdide aynı sözcüğü verdiğinde 9.436 farklı sonuç bulundu. Bunların 9.116'sı pozitif normal. Yalnız bu alt kümede iki rengi ayırmak için 18.232 durum gerekir. [0,1] içinde yeniden kodlama yapılsa ve iki sıfır da kullanılabilse bile 2.870 desen eksik kalır. Bu tarama FP32 işlem sırası sabit bir sayısal örnektir. Vulkan sürücüsünün `imageStore` yuvarlamasını ölçmüyor.

| Sözcük | Okunan ağırlık | [Grup kırpması](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L684) | [Adım 4](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1690) için mix(0, ⅛, ağırlık) |
|---|---:|---:|---:|
| 0x3800 | 0,5 | 0,5 | 0,0625 |
| 0xb800 | −0,5 | 0 | −0,0625 |
| 0x3801 | 0,50048828125 | 0,50048828125 | 0,06256103515625 |

İşaret veya en düşük biti değiştirmenin etkisi doğrudan görülebilir. 0x3800 ve 0x3801 için önceki yakınlıklar 0,5625 ve 0,562469482421875. İki sözcük de gerçek denklemden çıkabiliyor. Tablonun son sütunu tek karışımın cebirsel örneğidir. Bu girişlerin birlikte gerçekleştiğini veya son görüntünün değiştiğini göstermez.

−0 ile +0 eşit karşılaştırılır, `−0 < 0` yanlıştır. İşareti ayrıca çıkarmak ve sıfırın işaretini tüm dönüşümlerde korumak gerekirdi. 1.023 pozitif alt normal boş kabul edilemez. Taramada bunların 319'u görüldü, en küçüğü 2⁻²⁴. Bunları sıfıra indiren bir dönüşüm de bilgi kaybettirir. Sayısal anlamı değiştiren ayrı bir kodlama için 61.440 sonlu işaretli normal desen 30.722 durumu alabilir. Böyle bir kodlamada bütün okuyucuların özgün değeri geri çözmesi ve yazımdaki yuvarlamayı eşleştirmesi gerekir.

## Adım 1'e hangi bilgi ulaşıyor?

- [Adım 0 piramidi](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1500-L1507) güveni yerel `g_moved` içinden kullanır. [D0 ve D1 alfa kanalları](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1931-L1943) ise [önceki ve yeni açılma ölçülerini](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1439-L1451) taşır. İşaretli yaşı kullanan diğer yolun özel kodları Trust için boş alan sağlamaz.
- [read_first](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1186-L1199) tam L4 çevresinde bayrağı sıfır bırakır. [read_group](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L662-L684) o durumda görüntüden güven okumadan 1 kullanır. [Dolgu açıkken](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1997-L2018) doğrudan karışım da 1 kullanır. Kaynaktaki diğer `support` okuması `repair` üretir. Sade derlemesinde `STABLE_APPLY=0` ve etkin gösterim yolunda bu sonucun tüketicisi yok. Derleyicinin o okumayı koruyacağına güvenilemez.
- [V4 boşluk ağırlığı](../bagimsiz/make.py#L32-L34) komşuluk hesabından türetilir. [Önceki merkez okuması](jointshader.py#L46-L47) hızlı harekette devreye girmez. Mevcut okumalardan her piksele ulaşan bağımsız bir renk biti gösterilemedi.

[Sonuç kaydı](evidence/transportcost.json) kaynak satırlarını ve SHA-256 özetlerini içerir. Satırlar tüm ön işlemci dallarını kapsar. Dinamik erişim sayısı, sahne sınavı, shader üretimi veya aygıt süresi ölçülmedi. `odak` içinde yeniden üretmek ve denetlemek için

```bash
taskset -c 4 python3 -B transportcost.py --write
taskset -c 4 python3 -B transportcost.py
taskset -c 4 python3 -B -m unittest test_transportcost
```
