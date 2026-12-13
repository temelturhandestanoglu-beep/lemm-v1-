# 2.1.3 kör oyun testi

Mustafa yalnızca paketteki TEST-NASIL-YAPILIR.txt adımlarını izler. Analiz aracı oyuna kurulmaz. Python 3 ile depoda çalışır.

```sh
python arastirma/oyun-testi/review.py Lemmylevni-Test-Sonucu-20261213.zip
python arastirma/oyun-testi/review.py OptiScaler.log --json
python arastirma/oyun-testi/test_review.py
```

Son komut geçici klasörde sentetik bir log ve ZIP yazar, ikisi için aynı raporu bekler. Kalıcı bir örnek üretmek için son komuta boş bir dizinin yolunu ekleyin. Örnek girişteki siyah düzeyi 0 → 12 → 3, B ile A arasındaki gerçek FPS farkı −10, normalleştirilmiş işaret oranları 1,5/dk ve hızlı dönüşlerde 4/dk. 5. bölümde bir ayar değişmiş ve 8. bölüm yarım kalmıştır. Bunların tamamı ayrıştırıcıyı sınayan kurmaca sayılardır.

## Karşılaştırma

| Kod | Sabit HUD | Kenar ve ters dönüş |
|---|---|---|
| A | Kapalı | Kapalı |
| B | Açık | Kapalı |
| C | Kapalı | Açık |
| D | Açık | Açık |

Her oturum ayrı değerlendirilir. Sekiz bölümün her birinde 165 saniye etkin oyun hedeflenir. İlk 5 saniye ısınmadır. Sıra iki ayrı rastgele permütasyondan oluşur ve komşu bölümler farklıdır. Sonunda A'ya dönülür.

- XeFG en az iki kare sunduğunda ve oyun öndeyken geçen süre sayılır. Insert menüsü, FG durması, bilinen sıfırlamalar ve 500 ms üzeri kesintiler dışarıda kalır. Uzun kesintiler ve bağlam değişimleri ayrıca kaydedilir.
- WaW, DX9 taşıyıcısına duraklatma ve yükleme durumu iletmez. Başlangıç için art arda üç hareketli kare gerekir. 32×18 ızgarada en az iki farklı bölgede toplam altı noktada 3 kod değeri kadar parlaklık değişimi aranır. Hareketli menüler süreye karışabilir. Çok durağan oynanış eksik sayılabilir.
- Hız motor vektörlerinin bileşen medyanından alınır ve 1440p piksel/saniye cinsindendir. Hızlı dönüş 1200 ile başlar, 850 altında biter. Ters dönüşte 350 ms içinde iki yönde en az 450 ve yönlerin iç çarpımı −0,55 altında olmalıdır. 250 altında ters dönüş sona erer. Önceki tamamlanmış GPU örneği kullanılır. İşaret zamanları insan tepkisi ve örnek gecikmesini kapsar.
- Her bölümde ortalama gerçek ve sunulan FPS, gerçek karelerin en yavaş %1 ve %0,1 kümelerinin ortalama süresinden hesaplanan FPS, en uzun kare ve 50 ms üzeri takılmalar bulunur. Sunulan sayı XeFG durumundan gelir. Fiziksel ekranın yenileme ölçümü değildir. Birleşik düşük FPS değerleri bölüm sonuçlarının kare ağırlıklı ortalamasıdır.
- Renk örnekleri 5, 35, 65, 95, 125 ve 155. saniye civarında alınır. Girişteki parlaklığa göre gölge ≤32, orta ton 32–192 arası ve parlak ≥192 kod değerleridir. Aynı konumlar üç aşamada izlenir. Siyah için p0.1 ve p1, doygunluk göstergesi için OKLab kroma C, renk farkı için girişe göre OKLab uzaklığı dE ve derece cinsinden hue verilir. Örneksiz gruplar ortalamaya girmez.
- NR ham model yanıtıdır. Çıkış, dengeleyici ve varsa korumadan sonraki dokudur. Ekran veya monitör çıkışı ölçülmez. Koruma kapalıysa buna iyileşme atfedilmez. Açıksa girişten mutlak sapmanın küçülmesi raporlanır. Dengeleyici etkin olduğunda katkıları tek başına ayırmak için ek bir kontrol gerekir.
- HUD oranları hız 100 altındayken ve üzerindeyken ayrı hesaplanır. Değişim, maske bitlerinin değişme sayısıdır. Bellek değeri dokular, sayaç ve okuma tamponlarının ayrılan boyutudur. Sürücü ve SDK içi tahsisler dahil değildir. HUD süresi komut listesi üzerindeki kopya, hesaplama ve etiketleme aralığıdır. Fiziksel karttaki toplam maliyet bilinmiyor.
- Eksik özet, sıra hatası, geçersiz süre, menü değişikliği, bağlam değişikliği, kapanan hareket koruması veya istenen katmanın %95 altında etiketlenmesi karşılaştırmayı geçersiz kılar. JSON içinde bu bölümlerin ham özeti korunur. Renk ölçümü eksikse ayrı işaretlenir. Başka bir oturumun A bölümü ödünç alınmaz.
- Sabit dünya ayrıntılarının HUD sanılıp sanılmadığını yalnız sayılardan kesin olarak belirlemek mümkün değildir. B ve D işaretlerini, hareketli ve durağan maske oranlarını ve oyuncunun notlarını birlikte inceleyin. Farklı oyun sahneleri ve az sayıda işaret kesin bir kalite sıralamasına yetmeyebilir.

