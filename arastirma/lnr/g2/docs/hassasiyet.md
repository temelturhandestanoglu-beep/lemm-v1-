# H1 • Aynı sRGB8 aktarımında kırpma

Bu ek tanıda önceki 320×180 sonuçları incelendikten sonra aynı sekiz Neverball bölümü tekrar ölçüldü. Yeni bir kör sınav açılmadı. Seçilen ağırlıklar, kilit, eşikler ve kararlar değişmedi. Canlı Y zaten sRGB8 üzerinden kaydedilmişti. Ana karşılaştırmadaki diğer yöntemler doğrusal kayan nokta çıktısıyla ölçülmüştü. H1 bunları da aynı ekran kodlarına aktarınca farkın ne kadar değiştiğini sınar.

## Yöntem

* `holdout.verify()` ile kilit ve kayıtlı dosyalar doğrulanır. `holdout.game_controls()` sabit denetimleri getirir. Yeni eğitim, ayar veya görüntü yakalama yapılmaz.
* `game_target.aggregate` önceki 8 × 3 aynı fizik anını kullanır. X, Y ve diğer altı tamponun dosya özetleri önceki kayıtla karşılaştırılır. Yeniden çizim ve sunumda RGB eşitliği, X ve Y için sRGB8 gidiş dönüşü, Y'nin bağımsız F tahminine göre en çok bir kod sapması ve özgün üç ölçünün eşliği aranır.
* Her yöntemin doğrusal sonucu `game.proof.codes` ile sRGB8'e yuvarlanır, `floats` ile doğrusal alana geri açılır. T, daha yoğun çizimin doğrusal 2×2 ortalaması olarak kalır. T'yi tekrar sekiz bit yapmadık. Canlı Y için yeniden yuvarlama uygulanmadı.
* MAE ve kırpma paydası 4.147.200 kanal, doku için 1.382.400 piksel. Kırpma, hedef kanalı 0 ile 1 arasında iken çıktı kanalının 0 veya 1 olmasıdır. Doku, parlaklık hatasının 3×3 yerel ortalamasından mutlak sapmasıdır. Üç ölçüde de düşük değer daha iyidir.
* Önce bölümdeki üç karenin, sonra sekiz bölümün eşit ağırlıklı ortalaması alınır. Eşli fark denetim eksi canlı F'dir. Artı işaret F yararınadır. Aynı oyundaki bölümler 2027 tohumuyla 4.000 kez geri koyarak örneklenir. Aralık uçları yüzde 2,5 ve 97,5'tir. Tekil piksel veya kare bağımsız bölüm sayılmadı.

## Sonuç

**Kırpma denetiminin tamamı yine KALDI.** Eşit aktarımda canlı F, yeniden eğitilmiş A1 ve yalnız piksel ağından daha az kanalı sınıra taşıdı. İlk tablodaki sıralama bu iki modelde tersine döndü. Renk dönüşümü ve sabit komşu karışımıyla kıyasta ise en kötü bölümdeki gerileme 0,001 sınırının üzerinde kaldı. Bu değişiklik ana kararı değiştirmiyor.

| Yöntem | sRGB8 MAE | sRGB8 kırpma | sRGB8 doku | Aktarım öncesi kırpma |
|---|---:|---:|---:|---:|
| X | 0,00412022 | 0,00448688 | 0,00435170 | — |
| Canlı F | 0,00387272 | 0,00264468 | 0,00401566 | — |
| Çevrimdışı F | 0,00387272 | 0,00264468 | 0,00401566 | 0,00136526 |
| Oyun rengi | 0,00472019 | 0,00215133 | 0,00434133 | 0,00091146 |
| Oyunda yeniden eğitilen A1 | 0,00412935 | 0,00431375 | 0,00435214 | 0,00208864 |
| Oyun piksel ağı | 0,00412297 | 0,00449773 | 0,00435172 | 0,00185619 |
| Donmuş A1 | 0,02036593 | 0,04483845 | 0,00546933 | 0,04345727 |
| %25 komşu karışımı | 0,00457331 | 0,00087143 | 0,00413512 | 0,00005208 |

