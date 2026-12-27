# PRISM37 · Kapalı sınav için girdi üreticisi

[Ön kayıt](PRISM37-PLAN.md) · [Üretici](prism37.py) · [Küçük yapay sınamalar](test_prism37.py)

**Bu aşamada gerçek piksel, maske, adres veya kapsam bilgisi üretilmedi.** Sonuç, aday veya yöntem seçimi yok. Üretici hiçbir yöntem, ağ, eski görüntü veya puan dosyası okumaz. Python içe aktarımı dizileri oluşturmaz. `plan()` yalnız tarif kimliklerini ve hesap bütçesini verir. `scene(fps)` yalnız C++20 kaynak metnini döndürür.

## Tasarım

Amaç ince renk çizgisindeki kazanımın yön, kanal, açılış yuvası ve alt piksel fazı değişince korunup korunmadığını sınamak. Güç 3,00. Aynı olay ve örtücüsüz eş, iki vekil ağda ayrı ayrı işlenecek. Ön kayıttaki üç yöntemle toplam 3.648 kare ve 3.840 ağ çağrısı planlanır. Kare hızları fiziksel örnekleme takvimidir. İşlem süresini göstermez.

- 368×208 piksel. Her hızda sekiz durumun sırası `normal, mirror` × `rgb, bgr` × `exact, spill`. En hızlı değişen alan rehberdir. Birbirinin aynası, renk dönüşümü veya farklı zamandaki örneği olan kareler bağımsız oyun sahneleri sayılmaz.
- Yerel kare indisi i sıfırdan başlar. Fiziksel zaman 1/60 saniyelik q birimleriyle ölçülür. 30 Hz için q = 2i ve 13 kare, 60 Hz için q = i ve 25 kare vardır. İki dizi de 400 ms sürer. Kamera ötelemesi `min(q,6) − kırp(q−10,0,4)` pikseldir. Ekran sütunu dünya x eksi kamera ötelemesinin 368’e göre kalanı, aynalı durumda bunun 367’den farkıdır.
- Üst ve alt sekizer satır dışındaki dört şeritte sırayla ⅛ sabit, ⅝ sabit, ⅛ değişken, ⅝ değişken düzeni kullanılır. Değişken şeritlerde 6 ≤ q < 10 iken renk kazancı ¾ olur. Aynı işlem örtücüler ve temiz görüntü için de geçerlidir. BGR her renkte kırmızı ile maviyi değiştirir.
- Dünya sütunları 32 piksellik saç ve bitki bloklarıyla dönüşümlü kaplanır. Zemin her 64 pikselde koyu ve açık arasında değişir. Çizgiler [PATHS](prism37.py) listesindeki kırık çizgilerin uçları yuvarlatılmış parçalardan oluşur. Noktalar tam piksel, yarıçaplar sekizde bir piksel cinsindendir. Genişlikler ¾ ve 1¼ pikseldir. Aynı alt örnekte son çizgi kazanır. Koyu ve açık zeminin ayrı mürekkepleri ile iki örtücünün RGB kodları aynı dosyadaki `PALETTE` tablosuyla sabittir.
- Alt örnekler her eksende ⅛, ⅜, ⅝, ⅞ konumlarındadır. Yakın tarak ve uzaktaki yaprak demeti [planın](PRISM37-PLAN.md) ayrı öteleme ve paralaks kurallarını izler. Kesişimde tarak önce gelir. Zemin ve görünür iki katmanın renkleri 16 alt örnek üzerinden toplanır. Kanal toplamı S için `(g·S+32)//64`, g = 4 veya 3 uygulanır. Yalnız bir yuvarlama vardır. Alfa 255’tir.
- Derinlik ve hareket en çok görünür alt örneğe sahip yüzeyden gelir. Eşitlikte yakın olan kazanır. Derinlikler tarakta ¼, yaprakta ½, zeminde ⅞. Geri vektör, önceki örnekteki konum eksi şu andaki konumdur. Ayna yatay hareketi ters çevirir. İlk kare ve q > 14 için hareket sıfırdır. `spill` yalnız olay dizisinde, önceki karede aynı dünya adresinde baskın yüzey bir örtücüyse ve şimdi bütün alt örnekler açıksa o örtücünün hızını kullanır. Temiz eşin doğru zemin hareketi korunur.

## Dondurma sonrası arayüz

`planes(fps, case, t, event=True)` yerel kare t için ekran sırasıyla RGBA8, küçük uçlu RG16F ve R32F verir. `event=False` iki örtücüyü de kaldırır. C++ tarafında aynı sırada `set37(k)` ile durum seçilir ve `paintLab` üç satır dolgulu düzleme yazar. Hızlar ayrı uzunluklarla derlenir. Her iki hızın ortak zamanlarında renk ve derinlik eşleşmelidir. Hızlar arasında vektörler farklı zaman aralıklarına bakar.

- `coordinates(fps, case)` satırları dünya y sonra x sırasındadır. Her satır küçük uçlu üç int32 değerden oluşur. Değerler dünya x, dünya y ve ilk açık yerel karedir. Örtülme için tek alt örnek yeterlidir. Son örtülmeden sonra 5×5 çevre dizi bitene kadar açık kalmalı ve en az altı yaş bulunmalıdır. `screen_x` tamsayı dizilerini birlikte genişletebilir.
- `line_masks()` dünya düzeninde H×W mantıksal diziler verir. `line` en az bir mürekkep örneği olan pikselleri, `background` etkin şeritlerde çizgisiz zemini seçer. `hair` ile `plant` yalnız çizgileri böler. `dark` ve `light` alttaki zemin türünü, `phase1` ve `phase5` fazı, `fixed` ve `pulse` pozlama düzenini gösterir.
- `groups` bu sınıfları izlenen merkezlerde verir. Ek olarak ilk açık karenin çift veya tek oluşunu, son örtüde herhangi bir yakın örnek bulunmasını ya da yalnız uzak örtücü görünmesini ve `would_edit` ile rehber müdahalesine uygunluğu ayırır. Önceki baskın yüzey zeminken bir örtücü de kısmen görünebilir. Bu nedenle son örtü ve müdahale sınıfları farklıdır.
- `detail_pairs` x veya y ekseninde aynı açılışlı merkezleri eşler. `all` sağa veya aşağıya yöneliktir. `line` ilk indisi çizgi, ikinci indisi çizgisiz zemin olacak biçimde yönlendirilmiştir. Bu uçlar aynı şerit ve zemin türünde kalır. `dark` iki ucu da çizgisiz koyu zemin olan çiftleri verir. Boş sınıfın hatası sıfıra eşitlenmez.
- `check_masks` ancak dondurmadan sonra çağrılır. Dış pay, iki sessiz bant, merkez kapsamı, son örtülme, çevrenin açık kalması, sınıf ayrımları ve rehber değişiminin tam desteğini denetler. Maskeler değerlendirme içindir. Adaya verilmez. Temiz girdi fiziksel çizginin konumu ve renk yönünü tanımlar. Gösterim izinde ise her yöntem kendi temiz çıktısıyla karşılaştırılır.

## Şimdi izin verilen test

```bash
source /workspace/scratch/env.sh
taskset -c 0 nice -n 10 python3 -B -m unittest -v test_prism37
```

Sekiz test uydurma mikro dizilerle işaret, sıra, yuvarlama, hareket, adres ve kenar kurallarını denetler. C++20 denetimi iki kaynağı yalnız sözdizimi için derleyiciye verir. Gerçek sahnenin Python ve C++ bayt eşliği, merkez sayısı, yaş kapsamı ve bütün sayısal sonuçlar gelecekteki kilitli çalışmaya aittir.
