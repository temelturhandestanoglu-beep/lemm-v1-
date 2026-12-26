# Sade V4 · 3.00’da iz, ışık ve titreme

**Karar · V3 korundu.** 18 yeni adayın hiçbiri görüntü, iz ve kararlılık koşullarını birlikte karşılamadı. Tek kodluk bir değişikliğin ek düzeltmede büyük bir sıçrama yaratmasını sınırladım. Hareketli gölgelerde ve ışık değişimlerinde risk sürüyor. Oyun sürümü değiştirilmedi.

Balance önceki araştırma adayı. Guard, parlak bölgede değişen iki düzeltme arasına bir sınır koyuyor. Plain aynı sınırı kullanıp koyu bölgede Balance’ın renk hesabını koruyor. İkisi de dört komşudan alınan ayrıntıyı kullanıyor.

## Koyu yüzeyde kalan iz

İki vekil ağda aynı yüzeyi bir kez hareketli cisimle, bir kez boş olarak çalıştırdım. Düz koyu duvar testi dört hızdaki ilk üç kareyi ölçüyor. Dokulu ve kademeli renk içeren yüzeyler iki hızda aynı pikselleri altı kare izliyor. Değerler 0–255 ölçeğinde, küçük değer daha iyi. Fark, eski renk izine ek olarak görüntü işlemenin yakın çevrede yarattığı farkları da içerebilir.

| Yöntem | Düz iz | Düz dalgalanma | Dokulu iz | Dokuda büyüme | Kademeli renk | Komşuya taşma |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 0,0965 | 0,0746 | 0,8202 | 0,0803 | 0,2000 | 0,0000 |
| Balance | 0,0965 | 0,0746 | 0,6438 | 0,0945 | 0,2476 | 0,6450 |
| Lead | 0,0965 | 0,0881 | 0,6597 | 0,0904 | 0,2076 | 0,2751 |
| Soft | 0,0965 | 0,0881 | 0,6618 | 0,0902 | 0,2076 | 0,4714 |
| Guard | 0,0965 | 0,0881 | 0,6618 | 0,0902 | 0,2076 | 0,4805 |
| Plain | 0,0965 | 0,0746 | 0,6459 | 0,0940 | 0,2476 | 0,4805 |
| Fence | 0,0965 | 0,0746 | 0,6618 | 0,0902 | 0,2076 | 0,4805 |

Büyüme ölçümünde hata küçülürken sıfır yazılıyor. Hata büyürse artan kısım, işaret değiştirirse sıfırın ötesine geçtiği kısım hesaba katılıyor. Sabit bir iz bu ölçüde sıfır verebildiği için toplam izle birlikte okumak gerekir. Son sütun ayrı bir hata enjeksiyonundan geliyor. B katkısına yanlış renk eklendiğinde hemen yanındaki temiz şeritte oluşan RMS farkı gösteriyor.

**Plain** dokulu koyu duvarda ortalama farkı V3’e göre %21,3 azalttı. İki kodu aştıktan sonra sınırın altına inip tekrar aşan kanal dizilerinin oranı %0,316’dan %0,096’ya düştü. Buna rağmen küçük farkları da sayan büyüme ölçümü %17,0 yükseldi. Kademeli renk içeren duvarda dört koşulun dördü de geriledi.

**Guard** dokulu duvarda ortalama farkı %19,3 düşürdü. Renkteki kademeli değişimi Plain’den daha iyi izledi. Ancak düz duvardaki dalgalanma V3’ten yüksek kaldı. **Fence** küçük renk farklarında bu düzeltmeyi devre dışı bıraktı. Düz duvar düzeldi, sabit koyu alanlarda 12 grubun beşinde ilk hibritin hatası aşıldı.

Üç yöntemde de dokulu duvarda yeniden büyüme dört koşulun ikisinde V3’ten kötü. Kesirli kamera kaymasında geçiş RMS değeri 12 koşulun beşinde yükseldi. En büyük artış 0,0025 kod. Bu sayısal farkın algılanabildiğine ilişkin bir ölçüm yok.

