# Pinion · 5×5 yerel hareket kaybı · 3,00

**En kötü piksel ile en ağır yama farklı sorunları gösteriyor.** En yüksek tek artış çift saçakta +1.415 kod². En ağır yama renkli kakmada +4.079 kod². Buna karşın beş gruptaki toplam pozitif piksel farkının yaklaşık üçte birini tek başına Harbor'un taneli zemini taşıyor. Her iki karedeki görüntü hatasını ayrı ayrı azaltmak, hareket hatasının düşmesini garanti etmiyor.

[Ölçüm](patchrisk32.py) · [Denetimler](test_patchrisk32.py) · [52 konum haritası, dağılımlar ve adresler](evidence/patchrisk32.json) · [31. turun özeti](PINION31.md)

## Aynı konumda üç yöntem

İlk 52 geliştirme koşulunun 22 yerel RGB8 kayıt dosyası okundu. Yalnız V3, Shuttle ve Pinion karşılaştırıldı. Yeni görüntü veya ağ çıktısı üretilmedi. Her yöntemin kendi örtücülü ve temiz eşi arasındaki işaretli RGB farkı e olsun. İki ardışık açık yaş arasındaki hareket enerjisi E = ‖e₂−e₁‖². Artış d = E(Pinion)−E(V3). Pozitif farkların toplamına zarar, negatif farkların mutlak toplamına kazanç diyoruz. Birim kod². Yamada aynı karede açılan 25 pikselin işaretli farkları **önce toplanıyor**, ardından toplamın işareti alınıyor.

| Ölçü | Geçiş sayısı | Zarar görülen | Zarar | Kazanç | Yalnız pozitif farkların P50 / P90 / P99 / P99,9 | Tepe |
|---|---:|---:|---:|---:|---:|---:|
| Piksel | 3.065.400 | 277.186 | 1.654.483 | 9.042.698 | 2 / 12 / 55 / 206 | 1.415 |
| Örtüşen 5×5 | 1.628.990 | 145.554 | 9.620.623 | 116.282.457 | 23 / 167 / 638 / 1.714 | 4.079 |

Yüzdeliklerde küçükten büyüğe dizide yukarı yuvarlanmış sıra kullanıldı. Pencereler ortak piksel içeriyor. İki satırın enerjileri veya sayıları birbirine eklenemez.

**Shuttle'dan değişenler.** Piksel düzeyinde 16 iyileşme, sıfır gerileme var. Bunların 13'ünde V3'ün üstünde kalan hata ortadan kalktı. Üçünde hareket enerjisi hâlâ V3'ten yüksek. Üçü de çift saçakta, ikinci ağda, ilk iki açık yaş arasında.

| Koşul ve konum | V3 | Shuttle | Pinion |
|---|---:|---:|---:|
| warm_near/offset (262,121) | 18 | 1.013 | 81 |
| cool_near/clear (223,92) | 11 | 254 | 81 |
| cool_near/jitter (255,116) | 5 | 189 | 81 |

Örtüşen 155 pencere iyileşti. 77'sinde V3 düzeyine veya altına geçildi. 78'inde +5.601 kod² kaldı. Hiçbir pencerede Shuttle'a göre artış yok. Buna rağmen V3 karşısındaki toplam piksel zararı 1.660.083'ten 1.654.483'e indi, azalma yalnız **%0,34**. 277.183 kötü adımın enerjisi aynı kaldı. Aynı temiz eş ve aynı koşul altında ölçülen bu farklar iki programın değişimine bağlanabilir. İç ağ cevabını veya hangi komşunun kullanıldığını son RGB8 değerlerinden çıkarmıyoruz.

## Kayıp nerede yoğunlaşıyor?

| Grup | Piksel zararı | Tam yama dışında kalan piksel zararı | Örtüşen yama zararı |
|---|---:|---:|---:|
| Duvar ve doku | 101.492 | 623 | 772.390 |
| İki levha | 237.400 | 25.870 | 2.098.807 |
| Çift saçak | 394.640 | 217.489 | 1.259.653 |
| Parlama ve gölge | 195.250 | 37.220 | 872.292 |
| Harbor | 725.701 | 131.915 | 4.617.481 |

