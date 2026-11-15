# 1.6.3: ANR sunum ölçümü ve F5 hata ayrımı

## İstenen sonuç

Mustafa'nın 1.6.2 oyun kaydında XeMFG son 293 kaynak sunumda ara kare sunmamış;
ANR için kullanıcı hâlâ yalnız base FPS gördüğünü bildiriyor. Oyun FPS ile SDK'nin
bildirdiği sunum hızını ayrı ve doğru göstermek, kalan gerçek üretim kaybını
tetikleyen F5 verisini ölçmek gerekir. Bir sayaç düzeltmesi fiziksel FPS artışı
diye sunulmayacak.

## Kanıtlanan kusur

Paketin `sl.dlss_g.dll` (2.14.16-rc2) GetState yolu son Present grubunun adedini
okuyor. 1.6.2 `PresentedRate` bu alanı 200 ms'de bir okuyup sorgular arasında
birikmiş toplam gibi bölüyor. NVIDIA DLSS-G rehberi her Present sonrası sorgu
yolunu da tanımlıyor. Her başarılı, sahipliği doğrulanmış Present sonrası tek
GetState çağrısı iki sözleşme yorumunda da çalışır: son grup veya son sorgudan
beri oluşan grup. UI ve iz kaydı aynı gözlemi okuyacak.

## Gereksinimler

- Başarılı sahip Present'lerinin SDK adetleri tek tek toplanır; 200 ms yalnız
  yayın penceresidir. FPS = gözlenen adet toplamı / aynı pencerenin süresi.
- İstenen FG çarpanı veya `DLSSG.MultiFrameCount` gerçek sunum sayısı sayılmaz.
- İlk örnek, duraklama, kaynak/sağlayıcı değişimi, başarısız Present, API/status
  hatası, sıfır/uygunsuz adet, geriye giden saat ve 500 ms'den eski örnekler
  bilinen FPS üretmez. Başarısız API sorguları 200 ms aralıkla yeniden denenir.
- SDK sorgusu render sahibinde kalır. UI, trace ve log ikinci GetState çağırmaz.
- Oyun FPS ve ANR SDK sunum FPS ayrı görünür satırlardır; bilinmeyen değer açıkça
  belirtilir. SDK hızı fiziksel monitör scanout ölçümü diye adlandırılmaz.
- Tek gerçek gözlemden sınırlı sıklıkta API sonucu, status, son grup adedi,
  pencere adedi/süresi, ölçüm nedeni ve FPS loglanır.
- F5 mevcut invalid toplamı korunarak hedef motion, raw motion, confidence ve
  trust mask nedenleri ayrı sayılır. Alt sayaçlar örtüşebilir; toplam invalid
  piksellerin birleşimidir. Geçerli motion ve tüm mevcut reset/güven eşikleri
  değişmeden kalır; gerçek producer kusuru ayrıca yeniden üretilirse dar fix
  bu belgeye kanıtıyla eklenir.
- Yanıltıcı `generatedFrames` log adı `multiFrameCountParameter` olur.
- Ürün sürümü tek kaynaktan 1.6.3 olur; x86/x64 taşıma ve ANR B18 dosyaları
  aynı kalır. Kaynak, derleme ve paket SHA-256 kimlikleri birlikte doğrulanır.
- CPU replay, shader derleme ve yazılım GPU testleri gerçek RX 9070 XT oyun
  performansı olarak sunulmaz. Kalıcı FPS düzeldi iddiası fiziksel ölçüm ister.

## Yeniden üretilen F5 producer kusuru

Exact `SmoothRegion` hareketli komşuların ağırlık toplamını payda seçerken tüm
komşuların vektör toplamını payda üstünde bırakıyor. 0.05 piksel eşiğinin hemen
altındaki vektörler, çok küçük ağırlıklı hareketli komşularla birleşince sonlu
RGBA16F girdilerden 54.688 piksel RGBA16F çıktı oluşabiliyor. Gerçek `CameraFuse`
ve `Smooth` son yazmasıyla CPU replay bunu doğruladı; 18 örneğin 6'sı başarısız.
Canlı oyunda bu kesin piksel deseni kaydedilmedi; bu yeniden üretilmiş producer
kusurudur, tek canlı kök olduğu iddiası değildir.

Düzeltme: coherent-moving dalında `movingSum / movingWeight`, normal dalda
`sum / total`. Eşikler ve photometric/depth korumaları değişmez. Ağırlıklı
ortalama kullanılan vektörlerin sınırını aşmamalı; normal/static/karşıt yön/
hole-fill, eşik komşuları ve 1024 deterministik konveks sınır kontrolü gerekir.

Runtime `F5LowShaderBytecode.h` içindeki gömülü SM5.0 dizisini kullanır. Kaynak
testi tek başına teslim kanıtı değildir. Microsoft D3DCompile ile `Smooth/cs_5_0/O3`
yeniden üretilir; dört kaynak include'u ve compiler/bytecode SHA'ları kaydedilir.
Cross-build aynı shader'ı yeniden derleyip gömülü diziyle karşılaştırır, linkten
sonra aynı baytların DLL'de bulunduğunu doğrular. Paket kapısı bu kanıtı zorunlu
tutar. Diğer gömülü shader dizileri korunur. SM6/SPIR-V testi ayrı yazılım
Vulkan matematik kanıtıdır; fiziksel Windows veya GPU kanıtı sayılmaz.

## Dayanak

Tam geri yüklenen 1.6.2 kaynak ağacı: `04b4ca23615be466842e9daa658c1f4ec2343561`.
Tarihsel kaynak revision: `20e9b2814b85f09ac7ac3ee329950aef7f94acc7`.
Yerel restore commit `fafa40b7a151dc551b1390681b8a67cde8eb950f` tarihsel commit
değildir; ağaç kimliği aynıdır. Girdiler ve analizler çalışma dizinindeki
`fps163-analysis/` altında; kullanıcının orijinal günlükleri değiştirilmez.
