# Sade'nin hayalet izi (Cronos)

25 Aralık 2026. Mustafa'nın gördüğü: karakterin kafasının çevresinde, arkasından açılan yerde kafa biçimli iz. Sade'de var; Ekstrapolasyon'da ve Gerçek geçişlerde yok. Laboratuvar gerçek NR ağıdır, 640×384, yazılımsal Vulkan. **Oyunda ve RX 9070 XT'de denenmedi.**

## Sebep

Sade ağa taklit bir geçmiş veriyor: önceki karenin resmi + taşınan artışlar. Yeni açılan duvarda vektör, figürün önceki karede durduğu yere gider.

- Ağ o koyu kafayı cevabına bir miktar geçiriyor: aynı girdiyle en koyu yerde −9 kod, Ekstrapolasyon'da −2,8.
- Bir sonraki karede ikinci geçişin girdisi, açılan yeri piramit dolgusuyla dolduruyor. Dolgunun yarısı figürün kendi payı: bu kez açık bir kafa biçimi.
- Ekstrapolasyon ve Gerçek geçişlerde geçmiş ağın kendi çıktısı olduğu için iz kalmıyor.

`h-kumas` sahnesi izi yeniden üretir: eski dış çizginin 2 kodu geçen payı Sade'de %3,2, Ekstrapolasyon'da 0.

## Çözüm

1. Geçmiş adım 0'da, ağın kendi okuma kuralıyla (beş noktalı Catmull-Rom) taşınır. Ağa 1×1 hareketsiz vektör verilir. Böylece geçmiş yalnız istenen pikselde değiştirilebilir; başka her yerde ağın bugün okuyacağı değerin aynısıdır.
2. İki karenin derinliği "vektörün gösterdiği yerde daha yakın bir şey duruyordu" diyor ve renkler de uymuyorsa geçmişe, bu karenin 3×3 yumuşatılmışı ve çevresindeki artışlar konur.
3. İkinci geçişin dolgusu da orada önce aynı renkli güvenilir yerlerden gelir.

Ortak hesap, Gerçek geçişler ve Ekstrapolasyon değişmez. Derinlik vermeyen eski oyunlarda Sade önceki gibi kalır. Menüde ayarı yok.

## Geçmiş neden yumuşatılıyor

Açılan yere karenin kendisi grenine kadar aynı konunca ağ, geçmişe **her yerde** güveniyor ve yandaki figürü kendi (titreme yüzünden kaymış) geçmişiyle karıştırıyor. Figürün geçmişi bit bit aynıyken ince ayrıntısı düşüyor. Tek ağ çağrısı, `h-sis`:

| Açılan yerdeki geçmiş | Figürün ayrıntısı, kare 2 | kare 8 | Açılan yere sızan pay − duvar, kare 8 |
|---|---:|---:|---:|
| 2.1.18 (figürün kendisi) | 0,90 | 0,94 | −0,8 kod |
| Karenin aynısı + artış | 0,85 | 0,79 | −0,1 |
| Yalnız kare | 0,81 | 0,71 | +0,8 |
| **3×3 yumuşak kare + artış** | **0,92** | **0,93** | **−0,3** |
| 5×5 yumuşak kare + artış | 0,91 | 0,97 | −0,4 |
| Karenin aynısı + 2 kod gren | 0,89 | 0,89 | −0,2 |

Ağın kendi eski çıktısı da grensizdir; yumuşak kare ona benziyor.

## Yolda elenenler

| Aday | Neden elendi |
|---|---|
| Açılan yerde Ekstrapolasyon'un hesabı | Birinci geçiş yalnız iki karede bir ölçülüyor, iz öbür karede geri geliyor |
| Yalnız dolguyu düzeltmek | İzin yarısı ağın geçmişinden, kalıyor |
| Geçmiş = girdinin kendisi | Açılan yer ağın geçmişsiz cevabına atlıyor, titreme artıyor |
| Renk testleri tek başına (y4) | İz tam gidiyor, ama sisli sahnede miğferin ince ayrıntısı %8-14 azalıyor: titretilmiş dokulu yüzeyi "başka şey" sanıyor. Derinliksiz eski oyun yolunda figürün ayrıntısı %4-5 azalıyor, orada zaten iz yok |
| Renk + bu karenin vektörü (y6) | Ayrıntı duruyor, iz %0,25 kalıyor: kamera yavaşken açılan duvarın vektörü de duvarınki |
| Renk + derinlik, yumuşatmadan (y11) | İz gidiyor; figürün ayrıntısı iki karede bir %4-8 düşüyor (yukarıdaki tablo) |

Bu kusurları sınavdan önce, sınavın kendi ölçüm betiği geliştirme sahnelerinde yakaladı.
