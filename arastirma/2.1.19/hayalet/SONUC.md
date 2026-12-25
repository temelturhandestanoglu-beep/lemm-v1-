# Sade'nin hayalet izi (Cronos)

25 Aralık 2026. **Karar: düzeltme sınavdan geçmedi, Sade'nin kendisine girmedi.** 2.1.19'da kapalı gelen bir seçenek olarak duruyor: `Hayalet izini azalt (test)`. Kapalıyken Sade'nin programları yayımlanan 2.1.18'dekiyle bayt bayt aynı.

Mustafa'nın gördüğü: karakterin kafasının çevresinde, arkasından açılan yerde kafa biçimli iz. Sade'de var; Ekstrapolasyon'da ve Gerçek geçişlerde yok. Laboratuvar gerçek NR ağıdır, 640×384, yazılımsal Vulkan. **Oyunda ve RX 9070 XT'de denenmedi.**

## Sebep

Sade ağa taklit bir geçmiş veriyor: önceki karenin resmi + taşınan artışlar. Yeni açılan duvarda vektör, figürün önceki karede durduğu yere gider.

- Ağ o koyu kafayı cevabına bir miktar geçiriyor: aynı girdiyle en koyu yerde −9 kod, Ekstrapolasyon'da −2,8.
- Bir sonraki karede ikinci geçişin girdisi, açılan yeri piramit dolgusuyla dolduruyor. Dolgunun yarısı figürün kendi payı: bu kez açık bir kafa biçimi.
- Ekstrapolasyon ve Gerçek geçişlerde geçmiş ağın kendi çıktısı olduğu için iz kalmıyor.

`h-kumas` sahnesi izi yeniden üretir: eski dış çizginin 2 kodu geçen payı Sade'de %3,2, Ekstrapolasyon'da 0.

## Çözüm

1. Geçmiş adım 0'da, ağın kendi okuma kuralıyla (beş noktalı Catmull-Rom) taşınır. Ağa 1×1 hareketsiz vektör verilir. Böylece geçmiş yalnız istenen pikselde değiştirilebilir; başka her yerde ağın bugün okuyacağı değerin aynısıdır.
2. İki karenin derinliği "vektörün gösterdiği yerde daha yakın bir şey duruyordu" diyor ve renkler de uymuyorsa geçmişe, bu karenin 5×5 yumuşatılmışı ve çevresindeki artışlar konur. Figürün kenar rengi yumuşatmaya her kontrastta en çok birkaç kod girer.
3. İkinci geçişin dolgusu da orada önce aynı renkli güvenilir yerlerden gelir.

Ortak hesap, Gerçek geçişler ve Ekstrapolasyon değişmez. Derinlik vermeyen eski oyunlarda Sade önceki gibi kalır.

## Geçmiş neden yumuşatılıyor

Açılan yere karenin kendisi grenine kadar aynı konunca ağ, geçmişe **her yerde** güveniyor ve yandaki figürü kendi (titreme yüzünden kaymış) geçmişiyle karıştırıyor. Figürün geçmişi bit bit aynıyken ince ayrıntısı düşüyor. Tek ağ çağrısı, `h-sis`:

| Açılan yerdeki geçmiş | Figürün ayrıntısı, kare 2 | kare 8 | Açılan yere sızan pay − duvar, kare 8 |
|---|---:|---:|---:|
| 2.1.18 (figürün kendisi) | 0,90 | 0,94 | −0,8 kod |
| Karenin aynısı + artış | 0,85 | 0,79 | −0,1 |
| Yalnız kare | 0,81 | 0,71 | +0,8 |
| 3×3 yumuşak kare + artış | 0,92 | 0,93 | −0,3 |
| 5×5 yumuşak kare + artış | 0,91 | 0,97 | −0,4 |
| Karenin aynısı + 2 kod gren | 0,89 | 0,89 | −0,2 |

Ağın kendi eski çıktısı da grensizdir; yumuşak kare ona benziyor.

### Hangi çekirdek