## Işık dönüşünde ilk iki kare

Üç yüzey, iki vekil ağ ve dört ışık geçmişi için aynı piksellerdeki farkı altı kare boyunca ölçtüm. İlk iki sütun, yeni girdinin iki koşuda yeniden aynı olduğu ilk iki kareyi gösteriyor. Son iki sütun farklı bir parlama deneyine ait.

| Yöntem | İlk kare | İkinci kare | 6 kare ort. | Büyüme | Ayrı test 1 | Ayrı test 2 |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 3,4474 | 0,4840 | 0,6780 | 0,0538 | 2,9534 | 1,2473 |
| Balance | 3,3057 | 0,4745 | 0,6488 | 0,0554 | 2,5442 | 1,2631 |
| Lead | 3,2615 | 0,4520 | 0,6379 | 0,0532 | 2,4787 | 1,2344 |
| Soft | 3,2775 | 0,4499 | 0,6402 | 0,0527 | 2,5974 | 1,2675 |
| Guard | 3,2788 | 0,4503 | 0,6405 | 0,0527 | 2,5974 | 1,2675 |
| Plain | 3,2762 | 0,4610 | 0,6417 | 0,0538 | 2,5981 | 1,2666 |
| Fence | 3,2788 | 0,4503 | 0,6405 | 0,0527 | 2,5981 | 1,2666 |

Kararma ve altıncı indekste sönen parlama her yöntemde altı kare boyunca aynı hata dizisini verdi. İki eş sonucu bir kez sayınca 18 karşılaştırma kalıyor. Aşağıdaki tabloda bu tekrar çıkarıldı. Ayrı parlama deneyinin sekiz koşulu ayrıca verildi.

| Yöntem | 18 koşul ort. | İlk kare kötü | İkinci kare kötü | 6 kare kötü | Büyüme arttı | Ayrı testte ikinci kötü |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 0,7145 | 0/18 | 0/18 | 0/18 | 0/18 | 0/8 |
| Balance | 0,6828 | 5/18 | 4/18 | 6/18 | 5/18 | 2/8 |
| Lead | 0,6713 | 0/18 | 0/18 | 0/18 | 4/18 | 0/8 |
| Soft | 0,6735 | 0/18 | 0/18 | 0/18 | 4/18 | 2/8 |
| Guard | 0,6738 | 0/18 | 0/18 | 0/18 | 4/18 | 2/8 |
| Plain | 0,6749 | 0/18 | 0/18 | 0/18 | 4/18 | 2/8 |
| Fence | 0,6738 | 0/18 | 0/18 | 0/18 | 4/18 | 2/8 |

Lead her iki ışık deneyinde de ilk iki kareyi korudu ama sabit görüntüde 12 grubun tamamında ilk hibritin N3 hatasını aştı. Guard ve Plain için ayrı parlama deneyinin ikinci karesinde sekiz koşulun ikisinde gerileme görüldü.

Koyu yüzey aydınlanırken eski geçmişin etkisi altıncı karede de ölçüldü. İki ağın ortalaması V3 0,1801, Balance 0,1595, Guard 0,1522, Plain 0,1601. Diğer 22 ışık koşulunda üçüncü kareden altıncıya kadar fark sıfırdı. Bu sonuç sadece sınanan geçmiş ve yüzeyler için geçerli.

## V4 nerede durmalı?

**Sabit karedeki kazanç hareket sırasında da korunmalı.** Beğenilen V3 görüntüsünde yüze, dokuya ve malzemeye katılan ayrıntı korunmalı. Karakter çekildiğinde arkasındaki koyu yüzey hızla kendi rengine dönmeli. Parlama bittiğinde önceki aydınlığın izi kalmamalı. Birinci ve ikinci temiz kare ayrı ayrı incelenmeli.

