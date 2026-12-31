# Çalışan LNR araştırma prototipi ve kilitli sentetik sınav

**Seçim A1.** Sıfırdan eğitim ve iki bağımsız yürütme yolu doğrulandı. Ürün kabulü yok. Silver Optimized karşılaştırması bekliyor.

|Soru|Karar|Kanıt ve sınır|
|---|---|---|
|Sıfırdan eğitim|GEÇTİ|[A1](evidence/A1.json), [ikinci tohum](evidence/A1-seed947.json), [eğitim eğrileri](evidence/learning.json.gz)|
|Bağımsız çalışma|GEÇTİ|[Temiz kopya](evidence/clean-10c.json), [43 otomatik test ve CTest](evidence/test.txt)|
|Sayısal doğruluk|GEÇTİ|[A1](evidence/parityA1/parity.json), [A2](evidence/parityA2/parity.json), [A4](evidence/parityA4/parity.json). Linux CPU ve yazılım Vulkan ile sınırlı|
|Kontrollere karşı öğrenme|GEÇTİ|[Kilitli sekiz sentetik dizi](evidence/exam/run.json), iki aile. Başka oyun ve ailelere genelleme BELİRSİZ|
|Silver görünümü ve etki|ÖLÇÜLMEDİ|Aynı X için doğrulanmış R ve tekrar yok. [Sözleşme](docs/referans.md)|
|Zamansal aday seçimi|KALDI|A2, A3 ve A4 geliştirmede A1'i geçmedi. Yaş 1 pozitif ve ters iz birlikte giderilemedi|
|Daha az iz / daha az hale|ÖLÇÜLMEDİ|Silver karşısında iki ayrı kabul için de R eksik. Sentetik T'de artık kusurlar mevcut|
|Titreşim ve renk güvenliği|BELİRSİZ|Yetersiz maske ve alt grup. Kırpma ve maskesiz HUD gerilemesi var|
|RX 9070 XT, VRAM ve ekran gecikmesi|ÖLÇÜLMEDİ|[Yazılım ön ölçümü](evidence/benchvk-fp32/benchmark.json)|
|Gerçek oyun kabulü|ÖLÇÜLMEDİ|World at War, CoD2, Cronos, Witcher 3, Resident Evil Requiem veya başka oyunda eş kare yok|

## 1. Ağ ve bağımsızlık

Rastgele başlangıçtan iki ölçekli artık ağı. A1'in 315 etkin parametresi ve geçmiş için ayrılmış bir katsayısı var. A2 ile A4'te 316 parametrenin tamamı eğitim yolunda. [Ayrıntılı mimari](docs/mimari.md). 16 × 20 = 320 sentetik eğitim karesi. 64×64 katmanlı ve ortografik 3B dizilerde ortak geometri, iki ışık kalite seviyesi. [Bölümler](docs/veri.md) ve [manifest](evidence/manifests/train.json).

* 20261231T095232Z-single-65e1a67f, tek örnekte 100 güncelleme, 0,049343 → 0,011683. Genelleme için kullanılmadı.
* 20261231T095318Z-A1full-6b8f322f, tohum 391, CPU FP32, Adam, 6×32² kırpma, 600 adım, seçilen 400. Eğitim döngüsü 5,22 sn. 947 tohumunda 760 adım, seçilen 560. Erken durdurma 5 kontrol. A1 tekrarının [SHA-256 özeti](evidence/train-2b.json) aynı. Son durumun özeti farklıdır.
* 20261231T095627Z-A2-main-full-3e905f38 ve 20261231T095636Z-A4-main-full-b23b620a aynı A1'den üçlü karelerle 240'ar adım. İkisinde de seçilen ek adım 40. Öğrenilmiş karışım 0,29020 ve 0,28770. A3, A2 dosyasının güvenli oynatmasıdır.
* 20261231T100324Z-clean-10c4957f kaynak kopyasına hiçbir hazır ağırlık taşınmadı. Ürün, Silver, NVIDIA ve Mochizuki olmadan pilot eğitildi. 20261231T100700Z-replay-5f67f4fc ile doğrudan lnrcpu, örnekte aynı dört RGB çıktıyı verdi. [Çalıştırma](README.md).

## 2. Görünüm ve eşleştirilmiş hata

[Ön kayıt](ON-KAYIT.md) 4cfd86c4, [son kilit](evidence/exam-lock.json) 8e3c848ea4e5f1422c4365191a5d1a4861c76504. 20261231T100354Z-evaluate-1dd94c58 geliştirmede A1'i seçti. İlk 18 yolun önceki geliştirme koşusuyla her sahne ölçümü aynıydı. 20261231T100545Z-evaluate-035cccdd temiz kilitten açıldı. Bundan sonra ağırlık, renk, kaynak kod ve eşik değişikliği yapılmadı. [Geliştirme ve sınav ayrı tabloları](evidence/tablolar.md), [20 yol geliştirme](evidence/dev-final/rows.json.gz), [sınav ham verisi](evidence/exam/rows.json.gz), [istatistikler](evidence/exam/summary.json.gz).