## Kısa oturumlar ve ölçüm düzeltmesi

- `events` alanındaki işaretler, bölüm tamamlanmasa bile görünür. `valid` tek bir işaretin zaman aralığını belirtir. Bölümün tamamının karşılaştırmaya uygun olduğunu göstermez. `hud_applied` ile `edge_applied` ilgili kılavuzun o karede gönderildiğini gösterir. Bir pikselin değiştiği veya bozukluğun giderildiği sonucuna tek başına yetmez. İlk pakette bu iki alan yoktur.
- `model_request` menüde istenen modeli ve geçiş sayısını verir. Gerçekte işlenen model için aynı bölümdeki LemmySDR satırlarına bakın. Farklı model veya geçiş sayılarıyla yapılan bölümleri karşılaştırmayın.
- Her 15 saniyede bir toplamlar kaydedilir. Bölümün son özeti yoksa araç yalnız en yeni ara kaydı `partial` altında gösterir. Bu kayıtlar A farkına katılmaz. Ara kayıtlar için en düşük FPS yüzdelikleri hesaplanmaz.
- Oyunun otomatik 3× seçimi iki ara kare demektir. Dinamik çarpanlar ve açıkça seçilen sayı ile etkin sayının uyuşmadığı kareler hareket düzeltmesinin dışında kalır. Yazılım sürücüsünde 3× denetimi sentetik sayaçla yapılır. SDK ile gerçek WARP sunumu 2× ile sınırlıdır.
- Testte SDR takvimi beş etkin saniyelik ısınmadan sonra başlar, 30 saniyede bir ilerler. `sdr_read` tamamlanan GPU okumalarını sayar. Test dışı pasif ölçümün ilk 15 saniyelik beklemesi ve 180 saniyelik aralığı korunur.

## Önceki pasif SDR kayıtları

`python arastirma/renk/pasif/review.py --recover-shadows OptiScaler.log` yalnız önceki ölçümlerdeki belirli sayaç hatasının etkisini tahmin eder. Girişe göre sınıflanan piksel sayıları üç aşamada aynı olmalıdır. Araç, 255 üstündeki hatalı ortalama ile bildirilen gölge sayısının çarpımını girişteki geçerli gölge sayısına böler. Diğer iki bölgenin sayıları eşit olmalı, toplam sayı ve her aşamanın ağırlıklı ortalaması bağımsız parlaklık sayacıyla uyuşmalıdır. Tolerans, beş basamakla yazılan veride 0,00002 SDR düzeyidir. Tahminler `recovered=shadow` ile ayrı tutulur. Varsayılan çözümleme ve kör oyun karşılaştırması bozuk örnekleri dışarıda bırakır.

## İlk 2.1.3 paketinin laboratuvar kapsamı

- [XeFG karşılaştırması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49143078470) 1440p ve 2160p malzeme sahnesinde FidelityFX ve F5 kullanır. 2× WARP üzerinde 4×9 sunumun RGBA özeti 2.1.2 kontrolüyle aynı çıktı. Açma ve kapatma denemelerinde yalnız 3 numaralı ara kare değişti.
- [Kontrolcü ve D3D12 testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49143078553) 66.007 sentetik zaman adımı, sekiz özet ve 48 renk isteği denedi. Ayrı WARP çalışmasında 320×192 dokularda 127 okuma, 64 HUD ölçümü, 32 hareket uygulaması ve kapanışta sıfır dış referansa dönen 22 kaynak görüldü. Zaman hızlandırıldı, SDK etiketleme çağrısı burada bir doğrulayıcıya yönlendirildi. Gerçek XeFG sunumu yukarıdaki ayrı karşılaştırmadadır. Yazılım sürücüsünde maliyet sınırına takılmadan tüm seçenekleri çalıştırmak için hareket çiftleri bağımsız üretildi. Ürün koruması aynıdır.
- WARP sürücüsünde 120 sıcak örnekte ölçüm komutlarını kaydetme, hareket okuma, sayaç toplama ve bölüm saatinin CPU süresi ortalama 12,325 µs ve en fazla 24,2 µs. Kurulum, sahne üretimi, GPU bekleme, gerçek oyun, sürücü sunumu, bildirimler ve bölüm sonu dosya yazma bu aralıkta yoktur. Tüm oturum boyunca GPU sızıntısı olmadığı ve RX 9070 XT maliyeti bilinmiyor.