1. Bu turda 1.00 ve 2.00 denetim olarak kalsın. 3.00 için bulunan formülün diğer düzeylerde de yararlı olduğu ayrıca gösterilmedikçe taşınmasın.
2. Düz ve dokulu gölge, ince çizgi, hiç kapanmayan kontrol alanı, kamera duruşu ve hareketli ışık ayrı koşullar olsun. En kötü sahnedeki kaybı daha iyi bir ortalamayla örtmeyelim.
3. Gerçek kartta aynı oyun bölümü, ayarlar, kayıt ve güç koşullarıyla V3 ve aday sırayla ölçülsün. Ortalama FPS, en düşük yüzde birlik FPS, uzun kare süreleri ve girişten görüntüye gecikme ayrı karşılaştırılsın. Kare üretimi açıksa temel kare hızı ve ekrana gelen kare hızı ayrı raporlansın.
4. Dört komşu düzeltmesi hatalı veriyi temiz komşuya taşıdığı sürece genel etkinleştirme yapılmasın. İlk adım, bir komşuya güvenilemediğinde o komşunun katkısını düşürmeyi ve o bölgedeki V3 çıktısını korumayı sınamak. Mevcut deneylerde bu davranışın bütün koşullarda güvenli olduğu gösterilmedi.

Üç stil ve 12 grup eşit ağırlıkla birleştirildiğinde N3 RMS hatası V3’te 4,0161 ve ilk hibritte 3,6169. Guard 3,5982 ve Plain 3,5778. İlk hibritin üstüne sağlanan ek azalma sırasıyla yaklaşık %0,52 ve %1,08. Bu kadar küçük bir ek fark için hareket kalitesini veya performansı riske atmayı önermiyorum. Aynı kayıt üzerinde daha fazla katsayı aramayı burada bırakmak, yeni hareketli sahnelerle hatalı komşuyu ayırmaya odaklanmak daha anlamlı.

## Bir kodluk oynamayı neden ayrıca ölçtüm?

Soft, ilk katkı A’nın büyüklüğüne göre iki farklı parlaklık düzeltmesi arasında geçiyor. Geçiş yumuşak olsa da iki düzeltme birbirinden uzaksa küçük bir değişiklik sonuca fazla yansıyor. Seyrek taramada en büyük tepki 2,49 koddu. Tam tarama daha kötü örnekleri de yakaladı.

A’yı her merkezde ayrı ayrı RGB’nin üç kanalında birlikte bir kod artırıp azalttım. Komşuları, giriş rengini, ikinci katkı B’yi ve V3 tabanını sabit tuttum. Ölçüm yalnız ek düzeltmenin en büyük kanal değişimidir. Dört grup ve üç stil toplam 4.478.976 konum ve stil eşleşmesi verdi. Aynı konum farklı stillerde tekrar sayıldı.

| İki düzeltme arasındaki sınır | En büyük değişim | 1 kodu aşan | İlk hibritle eşit veya daha iyi N3 grubu | V3’ten kötü ışık kestirimi |
|---|---:|---:|---:|---:|
| Soft, sınır yok | 3,0980 | 31.513 | 12/12 | 0/18 |
| 1,00 | 0,6458 | 0 | 12/12 | 1/18 |
| **1,50 · Guard** | **0,8866** | **0** | **12/12** | **0/18** |
| 1,67 | 0,9679 | 0 | 12/12 | 0/18 |

1,50’yi seçtim. Denenen değerlerde ilk iki temiz kare için kestirilen avantajı koruyan en sıkı sınır buydu. Bu 18 kestirim yalnız kararma sonrasındaki ilk kareyi ve belirli bir parlama sonrasındaki ilk iki kareyi içeriyor. Aşağıdaki Vulkan ölçümlerinin kapsamı daha geniş.

Guard’da aynı deneyin matematiksel üst sınırı 0,90973 kod. Bu sınır tam destek ve ideal aritmetik gerektiriyor. Hareketle birlikte değişen komşular, B, V3 tabanı veya FP16 yuvarlaması hesaba dahil edilmedi. Ekranın tamamı için böyle bir sınır yok. Ayrıntılı hesap deney arşivinde SINIR.md içinde.