|Yol|Geliştirme RGB MAE|Kilitli RGB MAE|Sınavda A1'e karşı hata fazlası, %95 aralık|
|---|---:|---:|---|
|Ham|0,034663|0,036064|0,012067 – 0,040297|
|Klasik|0,023604|0,024453|0,005208 – 0,022496|
|Eğitimsiz|0,034027|0,035473|0,011644 – 0,039426|
|A1|0,011436|0,011953|Seçilen|
|A2 düz|0,012276|0,012513|Tanı|
|A3 güven kapısı|0,011785|0,012104|Tanı|
|A4 kılavuz eksiltme|0,011787|0,012114|Tanı|

A1 sekiz dizinin sekizinde her üç kontrolden daha az hata verdi. Klasik karşısında en küçük iyileşme 0,002120. Sınav medyanı 0,011945, standart sapma 0,002596. En kötü RGB hatası trellis-3'te 0,015180. Piksel sayısı örnek sayısı olarak kullanılmadı. Aralıklar 4000 eşli sahne örneklemesinden geliyor. Sahne çeşitleri iki ortak aileden, geometri ve olaylar kısmen ortak. Aileler arası istatistiksel kesinlik sınırlı.

T'ye göre düzeltme kazancı sabitte 0,885, harekette 0,743. Enerji oranı 0,863 ve 0,679. Hareketli kosinüs 0,905. Altışar sahnede hesaplanabildi. Etki hareketle zayıflıyor. Düşük etkili sabit bölgede düzeltme 0,01301 (dört dizi). Bu veriler R'deki ışık dağılımı, malzeme, cilt veya estetik benzerlik hakkında sonuç vermez.

## 3. İlk iki yaş, hale, titreme ve renk

Yaş, nesne çekildikten sonra yeniden görünür olan yüzeye aittir. Eşleştirilmiş nesnesiz görüntü ile farkın eski renk birim vektörü üzerindeki pozitif ve negatif bileşenlerinin ayrı ortalaması. Birim doğrusal [0,1] RGB.

|Yol|Yaş 1 iz|Yaş 1 ters|Yaş 2 iz|Yaş 2 ters|Yaş 1 arka plan hatası|
|---|---:|---:|---:|---:|---:|
|Ham|0|0|0|0|0,033428|
|Klasik|0,0000001|0,004343|0|0,000126|0,021888|
|A1|0,001074|0,000606|0,000035|0,000028|0,006553|
|A2|0,027332|0,000080|0,010611|0,000013|0,019280|
|A3|0,001075|0,000602|0,000258|0,000071|0,006549|
|A4|0,001079|0,000597|0,000256|0,000070|0,006570|

A1 yaş 1 pozitif p95 ortalaması 0,005608, eşik üstü alan %24,02. Ters p95 0,002980, alan %12,63. En yüksek ortalama pozitif iz lacquer-0, ters iz lacquer-2. Yedi dizide son ortalama aşım yaş 1, birinde aşım yok. A1 geçmiş tutmuyor. Dolayısıyla A1'in eş farkı, mevcut komşu pikseller ve blok bağlamından da doğuyor. A2'de geçmiş kapatılınca yaş 1 iz 0,001036. Güven kapısı pozitif bileşeni küçülttü, ters bileşen büyüdü. Yaş 3–6 ve 7+, alanlar ve paydalar ham veride.

[Kontrollü basamak](evidence/exam/edges.json) ham açık/koyu tepe 0/0, klasik 0,01750/0,01750, A1 0/0,003759. Koyu taşma iki piksel. İlk sapma uzamsal düzeltmede var, geçmiş veya son bileşimde büyümedi. 10–90 geçiş genişliği 0,8000 → 0,8022 piksel, konum hatası 0,0032 piksel. Tek basamağın sonucu oyuna taşınamaz.

Hizalanmış parlaklık titreme hatası ham 0,001792 → A1 0,001367, ikinci kareden üçüncüye 0,001550 → 0,001235 (altı sahne). Koyu alanda 0,000159 → 0,000139 (dört). Yedi gözlenebilir toparlanma bir kare, sekizine genellenemez. Kroma hatası 0,006320 → 0,004334, doku 0,005774 → 0,003508, gradyan 0,008145 → 0,005125. Ten benzeri malzeme kroma hatası 0,019556 → 0,007303 (altı). Pozlama sapması −0,01867 EV. Ek kırpılma oranı 0 → 0,001811. Bu oran ve koyu hale ham karşısında 0,001 kötüleşmeme sınırını aşıyor. Toplu kalite kazanımı ilan edilmedi.