Canlı F ile aynı ağırlıkların çevrimdışı çıkışı arasında 4.147.200 kanalın beşinde bir kod farkı bulundu. Kırpma oranları aynıydı. Çevrimdışı F için sekiz bite aktarım tek başına MAE'yi 0,00001523, kırpmayı 0,00127942 ve doku hatasını 0,00002719 artırdı. Düşük ve yüksek uçlarda doğru aralıkta kalan bir değer de en yakın koda yuvarlanınca sınıra ulaşabilir. Bu nedenle kırpma oranı yalnız ağdan kaynaklanan taşmayı ölçmez.

| sRGB8 denetimi | MAE farkı %95 aralığı | Kırpma farkı %95 aralığı | En kötü kırpma farkı |
|---|---:|---:|---:|
| X | +0,00010610 … +0,00043149 | +0,00118416 … +0,00244634 | L2 +0,00016011 |
| Oyun rengi | +0,00066782 … +0,00105832 | −0,00119822 … +0,00048973 | L6 −0,00149691 |
| Yeniden eğitilmiş A1 | +0,00011337 … +0,00044004 | +0,00136136 … +0,00198618 | L1 +0,00111883 |
| Piksel ağı | +0,00010727 … +0,00043611 | +0,00118924 … +0,00246219 | L2 +0,00015625 |
| Donmuş A1 | +0,00694251 … +0,02673796 | +0,00545181 … +0,08885949 | L6 −0,00009259 |
| %25 komşu karışımı | +0,00037079 … +0,00110060 | −0,00295968 … −0,00079982 | L5 −0,00453511 |

Kırpmada renk eksi canlı F ortalaması −0,00049334. Aralık sıfırı kapsıyor ve −0,001'in altına uzanıyor. Sabit komşu karışımında ortalama fark −0,00177324. Yalnızca MAE kazanımına bakmak bu kaybı örterdi. Doku hatasında canlı F ile sabit komşu karışımı arasındaki eşli kazancın alt sınırı 0,00002859. Yalnız bir oyun ve tek küçük çözünürlük incelendi. Başka çözünürlük, oyun, fiziksel ekran veya insan tercihi için sonuç çıkarılmaz.

## Kayıt ve tekrar

[Sayısal kayıt](../evidence/hassasiyet.json.gz) bölüm adları yerine L0–L7 kullanır. `per_level` bütün ölçüleri, `rgb8_minus_live` canlı kıyası, `rgb8_minus_F_RGB8` ve `float_minus_F_float` eşit çevrimdışı kıyasları saklar. `rgb8_minus_float` aynı yöntemin geri açılmış sRGB8 eksi doğrusal sonucudur. Bu son tabloda artı işareti aktarımın hatayı büyüttüğünü gösterir. `min` en küçük, `max` en büyük eşli farktır. `worst` en küçük farkın, `highest` en büyük farkın bölümüdür.

G2 dizininden aşağıdaki komutlar kullanılır. İkinci komutun eski yerel çekimlerin aynısını `.work/blind/L0` ile `L7` arasında bulması gerekir. Bu dosyalar dağıtılmaz. Kayıt eksikse yeni bir çekimi eskisi gibi değerlendirmez. Var olan sonucu üzerine yazmaz.

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m unittest discover -s tests -p test_precision2.py
PYTHONDONTWRITEBYTECODE=1 nice -n 10 python3 precision2.py .work/hassasiyet-tekrar.json.gz
```

İlk testte modül henüz yoktu. Uygulama sonrası üç test geçti. Tam kod aralığı, uç değerler, bir kod toleransı, eşli örnekleme yönü ve eksik bölüm kontrol edildi.
