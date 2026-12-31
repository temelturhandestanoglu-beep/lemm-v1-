# LNR ağı ve kare sözleşmesi

## Ağ

A1'in girişi, aynı gerçek kareye ait tam aralıklı doğrusal Rec.709 RGB. Büyük dal her eksende dörtte bir çözünürlükte, çakışmayan 4×4 ortalamayı en yakın komşuyla geri taşır. Küçük ölçekli dal merkez ile dört doğrudan komşunun ortalaması arasındaki farkı kullanır. Merkez RGB ve iki dal birleştirilir. Sabit özellikleri izleyen öğrenilmiş üç adet 1×1 evrişim 9→12→12→3 kanaldır. İlk ikisi ReLU kullanır. Kenarda en yakın geçerli piksel uzatılır, bloklar sol üstten başlar. Aynı tahminci iki ölçeği birlikte öğrenir. Yalnız kalıntı tahmin edilir. Geniş ışık alanında alıcı alan küçüktür. A5'te geniş dalı çıkarmak hata artışına yol açtı.

A1'de 108+12, 144+12 ve 36+3 olmak üzere **315 etkin** uzamsal parametre vardır. Eğitimde bir de geçmiş logiti tanımlıdır. A1 kaybının bu parametreye yolu yoktur. A2 ve A4 ile birlikte eğitilir. İhracatta sigmoid uygulanmış hali saklanır. Dosyada her zaman 316 FP32 değer vardır. A1'de son değer okunarak bir etki oluşturmaz. İlk katmanların PyTorch rastgele başlangıcı, son matris için U(−0,04; 0,04), son bias sıfır, logit U(−1,2; −0,8). Önceden eğitilmiş ağ yok.

Kayıp kırpılmamış X+düzeltme ile hesaplanır. Birim [0,1]. e = X+düzeltme−T. Charbonnier ortalaması √(e²+10⁻⁶)−0,001. Ek mutlak hatalar L(e) için 0,25, e−L(e) için 0,20, 4×4 ortalama için 0,12, iki eksende birinci fark için 0,15. T'nin 3×3 yerel kanal aralığı 0,03'ü aşarsa yalnız bu aralığı aşan miktara 0,08. Açılan yüzey yaş 1–2 için 0,20 ek güncel hata. Geçerli aynı yüzeylerde e ile hareketle hizalanmış önceki e arasına 0,20. Hedefin gerçek değişimi böylece çıkarılır. Kesme, olay ve saydamlık dışlamaları [veri kaydında](veri.md). Devre dışı veya boş terim puan üretmez. `evidence/learning.json.gz` içinde her adımın katkısı, örnek sayısı (kanal dahil), gradyan normu ve sonraki öğrenme oranı vardır.

Örnekleme eşit olasılıklı sahne, başlangıç karesi ve dört piksel hizalı 32×32 ortak kırpma kullanır. A1 tek, zamansal eğitim üç kare. Veri artırma yok. Adam, kosinüs planı, son oran 0,00015, gradyan norm sınırı 1. Her denetimde sekiz geliştirme sahnesinin ilk dört karesi, HUD dahil doğrulama. Bu ağırlık seçimi için kullanılır. Ana karşılaştırma tüm kareler ve HUD dışıdır. `last.pt` atomik değişir ve ayrı son ve en iyi durum, Adam, zamanlayıcı, Python ve Torch rastgele durumları, veri özeti, adım ve seyri taşır. Dışarıdan checkpoint içe aktarılmaz. Yeni deneme yeni klasördedir.

## Geçmiş

A2 düz karışım, A3 aynı ağırlıklarla güven kapısı, A4 eğitimde kılavuz eksiltme ve aynı kapı. Bir önceki X, derinlik ve **düzeltme** saklanır. Önceki nihai görüntü yeniden ağa girmez. Ekran dışı, sıfırlama ve korunan HUD'da güven sıfır. Geçerli pikselde önceki düzeltme, önceki renk ve derinlik çift doğrusal örneklenir. Akış yoksa aynı koordinat alınır. A3 ve A4'te güven aşağıdaki çarpımdır.

* max(0, 1−10 max|X−önceki X|), kanallarda en büyük mutlak fark.
* Geçerli derinlik farkı 0,03 üzerindeyse 0, diğer durumlarda 1.
* Akış varsa 1, yoksa 0,5. max(0, 1−4|önceki pozlama / pozlama−1|).

Düzeltme = Δ + (hizalı geçmiş−Δ) × güven × ağırlık. HUD ≥ 0,5 olan korunmuş noktada düzeltme sıfır. Nihai RGB = clamp(X+düzeltme,0,1). Güven reddi yalnız eski katkıyı kaldırır. Nesne kimliği, gerçek görünürlük ve yaş yalnız ölçüm ve eğitim tarafındadır. İleri-geri akış, maliyetli optik akış ve öğrenilen güven yok. Tahmini hareket koşulu, gerçek vektörleri dörde bir örnekleyen, yarım piksele yuvarlayan, bazı kareleri geciktiren veya sıfırlayan sentetik stres girdisidir. Eski oyunlarda bulunmayan gerçek F5 akışı olarak kabul edilmez.

## Disk ve oturum

