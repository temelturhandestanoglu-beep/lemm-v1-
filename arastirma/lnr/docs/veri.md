# Üretilen sahneler ve eşleştirme

`data/scenes.py` içindeki `ortho-1` işleyicisi tüm şekilleri, malzemeleri ve ışığı NumPy ile üretir. Harici resim, oyun kaydı veya ağırlık gerektirmez. Bunlar yalnızca kontrollü sentetik deneylerdir. Ekran koordinatlarının başlangıcı sol üst pikselin merkezi, x sağa, y aşağıdır. Piksel merkezi örneklenir. Jitter, otomatik pozlama, farklı gamma, yeniden ölçekleme ve hedefe özgü gürültü yoktur. X ve T aynı karede tek geometri değerlendirmesinden çıkar. İkisi de lineer Rec.709 RGB, tam aralık, [0,1] kırpma ve aynı olay çarpanını kullanır.

## Önceden ayrılan kaynaklar

|Küme|Katmanlı aile|Ortografik 3B aile|Tam dizi sayısı|
|---|---|---|---|
|train|loom, cedar|slate, canopy|16|
|dev|braid|quarry|8|
|exam|lacquer|trellis|8|

Tam deneyde 64×64 ve 20 kare alınır. Pilot her eğitim ve geliştirme ailesinin ilk çeşidini 48×48 ve 12 kareyle işler. Pilot aynı bölümün alt deneyidir. Bağımsız tekrar sayılmaz. Aile sırası tablodaki kümeler içinde katmanlı ve 3B dönüşümlüdür. Tohum 47500 + 10 × sıfır tabanlı aile sırası + çeşit numarasıdır. Her aile ayrı bir desen denklemi kullanır. Varlık rengi, fazı ve kamera yolu tohum veya aile/çeşit çifti ile sabittir. Aynı malzemenin tüm çeşitleri ve eş görüntüleri aynı kümededir. Artırma yapılmaz. Çeşitler ortak olay senaryoları ve temel geometri içerir. Sekiz diziyi sekiz bağımsız aile kabul etmek hatalıdır.

- 0 — Düz karanlık yüzey, kırmızı nesne, kısa duruş sonrası yavaş hareket, pozlama sıçraması.
- 1 — Siyaha yakın yüzeyde açık siluet, alt piksel salınımı, flaş.
- 2 — Açık yüzeyde koyu siluet, hızlı kaydırma, duruş, dönüş ve sıcak ışık patlaması. Sabit üç örnekli katman içi bulanıklıklar alan derinliği ve hareket bulanıklığını yaklaşık temsil eder.
- 3 — Mavi nesne, kırmızı hasar etkisi, yarı saydam duman, açılır panel ve ortada kamera kesmesi.

Doku desenleri dokuma, damarlı taş, ahşap, yaprak, saç, karo, cilalı kakma ve ince kafesi temsil eder. 3B yolda her ortografik ışının duvar ve küreyle kesişimi, kamera eksenindeki derinliği ve küre normali hesaplanır. X'te daha az malzeme ayrıntısı, tek sert gölge örneği ve yarı güçlü parlama vardır. T'de dokunun tam genliği, dokuz gölge örneği, pürüzlülüğe bağlı parlama ve sıcak dolaylı ışık yaklaşımı kullanılır. Düşük pürüzlülüklü parlak yüzeyler ıslak ve metalik tepkilerin yaklaşık örnekleridir. Bu bir fiziksel ışık taşınımı çözümü değildir. T'den Silver benzerliği, fotogerçekçilik ya da oyun kalitesi çıkmaz.

Hareketli katman diyagonal olarak ekran sınırını geçer. Duvar ve ikinci nesne üzerinde gölge ya da yansıma oluşturmaz. Böylece nesnesiz eşte arka planın ışığı değişmez. Öndeki silah temsili sahne nesnesidir. Nişangâh, ince altyazı deseni, harita ve panelin kapladığı tüm pikseller, yarı saydam kısımlar dahil, T'de X'ten aynen korunur.

## NPZ sözleşmesi

Tüm diziler float32, ilk eksen zamandır. Görüntüler FHWC, tek kanallı alanlar FHW biçimindedir. Dosyalar değerlendiriciye aittir. Çalışma motoruna yalnızca seçili girdi kanalları aktarılır.

|Alan|Anlam|
|---|---|
|x, bx|Görüntü ve nesnesiz eşi, ayrı oynatılır|
|mv, bmv|Geçerli pikselden önceki kareye tam boyutta (dx,dy) piksel hareketi|
|depth, bdepth|Doğrusal göreli derinlik, küçük değer yakın|
|hud, cut|Arayüz alanı ve dizi başı dahil kesme bayrağı (F)|
|t, bt|Yalnız eğitim veya ölçüm için temiz eşler|
|ident, material, light|Arayüz öncesi yüzey kimliği (1 duvar, 2 küre, 3 silah, 4 hareketli nesne), malzeme kimliği, doğrudan ışık katsayısı|
|obj, skin, dark|Hareketli nesne, ten rengi örneği, T eşinde tepe kanalı 0,04 altında kalan görünür arka plan|
|age, old|Sabit ekran pikselinde açılma yaşı ve kapanmadan hemen önceki nesne rengi. İlk görünür kare 1, kesme, kapatma ve arayüz 0. Renk yalnız yaş pozitifken anlamlı|
|flash, event|Tek olay karesi, olay ve normale dönüş (F)|
|valid|Zamansal eğitim için güvenilir eşleşme. Dört çift doğrusal komşunun tamamı aynı yüzeyde olmalı. Sınırlar, arayüz, ilk açılma, olay, olay sonrası geçiş ve saydam duman dizisi dışarıda|
|camera|Dünya örnekleme ofseti (F,2)|

Her kümenin `manifest.json` dosyası tarif, kaynak, izin, dosya SHA-256 ve X–T ortalama mutlak farkını tutar. `verify` küme tarifleri, özetler ve kimlik çakışmalarını kontrol eder. Üretimde şekiller, sonlu değerler, aralık, açılma yaşı, nesne dışında bire bir eşlik ve nesneli/nesnesiz farkların kaydırılmamış iç çarpımının dört bir piksellik kaymadan büyük olması denetlenir. Son kontrol ortak kaymaları veya tüm olası renk bozukluklarını tek başına teşhis etmez.

## İlk hata kaydı

`scene-visibility-01` koşusunda `python -m unittest discover -s tests -p test_data.py` içindeki `test_visibility_and_registration` kırmızı döndü. `slate-2` için son sağlam kare 8, ilk ayrışma 9 (sıfır tabanlı) idi. Kamera dönüşü sırasında ekran koordinatında yeniden açılan 302 örnek, hareketle hizalı yüzey kontrolünü geçtiği için ilk taslakta `valid` alanına girdi. İlk yaşı ayrıca dışladık. Aynı test ve iki ek veri testi geçti. `scene-generation-02` kontrolünde tüm eğitim ve geliştirme sahneleri işlendi. Ortalama X–T mutlak RGB farkı küçük kümede 0,024614 / 0,024404, tam kümede 0,036888 / 0,033363 bulundu. Bu kontroller kilitli sınavı oluşturmaz.
