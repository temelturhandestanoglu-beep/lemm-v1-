# Renkli parlama ve ince saç telleri · Bağımsız CPU sahnesi

**Bu kayıt yalnız deney girdilerini sabitler.** [Üreteç](glint_scene.py) ve [testler](test_glint_scene.py) hiçbir aday veya görüntü modelini çalıştırmıyor. Girdi görüntülerini, gerçek ve bozulmuş rehberleri, ölçüm maskelerini ve geometriyi birlikte doğrulayan SHA-256 özeti `b08edf2421673e17fb8e8c8a96b0607af8335a9ddcb9d554bdbf8762732d38fe`. Üretecin dosya özeti `2ce2d6d099e0ddd50094ba289be71f47e9b0fa720dba34950ba6380645dd8ea9`.

## Sahne

Koyu, ince desenli bir duvara önce kehribar, ardından mavi ağırlıklı bir ışık vuruyor. Işık soldan sağa yürüyen koyu siluetin arkasında, ters yönde ilerliyor. Baş, yüz profili, boyun, omuzlar ve arkaya uzanan yedi incelen saç tutamı aynı gövdeyle birlikte hareket ediyor. Her pikselde 6 × 6 alt örnekle kaplı alan ve karakterin renk katkısı hesaplanıyor. Işık duvar üzerinde piksel merkezinde örnekleniyor. Sadece örtülmeyen pay kameraya ulaşıyor. Görüntü filtresi uygulanmıyor.

30 × 20 ve 45 × 30 piksel aynı dünya alanını gösteriyor. Hızlar 40 ve 64 kaynak kare/sn. Başlangıçta dört boş kare var. Sonraki 7/8 saniyede kamera baştan itibaren yavaşlıyor, yarım saniyede tamamen duruyor. Karakter 5/8 saniyede duruyor. Parlama da bu anda sönüyor. Son çeyrek saniyede kamera, karakter ve duvar sabit. Kamera durduktan sonra karakterin hâlâ hareket ettiği bölüm ayrı tutuluyor.

İki boyut, iki hız, iki hareket rehberi, `wide` ve `fine` vekil adları ile iki başlangıç fazı 32 koşul veriyor. Bunlar dört farklı geometrik dizinin sınama birleşimleri. Her kayıt türü 1.584 kare ve 1.544.400 piksel içeriyor. İki eş birlikte 3.088.800, dört kayıt birlikte 6.177.600 piksel tutuyor. Bu sayılar ısınmayı da kapsıyor.

## Dört kayıt ve eşleme

| Anahtar | Karakter | Işık | Girdi |
| --- | --- | --- | --- |
| `event` | Var | Var | Parlama önünde hareket eden karakter |
| `light` | Yok | Var | Aynı parlamanın önünde engel yok |
| `character` | Var | Yok | Aynı karakter karanlık duvarın önünde |
| `blank` | Yok | Yok | Yalnız kamera ve duvar |

Duvar rengi B, ışık katkısı L, karakterin örneklenen alan payı α, alanla ağırlıklandırılmış rengi C olsun. Olay girdisi **C + (1−α)(B+L)**. Tam açık merkezde `event` ile `light` eşit. Işık yokken `event` ile `character` eşit. İki karakterli kayıt arasındaki fark (1−α)L. Tüm bu eşitlikler yalnız ham girdiler için geçerli.

[Veil](veil.py) ile aynı beş dönüşlü arayüz, varsayılan olarak olayla **aynı ışığı taşıyan karaktersiz eşi** verir. Böylece açık bir merkezdeki doğru ışık değişimi karakter izi olarak sayılmaz. `pair="dark"` karakteri ışık yokken boş duvarla eşler. `pair="empty"` olay ile tamamen boş duvarı karşılaştırır. Son eşte doğrudan ışık farkı da vardır. Dört kaydı birlikte kullanırken `layers` tek çağrıda yeterlidir.

```python
import glint_scene as g

event, light, event_mv, light_mv, zones = g.draw(30, 20, 40)
images, guides, zones, details = g.layers(45, 30, 64)
```

Görüntüler kare × yükseklik × genişlik × 3 biçiminde, 0–1 aralığında ve salt okunur. Her kayıt için `guides[kayıt][rehber]` aynı zaman ve uzay eksenlerinde iki bileşenli piksel vektörü veriyor. `details` içindeki alan payları, ışık, kamera ve karakter konumları yalnız denetim içindir. Aday girdisi yapılmamalı.

## Hareket rehberleri