Piksel zararının 413.117 kod²'si (%25,0) aynı açılma zamanlı hiçbir tam pencereye girmiyor. 188.050 kod² daha, içinde yer aldığı her pencerenin net toplamında diğer piksellerin kazançlarıyla kapanıyor. Pozitif pencerelerce görülebilen bölüm 1.053.316 kod². Özellikle çift saçakta yalnız tam yamalara bakınca piksel zararının yarısından fazlası kapsama dışında kalıyor.

* Harbor'un taneli zemini 351.700 geçişte 543.765 kod² zarar taşıyor. En büyük toplam bu sınıfta. En yoğun sınıflar ise parlama ve gölgedeki tek piksellik çizgi (38.041 / 7.360 = 5,17 kod²/geçiş) ve renkli kakma kesişimi (7.932 / 1.670 = 4,75). Payda bu etiketlerdeki bütün geçişler.
* İlk yaş geçişinde piksel zararı 974.025 kod² (%58,9). Sonraki dört geçişte sırasıyla 388.851, 147.057, 97.111 ve 47.439. V3 sahnesinde R−G ve B−G sabitken Pinion'da en az biri bir koddan fazla değişen 17.346 geçişteki pozitif zarar 132.206 kod² (%8,0). Renk sıçraması ve hareket kaybı farklı olaylar.
* Yama merkezi etiketi ile içindeki tüm piksellerin etiketi ayrıldı. Birden fazla zemin etiketi taşıyan 279.970 pencere geçişi toplam yama zararının 5.215.293 kod²'sini taşıyor. Duvar ve doku grubunda yalnız sahne sınıfı biliniyor. Diğer gruplarda özgün girdi maskeleri kullanıldı. Aynı etiket, tek renk garantisi vermiyor.

### En ağır yerel harita

İlk ağ, renkli kakma, karşıt hareket, (158,99), 5. kare, ikinci açık yaş. V3 toplamı 402, Shuttle ve Pinion ayrı ayrı 4.481. Soldan sağa x artıyor, yukarıdan aşağıya y artıyor. Hücreler Pinion−V3 farkı.

```text
  3   443     3    −4   443
722    −4     9   443     2
  0   −40   429     2     0
 11   149   385     2     0
722   −13    −8   378     2
```

Bu yamanın +4.079 farkında renkli çizgilerin arasındaki zemin +3.976, soğuk çizgi +128, kesişimler +11 ve sıcak çizgi −36 kod² taşıyor. İkinci ağda da aynı konum ve yaş +3.540 ile en ağır yama. Yalnız çizginin kendisini sınırlamak yanındaki zemini kaçırabilir.

## Tekrarlanan ölçümler ve örtüşmesiz kontrol

En büyük 100 yama artışının 68'i aynı karşıt kakma sahnesinin iki ağından geliyor. 100 × 25 üyelik aynı koşul ve karedeki koordinatlara indirgenince **507 ayrı piksel-geçiş** kalıyor. İki ağı aynı fiziksel geometride birleştirince 398. Yüksekten düşüğe tarayıp bir önceki seçimin herhangi bir pikseline değenleri atınca sırasıyla 11 ve 9 yama seçiliyor. Bu açgözlü tarama en büyük ayrık küme garantisi vermez. Eşitlikte kayıt, yaş ve merkez sırası kullanıldı. İlk 100 tek pikselde iki ağ ve çift saçak hareket ikizleri aynı geometriye eşlenince 87 adres kalıyor. Çift saçakta bilinen (7,5) kayması geri alındı. Bu sayım yalnız yer ve zamanı birleştirir. Farklı ağlar veya hareket girdileri aynı RGB çıktısını vermek zorunda değil.