## 4. Kılavuzsuz yol ve elenenler

A1 yalnız RGB ile HUD dışında aynı 0,011953 MAE'yi verdi. Maskesiz HUD hatası 0,077901. A4 yalnız renk / tahmini akış / tam kılavuz için 0,012117 / 0,012115 / 0,012114. Basit otomatik HUD koruması A4'te 0,077630 → 0,046571. Gerçek maske 0. Tahmin bozuk ve gecikmeli sentetik akıştır. Eski veya modern gerçek oyun kaydı yok.

Kısa 160 adımlık A1 kayıp deneyinde tam doğrulama ön eki 0,011779. Parlaklık, renk, gradyan, yapı, taşma terimi sırayla tek başına çıkarılınca 0,011921 / 0,011799 / 0,011968 / 0,011920 / 0,011911. A2'de tam 0,01100161, zamansal terimsiz 0,01100157, yaş terimsiz 0,01099623. Kısa koşu yarar kanıtlamadı. [Elenenler ve hata düzeltmeleri](evidence/hatalar.md). [Altı maliyet deneyi](docs/maliyet-sonuc.md) içinde yarım iç boyut doku hatasını 0,003325'ten 0,006396'ya çıkardı. İki işlem aynı sonucu verdi, tutarlı hız avantajı bulunmadı.

## 5. Sayısal zincir ve maliyet

120 kare, kendi geçmişiyle altı kez yinelenen quarry-1, döngü sınırında reset yok. A1'de çerçeve → C++ ve C++ → Vulkan FP32 için nihai p99 2,98×10⁻⁸, maksimum 5,96×10⁻⁸. Vulkan FP32 → karma FP16 p99 0,000120, maksimum 0,000287, son kare 0,000189. A4'te FP16 maksimum 0,000308. A4 çerçeve → CPU güven haritası maksimum 0,000005603. Tüm ara eşikler geçti. Bunlar görünüm ölçümü değildir.

|Yol|1080p p50|1440p model p50|1440p p50 / p95 / p99 / en uzun|4K p50|1440p tampon baytı|
|---|---:|---:|---:|---:|---:|
|[CPU](evidence/benchcpu-fp32/benchmark.json)|338,47|435,11|517,06 / 526,42 / 527,25 / 527,46|1296,94|386150400|
|[lavapipe FP32](evidence/benchvk-fp32/benchmark.json)|359,52|414,70|717,54 / 778,14 / 783,53 / 784,87|2750,64|1105921288|
|[lavapipe karma FP16](evidence/benchvk-fp16/benchmark.json)|1145,19|1659,22|1849,67 / 1861,04 / 1862,05 / 1862,31|5227,89|1105921288|

Milisaniye. A1 tam çözünürlük. Tek desenin üç tekrarı, ilki hazırlık. Her 1440p satırında kalan iki örnek de 16,667 ms üzerindeydi. Yüzdelikler yalnız ön inceleme. Vulkan sütunu aygıt zaman damgasıdır. Ana işlemci hazırlığı ve bekleme dosyada ayrıdır. [Kısa yüklü akış](evidence/loop.json.gz) 64×64 sentetik klibin 56 tekrarıyla her yol için 120+1000 kare ve AB/BA/AB yaptı. A4 açık eksi kapalı Vulkan p99 farkı +1,17 / +2,62 / +2,47 ms. Bu koşu oyundaki gerçek 1000 kare gereğini karşılamaz. Fiziksel kart olmadığı için 30 dakika VRAM, güç, ısınma, FPS ve ekran gecikmesi doğrulaması yok. Kaçak kararı verilmedi.

## 6. Teslim ve açık karar

[Koşu listesi](evidence/kosular.tsv) · [ayrıntılı günlük](evidence/runs.json.gz) · [en iyi](evidence/exam/best/XYT.png) · [ortanca](evidence/exam/median/XYT.png) · [en kötü](evidence/exam/worst/XYT.png) · [yavaş dizi](evidence/exam/worst/slow.png). Sıra X, A1, T. Her klasörde kırpma, işaretli fark, hata haritası ve kör A/B dosyaları var. İnsan tercihi ölçülmedi.

Kararı değiştirebilecek ilk deney, izinli ve aynı işleme noktasındaki X'e karşı iki etkinliği kanıtlanmış Silver Optimized Quality + Sade V3 2,00 koşusunda sabit A1'i değerlendirmek. [Doğrudan komut](DEVAM.md). Öncelik hareketli etki kaybını ve koruma farkını ölçmek. Hiçbir ürün veya yayın değişikliği önerilen deneyin parçası değildir.
