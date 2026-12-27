# İlk kare · 21. seri, 3,00

**Dört aday da elendi. V3 kullanımda.** Beech’in koyu düz duvarda izi %30,58 düşerken dalgalanması %0,65 arttı. Işık açıldığında ilk tepkiyi kuvvetlendirmek bazı merkezleri düzeltti. Aynı düzeltmeyi bir sonraki karede kaldırmak duvarda yeni bir değişim yarattı.

[Adaylar ve seçim](GLADE-PLAN.md) · [Tekrar](GLADE-REPLAY.md) · [Özet](evidence/glade_summary.json) · [Tüm kayıplar](evidence/glade_regressions.json) · [Denetim](gladeaudit.py)

## İki ayrı deney

Ash ile Birch aynı renk hesabını, Beech ile Maple ikinci renk hesabını kullanır. Geçmiş geçersizken yalnız Birch ve Maple, güncel katkının enerjisi karşı katkının iki katını ve gürültü payını aşarsa ek düzeltme yapar. Geçerli geçmişte her çiftin iki üyesi eş sonuç vermeli. Bu ayrımı [ilk gözlem](ONSETTRACE.md) ve [zamansal gradyan araştırması](ENERGY-RESEARCH.md) açıklıyor.

Ön kayıttaki Joint ve Balance kıyasını aynı N1 bütçesinde okumak gerekiyor. 7,43 bütçesinde [eğitim N3 hatası](evidence/gladepair.json) RGB sınırlarından sonra Joint 3,87201 ve Balance 3,86819, saklamadan sonra 3,88070 ve 3,87673. Ash ve Birch için kullanılan Joint’in bütçesi ise 7,46. [Diğer renk uzayları](FORKFIT.md) ve başarısız eğitimler kayıtta tutuldu.

## Yazılımsal Vulkan

İki ağın aynı sahne ve yaşlarda ölçülen değerleri. Küçük değer iyi. Işık sütunu 18 koşulun ortalaması. [Ayrıntılar](evidence/gladelight.json) ve [hareket verisi](evidence/glade_motion.json) en kötü koşulları ayrı saklar.

| Yöntem | Düz iz | Düz dalga | Koyu doku izi | Doku dalgası | Renkli duvar izi | Duvar dalgası | Işık |
|---|---:|---:|---:|---:|---:|---:|---:|
| V3 | 0,09646 | 0,07458 | 0,82018 | 0,64926 | 0,40768 | 0,43249 | 0,71453 |
| Shield | 0,10645 | 0,10023 | 0,63933 | 0,63797 | 0,34247 | 0,47808 | 0,52756 |
| Elm | 0,08354 | 0,08710 | 0,61548 | 0,62853 | 0,35958 | 0,48275 | 0,40068 |
| Ash | 0,08621 | 0,08113 | 0,61530 | 0,62620 | 0,37942 | 0,48738 | 0,38475 |
| Birch | 0,09599 | 0,09784 | 0,61460 | 0,62700 | 0,38764 | 0,50266 | 0,38038 |
| Beech | 0,06697 | 0,07506 | 0,61313 | 0,62332 | 0,37754 | 0,48331 | 0,37450 |
| Maple | 0,07976 | 0,09605 | 0,61252 | 0,62410 | 0,38761 | 0,49871 | 0,37020 |

Beech düz duvarda sekiz koşulun sekizinde izi azalttı. Dalgalanma beşinde arttı. Renkli duvarda sekiz koşulun yedisinde dalgalanma arttı. Maple ışık ortalamasında öne çıktı, iki koşulda V3’ün gerisinde kaldı.

[1.344 karelik yerel tekrar](GLADESURFACE.md) alt ağın düz 60 koşulunda Birch’in Ash’e göre ek 1.699 kod² zamansal hatasının 1.195’ini düzeltme kapanırken ölçtü. [576 ek karede](ENERGYCURVE.md) iki farklı enerji eğrisi bu koşulda hatayı düşürdü. Maple’ın Beech’e göre aydınlanma kazancının yalnız %12,2 ile %31,6’sı kaldı. Base ağın düz duvarında ilk düzeltme hep sıfırdı. Buradaki dalgalanma için başka bir müdahale gerekiyor.

## Gerçek NVIDIA görüntüleri

[Aynı Witcher 3 sahnesi](GLADEENERGY.md), üç stil, toplam 96 eğitim ve 288 ayrılmış değerlendirme bölgesi. N1 ve N3 iki farklı NVIDIA görüntüsüne RGB uzaklığını gösterir. Tek sahne hareketli NVIDIA karşılaştırması sağlamaz.

| Tam güven | N1 | N3 | V3’e göre N3 kaybı olan bölge | N3 renk hatası | N3 ayrıntı hatası |
|---|---:|---:|---:|---:|---:|
| V3 | 7,61032 | 4,05875 | 0 | 2,7826 | 2,7047 |
| Elm | 7,6111 | 4,0216 | 197 | 2,7459 | 2,6821 |
| Ash veya Birch | 7,60461 | 4,01383 | 191 | 2,8608 | 2,6549 |
| Beech veya Maple | 7,57433 | 4,06218 | 205 | 2,8773 | 2,6511 |