Yama merkezleri (x mod 5, y mod 5) ile 25 başlangıca ayrıldı. Her başlangıç **ayrı** değerlendirildi. Tek koşul, tek geçiş ve tek başlangıçta bir piksel en çok bir kez sayılıyor. Harbor için konum izlenen dünya adresi. Başlangıca bağlı olarak 5.538–6.070 yama geçişi zararlı ve toplam zarar 361.081–410.109 kod². Her başlangıçta zararın **%94,6–98,0'i**, hiçbir pikselin yama içindeki brüt pozitif farkın yarısından fazlasını tek başına taşımadığı pencerelerde. Örtüşmesiz hesap aynı sahne ve ardışık kareler arasındaki istatistiksel bağımlılığı kaldırmıyor.

## İki uç küçülürken hareket nasıl büyüyor?

Yamada her yaş için RGB değerleri tek bir 75 bileşenli artık vektörü olarak ele alındı. İki ardışık artık u ve v için aşağıdaki iki eşitlik geçerli.

```text
E = ‖u‖² + ‖v‖² − 2⟨u,v⟩
  = (‖u‖−‖v‖)² + 2(‖u‖‖v‖−⟨u,v⟩)
```

İlk açılımda iki uçta da Pinion'un artık enerjisi V3'ü aşmazken 135.774 piksel geçişi ve 88.917 pencere geçişi kötüleşiyor. Bunlar piksel zararının %40,7'si, yama zararının %51,1'i. Aynı renk hatasının kararlı biçimde sürmesi V3'te küçük bir hareket enerjisi verebilir. Pinion iki ayrı kareyi temiz eşine yaklaştırsa bile artıkların hızla değişmesi daha yüksek hareket enerjisi doğurabilir.

İkinci açılımda ilk terim uzunluk değişimi, ikincisi yön ayrılığı ile iki uzunluğun çarpımına bağlı. Sıfır vektör için bölme gerekmiyor. Her terimin Pinion−V3 farkı ayrı alındı. Hangisi daha büyükse geçiş o sınıfa yazıldı. 10⁻⁷ kod² içinde eşit kalanlar ayrıldı. İki uçta da V3 aşılmadığı hâlde oluşan 4.914.662 kod² yama zararının 3.441.847'sinde uzunluk, 1.472.623'ünde yön terimi baskın, 192'sinde farklar eşit sayıldı. Bunlar sınıfların taşıdığı **toplam zarar**, tek tek terimlerin değerleri değil. Yön burada RGB artık vektörünün veya bütün yamanın yönü. Algısal ton açısı ölçülmedi.

**Sonraki deneye öneri.** Yalnız tekil yüksek cevapları kesmek yerine açılmanın ilk iki yaşında uzamsal olarak yayılan hatayı ve ardışık katkıların büyüklük değişimini birlikte sınamak daha geniş bir riski hedefler. İki uçtaki görüntü hatası, tüm piksel geçişleri ve örtüşmesiz yamalar ayrı korunmalı. Buradaki temiz eş ve V3 yalnız ölçümde var. Çalışma anında bunlara erişebilen bir öneri varsayılmadı.

## Tekrar

```bash
source /workspace/scratch/env.sh
taskset -c 2 python3 -B -m unittest -v test_patchrisk32
taskset -c 2 python3 -B patchrisk32.py /workspace/scratch
```

İkinci komut önceki 52 koşulu yeniden okuyarak dosyayı bayt düzeyinde karşılaştırır. Yeni kayıt için `--record` yalnız hedef yoksa kullanılabilir. Kaynak özetleri, 31. tur kanıtının SHA-256 değeri, ham dosya ve yöntem özetleri, V3 eşleri, yaş toplamları ve eski tepe değerleri doğrulanıyor. Kayıtta `groups → records → peak` konum haritasını, `changed` değişen (x, y, hedef yaş, V3, Shuttle, Pinion) değerlerini, `summary` tüm grupları, `overlap` ilk 100 konumu veriyor. Sekiz test ve ikinci tam hesap geçti. Kanıt SHA-256 değeri `82fa2db36c94625c01f357ce4dc8082a0c6ed0ff8c44475a20a015ad700eb6dd`.