- `dominant` güncel merkezden önceki kareye gider. Alanın en az yarısını karakter kaplıyorsa karakterin, aksi halde duvarın hareketi kullanılır. Duvar için yer değiştirme kamera konum farkı, karakter için bu farktan karakter konum farkının çıkarılmasıdır. Her ikisi çözünürlük katsayısıyla ölçeklenir. Işık hareketi yüzey hareketine eklenmez. Tek vektör yarı örtülü bir pikselin iki yüzeyini eksiksiz izleyemez.
- `broken` aynı ekran konumunda bir kare eski vektörü yarım piksele yuvarlar. Kısmen örtülü piksellerde, yüzey sınırlarında ve seçili 4 × 3 karolarda vektör sıfırlanır. **30 × 20 ve 64 kare/sn koşulunda karaktersiz iki kaydın bozuk vektörleri tamamen sıfırdır.** Bu boyut ve hızda duvarın en büyük hareket bileşeni 0,221484375 piksel. Yarım piksele yuvarlama tek başına bu hareketi siler.

Karakterli iki kayıt aynı rehberleri kullanır. Karaktersiz iki kayıt da kendi aralarında aynıdır. En büyük vektör bileşeni 2,204 pikselin altında. Dıştaki beş piksel ölçüm dışıdır. 5 × 5 pencerelerde merkez iç alandan iki piksel daha içeride olmalıdır.

## Sabit maskeler

Her maske kare × yükseklik × genişlik biçimindedir. Sayılar tüm 32 koşul için aynı geometrinin ilgili tekrarları dahil hesaplandı. Örtüşen satırlar toplanmamalı.

| Maske | Gözlem | Kapsam |
| --- | ---: | --- |
| `all` | 655.200 | Isınma ve beş piksellik kenar çıkarıldıktan sonra kalan iç alan |
| `motion` | 374.400 | Kamera hareketli |
| `brake` | 93.600 | Hareketin son 1/8 saniyesi |
| `halt` | 14.400 | Kamera yer değiştirmesinin ilk kez sıfır olduğu kare |
| `camera_stop` | 280.800 | Kameranın durduğu bölümün tamamı |
| `settling` | 93.600 | Kamera dururken karakter hareketli |
| `final` | 187.200 | Bütün sahnenin durduğu son çeyrek saniye |
| `last` | 14.400 | Son kare |
| `clear` | 473.408 | Karakterin hiç kaplamadığı güncel merkez |
| `covered` | 181.792 | En az bir alt örneği kapalı merkez |
| `partial` | 92.392 | Hem açık hem kapalı alt örnek var |
| `strands` | 62.288 | En az bir alt örnekte gövde dışına uzanan saç var |
| `glow` | 99.824 | Duvara gelen parlama en az bir kanalda bir kodu aşıyor |
| `overlap` | 27.920 | Parlamayla karakter aynı pikselde |
| `glint_edge` | 18.008 | Parlamalı, kısmen örtülü piksel |
| `obscured` | 9.912 | Parlama tamamen örtülüyor |
| `glint_hair` | 12.800 | Aynı pikselde saç ve bir kodu aşan iletilmiş ışık var |
| `final_wall` | 116.688 | Son duruşta açık duvar |
| `final_character` | 70.512 | Son duruşta kısmen veya tamamen kapalı merkez |
| `reveal` | 12.256 | Önceki karede karakterle örtülmüş, şimdi tam açık |
| `open0`, `open1`, `open2` | Her birinde 9.528 | Kesintisiz üç açık karenin ilk, ikinci ve üçüncüsü |
| `lit_open0`, `lit_open1`, `lit_open2` | Her birinde 3.656 | İlk açılışta parlama olan üçlü |

Üçlüler aynı **ekran koordinatını** izler. İlk karede açılan nokta iki kare daha açık kalmalı. İlk açılıştaki 2.728 örnek bu koşulu sağlamadığından yalnız `reveal` içinde kalıyor. Parlamalı üçlüler ilk karede belirlenir. İkinci ve üçüncü karelerde ışık sönse bile noktalar korunur. Kod eşiği, 0–1 RGB ölçeğinde 1/255’tir ve yalnız ışık maskesini tanımlar.

## Denetim

`odak` dizininde aşağıdaki komutlar yeterli.

```sh
python3 -B glint_scene.py
python3 -B test_glint_scene.py
```

İlk komut içeriği yeniden hesaplar ve sabit özetle uyuşmazsa durur. Sayısal diziler küçük uçlu 64 bit kayan noktalı değerler, maskeler tek bayt ve boyut parametreleri küçük uçlu 32 bit tamsayı olarak özetlenir. Testler başta tüm kayıtların eşitliğini, renk ve alan bileşimini, vektörlerin yönünü, kötü rehberin oluşumunu, kenar paylarını, kesintisiz açılmaları ve son duruşu bağımsız olarak doğrular. Bu sentetik sahne tek başına görüntü kalitesi veya donanım performansı sonucu vermez.