Çekirdek figürün kenarını da yumuşatırsa ağ geçmişe daha az güveniyor ve figür keskin kalıyor; ama kenarın rengi duvara bulaşıyor. İki ölçü
birbirini çekiyor: `h-sis`'te figürün ayrıntısı (gerçek ağ, 12 kare, 2.1.18'e oran, sınır 0,98) ve `ghost219`'daki en zor yer (yerine geçen ağ, sınır 2 kod).

| Çekirdek | Figürün ayrıntısı 2,00 / 3,00 | `ghost219` en zor |
|---|---:|---:|
| 3×3, yalnız duvar rengi | 0,978 / 0,975 | 1,93 |
| 3×3, düz | 0,991 / 0,990 | 2,60, **kaldı** |
| 3×3, pay 0,10'da kısılıyor | 0,983 / 0,981 | 1,93 |
| 5×5 (1-4-6-4-1), 0,10 | 0,977 / 0,974 | bakılmadı |
| 5×5 (1-2-3-2-1), 0,10 | 0,988 / 0,988 | 2,05, **kaldı** |
| **5×5 (1-2-3-2-1), 0,07** | **0,985 / 0,985** | **1,93** |

Tek sahnenin ölçüsü ±0,005 oynuyor. Seçilen çekirdek dört geliştirme sahnesinde ve iki güçte altı sınırın hepsini tutuyor. `ghost219`'un sınırı değişmedi.

## Sınav

Aday `d933bd29`, sınırlar ve sahneler ondan önce yazıldı (`ON-KAYIT.md`, ilk hâli `809d6c8b`, ikinci eki `c9468621`). Birinci küme h2, altı görülmemiş sahne, bir kez puanlandı.

| Sınır | 2,00 | 3,00 |
|---|---|---|
| 1. Hayalet payı en çok Sade'nin yarısı ve Ekstrapolasyon + 0,2 | **kaldı**: 14,8 (Sade 15,5, Ekstrapolasyon 11,0) | **kaldı**: 16,8 (17,6 ve 16,2) |
| 2. Hiçbir sahnede artmaz | **kaldı**: `g-mermer`, `g-sponza` | **kaldı**: `g-kar`, `g-mermer`, `g-sponza` |
| 3. Titreme | geçti: figürün yakınında 4,47 (4,61) | geçti: 4,48 (4,64) |
| 4. İnce ayrıntı her sahnede ×0,98 | **kaldı**: `g-duz` duvarı 0,977 | **kaldı**: `g-duz` duvarı 0,967 |
| 5. Ton | geçti | geçti |
| 6. NR'nin etkisi ×0,97 | **kaldı**: `g-perde` 0,909 | **kaldı**: `g-perde` 0,914 |

Ne anlatıyor:

- İzin kendisi `g-perde`'de görülüyor (kıvrımlı kumaş, Ekstrapolasyon'da yok): 6,2'den 1,2'ye, 3,00'te 6,3'ten 1,8'e indi. Aynı sahnede figürün yakınındaki titreme de %27 azaldı.
- 1. ve 2. sınırı sert dokulu sahnelerde iz bırakmayan Ekstrapolasyon da tutamıyor (sınavdan önce yazıldı). Yine de `g-mermer`'de basamağın 1,9'dan 2,5'e çıkması gerçek bir yan etki:
  yeni açılan yere çevreden taşınan artış, dokusu çok değişen duvarda yerin kendi artışı değil.
- `g-duz` neredeyse dokusuz bir duvar. Orada 2.1.18'in Sade'si de iz bırakmıyor, düzeltme yalnız ince dokuyu biraz yumuşatıyor.
- `g-perde`'deki etki kaybı en azından kısmen izin kendisi: ölçü duvarın her yerini sayıyor, kalan iz de NR etkisi sayılıyor. Ekstrapolasyon'un oranı 0,873. Sınır buna göre yumuşatılmadı, kaldı sayıldı.

İkinci küme h3 geçersiz çıktı: Sade'nin ortalama payı 0,73 / 0,35 (en az 1 olmalıydı). Düz zeminlerde 2.1.18 iz bırakmıyor.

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