## Sabit görüntüde NVIDIA referansı

Mochizuki’nin [Witcher 3 kayıtlarındaki](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/tree/e9c63bd1e93a9e92fbd46ebcec8c29b88d7a5432/docs/ngx-verification/310.9.16/renodx-style-stack) dokuz JPEG’i dosya özetleriyle doğruladım. N3, NVIDIA DLL’inin üç değerlendirmeli sabit kaydı. N1 tek değerlendirmeli kaydı. Karşılaştırma, kayıtlı AMD çıktıları üzerinden hesaplanan ekran düzeltmesini ölçüyor. 3.00 ayarında her kare için üç ağ çağrısı yapılmıyor.

| N3 hedefinden RMS uzaklık | Standard | Natural | Cinematic | İlk hibritten kötü bölge |
|---|---:|---:|---:|---:|
| V3 | 4,5767 | 4,0581 | 3,3124 | 370/384 |
| İlk hibrit | 4,1800 | 3,6169 | 2,9482 | 0/384 |
| Balance | 4,1206 | 3,5800 | 2,9216 | 123/384 |
| Lead | 4,2148 | 3,6318 | 2,9981 | 188/384 |
| Soft | 4,1574 | 3,6066 | 2,9442 | 107/384 |
| Guard | 4,1494 | 3,6037 | 2,9390 | 89/384 |
| Plain | 4,1210 | 3,5831 | 2,9292 | 136/384 |

Her stil için dört eşit büyüklükte grubun tüm piksellerini birleştirdim. Grup başına 32 ayrık bölgede 373.248 piksel var. Guard ve Plain 12 grup ortalamasının tamamında ilk hibritin genel N3, koyu N3 ve koyu renk hatasını aşmadı. Yatay ayrıntı hatası Guard’da iki, Plain’de 12 grubun tamamında arttı. Her ikisi de N1 hedefinde 12 grupta ilk hibritten uzaklaştı. Balance’ın sabit N3 ortalaması üç stilde de bu iki adaydan daha düşük kaldı.

Bu sahne aynı zamanda katsayı seçiminde kullanıldı. Sonuç bağımsız bir oyun sınaması veya DLSS 5 ile eşdeğerlik kanıtı sayılamaz. N3 uzaklığını görsel benzerlik yüzdesine çevirmedim. Hareketli karşılaştırmalarda gerçek NVIDIA hedef dizisi yok.

## Renk titremesi, gürültü ve ince çizgi

Balance’ın iki ağırlığını sırayla ilk karedeki değerinde tuttum. Aynı parlaklıkta renk salınımında V3’e göre fazla hata büyümesinin %94,5’i, ortalama katkıyı denetleyen ağırlığı sabitleyince kayboldu. Ancak toplam RMS 1,5413’ten 1,5599’a çıktı. Bu deney için kullanılan sabitleme shader’a veya geçmişe eklenmedi.

| CPU ölçümü | V3 | Balance | Guard | Plain |
|---|---:|---:|---:|---:|
| Renk salınımında büyüme | 0,05233 | 0,09203 | 0,05017 | 0,09203 |
| Koyu renk salınımında büyüme, ikinci sahne | 0,04383 | 0,12062 | 0,03885 | 0,12062 |
| RGB8 girişte renk salınımı | 0,07513 | 0,11277 | 0,07335 | 0,11277 |
| Seyrek ±1 gürültüde çıkış değişimi RMS | 0,40552 | 0,40552 | 0,59954 | 0,40552 |
| Zayıf çizgide yatay fark hatası | 0,05165 | 0,05165 | 0,38659 | 0,05165 |
| 3/8 piksel kaymada büyüme | 0,00699 | 0,00943 | 0,00688 | 0,00943 |

