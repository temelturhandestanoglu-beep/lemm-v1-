# Neverball'da aynı kare için bağımsız T

Bu deney yalnız örnekleme ve kenar görünümü için daha yoğun bir referans sağlar. Silver Optimized karşılaştırması bekliyor. T, bağımsız bir ışık çözümü, yeni malzeme kaynağı veya insan tercihi sağlamaz. T ve U tanı modunda oluşur ve oyun motoruna geri beslenmez.

## Kare zinciri

İzinli özel kopyanın `ball/game_client.c` yolunda interpolasyon sonrasında oluşan aynı sahne durumu, poz ve çizim zamanı tekrar kullanılır. Özgün oyun çizimi ve tanı arasına fizik adımı, yeni girdi veya sunum girmez. `st_play.c` içinde oyun çizimi bittikten hemen sonra ve arayüzden önce `nr_scene(t)` çağrılır. `G2_TARGET=1` yalnızca 24., 60. ve 160. oynanış karelerinde, G2 etkin ve hazırsa aşağıdaki ek işlemleri yapar.

|Kayıt|İşlev|
|---|---|
|X|Oyunun varsayılan çizim hedefinin G2 öncesi RGB görüntüsü|
|D|Aynı sahnenin ayrı 1× OpenGL framebuffer üzerinde yeniden çizimi|
|T, U|Aynı anın her boyutta iki kat genişlik ve yükseklikte bağımsız iki çizimi|
|B|Tanı sonrası, G2 öncesi varsayılan hedefin değişmediğinin kontrolü|
|Y|G2'nin gerçekten ürettiği, arayüz öncesi görüntü|
|Z, P|Arayüz sonrası ve özel sanal ekran üzerinden okunan sunum|

Tanı rengi RGBA8, derinlik ve şablon DEPTH24_STENCIL8 kullanır. Görüş oranı değişmez. OpenGL durumu geri yüklenir. Tanı eşzamanlı yeniden çizim ve okuma eklediği için süreleri performans karşılaştırmasına katılmaz. Tanıda beklenmeyen hata, o ölçümün kabulünü engeller. Normal anahtarlama ve çalıştırma yolunda ek görüntü okuması yoktur.

## Denetim ve yeniden üretme

Önce [bölüm kaydını](aa-on-kayit.md) okuyun. Özel, bağlantısı eklenmiş Neverball derlemesi ile test verisi hazır olmalıdır. Yeni bir dizin ve `.work` altındaki kendi derlemenizin gerçek yolunu kullanın.

```python
from pathlib import Path
import game_target as ref
from game_deps import WORK

binary = WORK / "live" / "neverball"
model = Path("models/pilot.g2")
ref.acquire(WORK / "target-yeni", binary, model, ref.LEVELS)
dev = ref.report(WORK / "target-yeni", Path("models"))
ref.acquire(WORK / "egitim-yeni", binary, model, ref.TRAIN)
x, t = ref.pairs(WORK / "egitim-yeni" / "L0")
```

Her düzey ayrı HOME ve temiz istemciyle açılır. Yerel SDK ve temel veri kökleri için `sdk_root` ve `data` belirtilebilir. `acquire` çağrısı aynı ada yazmaz. Düzey klasörlerinde oyun kaydı ve piksel dosyaları bulunduğu için bunlar yalnız yerelde kalır. Yeniden örnekleme sırasında oyun gerçek duvar saatine bağlıdır. Yeniden çalıştırmada başka fizik adımları görülebilir. Aynı koşuda üç farklı gerçek kare ve üç farklı benzetim adımı aranır. Girişlerin ve hedeflerin eşleşmesi **aynı çizim anı** içinden kanıtlanır.

`assess` kare kimliklerini `frames.csv` ile eşler, boyutları denetler ve dosyaların SHA-256 özetlerini kaydeder. `pairs` X ile D, X ile B, T ile U ve Z ile P arasında tam RGB eşitliği ister. Alfa görüntü ölçüsüne girmez. OpenGL'nin alttan başlayan satırları üstten alta çevrilir. RGB8 giriş sRGB olarak yorumlanıp doğrusal uzaya açılır. T için dört örneğin kanal başına aritmetik ortalaması alınır. Giriş ve hedef [3,180,320,3] FP32 çıkar. 1× ile 2× aynı görüşü paylaşır. Mipmap seçimi ve doku türevleri örnekleme hızına göre değişebildiği için bu deney yalnızca geometrik örnek sayısının etkisini bütünüyle ayıramaz.