LNR-D1 adlı JSON uyarlayıcıda bir oturum ve ardışık gerçek kare kayıtları vardır. Eksiksiz bir yapısal örnek [sözleşme testinde](../tests/test_contract.py). Her kare aynı dizindeki tek NPZ'yi işaret eder. Öznitelikler aşağıdaki gibidir.

|Alan|Anlam|
|---|---|
|session, id, present, time_s, dt_s, scene, reset|Ayrı oturum, gerçek kaynak ve sunum sıra numarası, saniye, saniye cinsinden süre, sahne numarası, sıfırlama nedeni (yoksa boş)|
|allocation, rect, network, pitch|Ayrılmış [W,H], geçerli [sol,üst,w,h], iç [w,h], satır baytı. C-sıralı x[H,W,3]. Geçerli alan kopyalanır.|
|format, primaries, range, alpha|linear709 FP32, srgb8 uint8 veya srgb10 uint16, 709, full, none. sRGB ters eğrisi tam kod aralığında.|
|white_nits, pre_exposure, valid.exposure, exposure|80 cd/m², 1, etkinlik ve pozitif çarpan. Pozlama RGB'ye önceden uygulanmış. Güven dışında tekrar çarpılmaz. Eksikse çarpan 1.|
|valid.mv, motion_size, motion, scale, jitter_delta|mv[h,w,2], şimdiden öncekiye. current_to_previous, ham birimden aktif piksele iki katsayı ve önceki−güncel jitter kalıntısı (piksel). Sağ ve aşağı pozitif, sol üst piksel merkezi (0,0).|
|valid.depth, depth_size, depth_type|depth[h,w], [0,1] doğrusal, linear veya linear_reversed. Ters giriş 1−z olur. Kılavuz boyutu [w,h], aktif dikdörtgende merkezden en yakın örnek.|
|valid.hud, hud|İsteğe bağlı etkin [h,w] ikili koruma. Silah varsayılan olarak arayüz sayılmaz.|

PQ, scRGB, sınırlı aralık, yanlış metadata ve bilinmeyen biçimler reddedilir. Yalnız kod derinliği HDR seçmez. Hatalı üstveriyi düzeltmeye çalışmaz. 10 bit desteği giriş normalizasyonudur. Çıkış doğrusal FP32'dir. D1 ile denetlenen alanlar dönüştürülünce ayrı sunum kimliği ve nedenleri orijinal manifestte kalır. Basit NPZ modunda cut ve x zorunlu, zaman adımı 1/60 s, etkin ve ayrılmış alan aynı, kılavuzlar eş çözünürlüktedir.

C++ çekirdek normalleştirilmiş **LNR1** akışını kullanır. Küçük endian, her gerçek karede 48 bayt `<8I4f` ve ardından H×W×7 FP32 satır sıralı RGB, dx, dy, z, HUD. Başlık sırasıyla 0x31524e4c, W, H, kaynak id, sahne, bit maskesi (1 reset, 2 hareket, 4 derinlik, 8 HUD), 0, 0, saniye, pozlama çarpanı, 0, 0. Eksik kılavuzun sayısal alanı sıfır ve geçerlilik biti kapalıdır. Tekil W,H 1–4096, toplam ≤4096×2160 ve ayrıca Vulkan sınırı. Döşeme yok. Her çağrı bir oturumdur. Kaynak boşluğu, geriye gidiş, ≤0 ya da >250 ms zaman farkı, sahne, boyut veya kılavuz değişimi geçmişi sıfırlar. Özdeş yeniden sunum geçmiş ilerletmez. Çelişki, eksik dosya ve uyumsuz model hata koduyla biter. Kısmi çıktı kabul edilmez.

Çıktı sıra başına H×W×3 FP32 Y'dir. Ölçümde her karede sırasıyla Y, uzamsal Δ, hizalı geçmiş, üç kanalda aynı güven, son düzeltme yazılır. Kırpma öncesi X+son düzeltme, bileşim öncesi X+Δ olarak hesaplanabilir. Eşleşme timings.json sırası ve id ile yapılır. Özgün X .lnr akışında. Ölçüm kopyaları kapalı iken sonuç dışındaki tensörler diske çıkmaz.

**LNM1** 16 bayt `<4I` başlık (0x314d4e4c, 1, 316, gövde FNV-1a 32), ardından 1264 bayt küçük endian FP32. Sıra ilk matris ve bias, karışım matrisi ve bias, son matris ve bias, karışım katsayısı. Şekiller, OIHW, normalizasyon ve SHA-256 aynı adlı JSON'da. C++ sabit boyutu, sürümü, sonluluğu, sınırları ve iç özeti denetler. FNV kazara bozulma kontrolüdür. Dosya kimliğini Python yan dosya ve kilit ile denetler. Session::reload önce geçici model oluşturur. Hatalı yüklemede önceki oturum korunur.

CPU oturumunda önceki yedi kanallı girdi, geçmiş, karışım, çıktı ve Δ, ayrıca blok ortalamaları tutulur. Giriş tamponu dahil ≈104,75 bayt/piksel, kayıt +24. Hareket ve HUD dahil son girdi, özdeş tekrar kontrolü için saklanır. Session ömrü C++ kapsamına bağlıdır. `reserve`, `reset`, `process`, `reload`, `bytes` ve zaman alanları için [başlık](../runtime/session.h). Vulkan'da kendi üçlü kaynak halkası ve zaman damgaları vardır. [Bellek ve sıra kuralları](vulkan.md).