Ash ve Birch’te N3 kazancı Natural stilinden, N1 kazancı Standard ile Cinematic’ten geldi. Hiçbir stilde iki uzaklık birlikte düşmedi. N1 kaybı 59 bölgede görüldü. Renk şiddeti arttığı halde yönü hedeften uzaklaşan 137.938 pikselin 3.360’ında ikinci geçiş zaten N3’e eşitti. [Materyal ve aydınlatma ölçüleri](evidence/material_glade.json) algısal derinlik üstünlüğünü tek başına kanıtlamaz.

## CPU simülasyonu

[Prism](PRISM.md) eğitimden önce donduruldu. Karakteri ve aydınlatmayı ayrı ayrı çıkaran dört akışta 32’şer koşul ve akış başına 768 kare var. FP16 ardından RGB8 saklamada Birch’in RGB hatası 2,9701’den 3,1069’a çıktı, zaman hatası 3,5782’den 3,3905’e indi. Işıkla aynı anda açılan 216 noktada ilk karenin hedef farkı çıkarılmış hatası V3’te 2,3997, Birch’te 2,0062 ve önceki Cedar’da 1,9722. İkinci karede Birch tekrar V3’ün gerisinde.

En büyük yerel gerileme doğru hareket vektöründe de görüldü. `32x24/36/wide/0/exact` koşulunun 12. karesinde (11, 12) merkezli 5×5 pencere hatası V3’te 1,9794, Beech ve Maple’da 6,0978. Hareketli karakter açılmasında doğrudan iz, komşu hedef farkı çıkarılmadan bakıldığında dört yöntemde de arttı.

| [Önceki sahnelerde olay akışı](evidence/glade_extra.json) | V3 | Ash | Birch | Beech | Maple |
|---|---:|---:|---:|---:|---:|
| Chase, kısmi güven RGB | 4,92837 | 4,33073 | 4,30997 | 4,34929 | 4,32897 |
| Glint, saçtaki parlama RGB | 3,49469 | 3,75729 | 3,75729 | 3,77219 | 3,77219 |
| Driftwall, açılan duvar izi | 4,54295 | 4,54027 | 4,54938 | 4,55024 | 4,56173 |
| Fern, sap RGB | 2,09247 | 2,44182 | 2,44175 | 2,45467 | 2,45458 |
| Ridge, kesme RGB | 7,97968 | 5,73401 | 5,73401 | 5,75442 | 5,75442 |
| Canopy, karakter ardındaki iz | 1,26684 | 1,27308 | 1,27289 | 1,27177 | 1,27139 |

[43.200 karelik kamera deneyinde](evidence/long_glade.json) 32 koşulun her biri 24 saniye. Doğru rehberde Ash’in RGB hatası 6,76551’den 6,29098’e, zaman hatası 5,42826’dan 4,32133’e indi. Duruşta RGB hatası 5,33299’dan 5,72469’a çıktı. Zaman hatası 0,70733’ten 0,54750’ye düşse de 470 yeni renk olayı var. Bozuk rehberle duruşta RGB 5,45264’ten 5,78190’a çıktı ve 745 yeni olay görüldü.

[192 çizgi koşulunda](evidence/lines_glade.json) çizgi renk değiştirirken ve kaldırılırken sırasıyla V3’te 0 / 0, Shield’da 196 / 260, Ash ve Birch’te ayrı ayrı 46 / 50, Beech ve Maple’da 54 / 40 yeni renk olayı var. [2.304 aktarım koşulunda](evidence/transfer_glade.json) Beech’te sayılar 496 / 340. [İşaretli katkı analizi](GLADEJAC.md) hem sürekli hesabın hem de yuvarlamanın payı olduğunu gösterdi.

## Sayısal ve fiziksel sınırlar

[11 girdi kümesinde](evidence/parity_glade.json) 45.098.880 kanal için CPU FP32 ile yazılımsal Vulkan arasındaki en büyük ham fark 0,00004560. 0,0001 sınırını aşan kanal yok. FP16’da 85 fark, son RGB8’de sıfır fark var. [Optimize SPIR-V](evidence/cost-glade.json) sayımında 674 okuma, 131 yazma ve 15 bariyer aynı kaldı. Matematik komutu V3’te 10.754, Ash 11.156, Birch 11.172, Beech 11.182, Maple 11.198. FPS, düşük yüzdelikler, mikro takılma, gecikme ve uzun süreli oyun kararlılığı fiziksel RX 9070 XT’de ölçülmedi.

## 22. serinin başlangıcı

[Arbor](ARBOR.md), [Sprig](SPRIG.md), [stil analizi](STYLEPAIR.md), [tam kod aralıkları](INTEGERLOCK.md) ve [yeniden eğitim](SPRIGJOINT.md) sonuçları ayrı CPU tanılarıdır. İlk geçişteki P hareketi için Common, saklanan iki renk farkının sıçramalarını sıfırlarken mutlak RGB olayları 126’dan 388’e yükseldi. Sıradaki soru, ortak parlaklık ve kanal kodunun aynı yönde ilerlemesini önleyip üç stilin ölçülerini koruyup koruyamadığımız. [Latticewall](LATTICEWALL-SCENE.md) girdileri yeni seçimden önce sabitlendi. 3,00 geçmeden 2,00 ve 1,00 aşamasına geçilmeyecek.