Guard koyu renk değişiminde başarılı. Düşük kontrastta küçük bir giriş farkını gerçek doku saydığı için gürültüye hassas. Plain, Balance’ın koyu alan hesabını kullanıyor. Bu da renge bağlı dalgalanmayı geri getiriyor. İki sonucu aynı yöntemin başarısı gibi toplamadım.

## Oyun dokuları üzerinde kayma ve parlama

[Beş oyun görüntüsünden](https://github.com/GrimsVerk/nr-runtime-research/tree/4999b78c9c47ab0ee1b6763bf5f4dafdb86fbbc5) yalnızca işlem öncesi kayıtları aldım. Her birinde iki bölge kullandım. Kayma, durma ve ışık darbesi hesapla üretildi. Gerçek oynanış kaydı veya hareketli NVIDIA referansı bu deneyde yer almıyor.

| On bölgede ortalama | V3 | Balance | Guard | Plain |
|---|---:|---:|---:|---:|
| 3/8 piksel kaymada toplam RMS | 2,4534 | 1,3687 | 1,4238 | 1,3659 |
| Aynı kaymada hata büyümesi | 0,09822 | 0,10106 | 0,10125 | 0,10066 |
| Durma sırasında büyüme | 0,06011 | 0,06160 | 0,06195 | 0,06137 |
| Hareketli parlama sonrasında RMS | 6,5951 | 7,1261 | 7,1212 | 7,1411 |
| Aynı parlamada büyüme | 0,08703 | 0,08463 | 0,09176 | 0,08456 |

3/8 piksel kaymada iki adayın da toplam hatası azaldı. Hatanın yeniden büyüyen kısmı ise V3’ün üstünde kaldı. Hareketli parlama testinde iki farklı geçmişten gelen çıktılar karşılaştırılıyor. Burada iki adayın da toplam farkı V3’ten yüksek. CPU deneyinde tüm komşulara güvenilebildiği varsayıldı. Gerçek shader’ın eksik geçmiş ve yeni yüzey davranışını Vulkan sınaması kapsıyor.

## Test kapsamı

- Yazılımsal Vulkan, 384 × 216, iki vekil ağ. Altı grupta 12 iş. Her işte 240 hata enjeksiyonu, 1.056 kamera, 3.600 duvar ve 2.880 eşlenmiş kare hesabı. Toplam 93.312 kare çalıştırması içinde tekrarlar, V3, Balance ve boş yüzey kontrolleri var. Bunlar bağımsız oyun kareleri sayılmaz.
- CPU’da dört kez 4.096 adımlık akış, 1.584 adımlık renk ve kayma, 1.824 adımlık çapraz hareket ve renk, 1.440 adımlık gürültü ve 6.720 adımlık ek doku deneyi yapıldı. Toplam 27.952 hesap adımı. Aday ve denetim tekrarlarıyla bu sayıyı çoğaltmadım.
- Birim testleri 15 bozuk kayıt örneğini reddetti. Daha önceki V3 ve Balance kayıtlarıyla yapılan 1.512 karşılaştırma aynı çıktı. Test edilen 1.00 ve 2.00 kilitlerinde değişen piksel yok. Sekiz V3 kaynak dosyasının özeti değişmedi.
- Ağ girdisine, geçmiş yazımına, kuyruklara ve beklemelere müdahale edilmedi. Ek ağ çağrısı yok. Optimize edilmiş SPIR-V’de görüntü okuması 674, yazma 131 ve bariyer 15 olarak kaldı. Statik aritmetik sayısı V3’te 10.754, Plain’de 10.879, Guard’da 10.910. Bu sayılar GPU süresi veya giriş gecikmesi ölçümü sağlamaz. RX 9070 XT’de oyun içi FPS, kare süreleri ve giriş gecikmesi ölçülmedi.

[Merkez ağırlığı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52003233801) · [Doku](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52003408258) · [Işık](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52003695843) · [Kararlılık](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52003928091) · [Soft](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52005121690) · [Guard](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52005780308)