## Hatalar ve ölçümler

- target01 ilk 1× yeniden çiziminde kare 45'te 1.486 RGB bileşeni farklıydı. En büyük sapma 34 koddu. 81 ve 181'de de eşleşme bozuldu. T ve U ile X ve B kendi aralarında birebir eşleşti. Bu koşu kullanılmadı.
- target02 ve hata ayrımı için Mesa tanısı açılan target03, `glFramebufferParameteriMESA` çağrısında GL 1282 döndürdü. Masaüstü uyumluluk bağlamında bu giriş noktası desteklenmiyordu.
- target04, `GL_MESA_framebuffer_flip_y` bulunan bağlamda aynı hedef için çekirdek `glFramebufferParameteri` ile yönü eşledi. 62. karede tüm RGB farkları sıfır oldu. Bu kontrol hata eşiğini değiştirmedi. Farklı uygulamalarda aynılık yeniden aranmalıdır.
- [target05](../evidence/target05.json) sekiz bölümden 24 karede dört eşitliği doğruladı. 320×180 ve 640×360 eşleri Mesa llvmpipe üstündedir. Sadece pilot canlıydı. `live` gerçek Y, diğer modeller aynı X üzerinde çevrimdışı çalıştı. Her düzeyde üç kare, sonra sekiz düzey eşit ağırlıkla ortalandı. Buradaki güven aralığı aynı oyun içindeki bölüm örneklemesini anlatır.

|Yöntem|Genel RGB MAE|Kenar|Düşük kontrast|
|---|---:|---:|---:|
|X|0,004520|0,021206|0,001206|
|Canlı pilot|0,027484|0,043820|0,024585|
|A1|0,032442|0,056817|0,027731|
|Renk kontrolü|0,053748|0,083179|0,048274|
|A1 yeni eğitim|0,028675|0,053055|0,023811|
|Tek piksel ağı|0,036577|0,058927|0,035426|
|G2-S8|0,030369|0,053510|0,025370|
|G2-S16|0,029027|0,048896|0,024903|
|G2-S32|0,026507|0,051172|0,021423|
|%25 dört komşu ortalaması|0,005246|0,024534|0,001354|

Kenar, X'te 3×3 parlaklık aralığı en az 0,10 olan piksellerdir. Diğer pikseller düşük kontrast grubudur. Düşük kontrastlı alanların zaten T'ye çok yaklaşması, genel renk ve aydınlık müdahalesinin bu hedefte zararlı olabildiğini gösterdi. Hamdan canlı pilot hatası çıkarıldığında bölüm bazlı %95 aralık [−0,031316, −0,013580] oldu. Bu hedefte pilot elendi.

## Basit öngörü deneyi

`python predictor.py .work/target-yeni` her geliştirme düzeyini sırayla dışarıda bırakıp kalan yedideki katsayıların medyanıyla tanı yapar. [Sonuçlar](../evidence/target05-loo.json) geliştirme amaçlıdır. Merkezden 0,08'den daha parlak dört komşunun sayısı ve aynı eşikle daha koyu komşuların sayısı ayrı hesaplanır. İki sayının büyüğü n olsun. n sıfırsa X korunur. n=1, 2, 3+ için komşu ortalamasına giden düzeltme katsayısı, her grupta mutlak doğrusal parlaklık hatasını en aza indiren ağırlıklı medyan ile bulunur. Grupta tek yönde ayrışan komşu sayısı arttıkça örnekleme farkının büyük olması daha olası çıktı. T ile X arasındaki en yüksek kanal farkı 0,01'i geçen örnekler sırasıyla %30,8, %73,1 ve %84,7 oldu.

Bu koşullu dönüşüm sekiz düzeyin altısında daha düşük RGB hatası verdi. Ortalama fark 0,0001023 oldu. 2027 tohumu ve 4.000 bölüm örneklemesiyle %95 aralık [0,0000060, 0,0002658] bulundu. Alt sınır 0,0001'i geçmedi. Bu bulgu geliştirme hipotezidir. Kör oyun sınavı açılmadı.
