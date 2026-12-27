# Yarı saydam katmanlar ve kamera duruşları · 3,00 CPU sınavı

## Ölçümden önce sabitlenen içerik

[Analitik sahne](veil_scene.py) önceki görüntülerden ayrı üretildi. Girdiler, rehberler ve ölçüm maskelerinin SHA-256 özeti `b85cb57907ca44ce495be5c4bc07e9d04fa77699d0fc8fe2c37014b7c48b146f`. Sahne dosyasının özeti `0c846f267eefa11a5ca9bea2a0a1665e988455980a3cb43c6ae3f0a00a73b504`. `python3 -B veil_scene.py` yalnız geometrinin denetimlerini çalıştırır. Bu bölüm yazılırken aday sonuçlarına bakılmadı.

Koyu dokulu duvarın önünde bir yönde delikli bakır renkli örtü, diğer yönde yüzeyi çizgili mavi film hareket eder. İki katmanın da geçirgenliği konuma göre değişir. Arkadan öne doğru alfa bileşimi uygulanır. Kamera 1/6 saniye çapraz hareket eder, 1/12 saniye durur, 1/4 saniye ters yönde ilerler ve tekrar durur. Mavi film bu anda durur. Bakır örtü 7/12 saniyede çıkar. Son 1/6 saniyede kamera, kalan film ve duvar sabittir. Hareketli kayıt, aynı kamera yolunu izleyen iki katmansız duvar kaydıyla eşlenir.

32 × 18 ve 48 × 27 piksel, 36 ve 72 kare/sn, iki vekil ağ, iki faz ve üç hareket rehberi toplam 48 koşul verir. Her akışta dört başlangıç karesi ve 3/4 saniyelik olay var. Görüntülü kayıtlarda 2.136 kare ve 1.999.296 piksel, boş eşleriyle birlikte 3.998.592 piksel işlenir.

- `dominant` için en yüksek etkin alfa ağırlığına sahip yüzeyin önceki kareye giden gerçek vektörü kullanılır. Bu tek vektör aynı pikseldeki bütün katmanların hareketini açıklayamaz.
- `late` aynı ekran konumundaki bir önceki kare rehberini kullanır.
- `broken` baskın vektörü en yakın tam piksele yuvarlar. Baskın katmanın değiştiği kenarlarda ve seçili 5 × 3 karolarda vektör sıfırdır. Aynı kural boş duvara da uygulanır.

## Önceden belirlenen ölçüler

V3, Shield, Settle, Ochre, Axial ve dört yeni aday aynı on alanlı akış girdisiyle karşılaştırılacak. V3 çıktısı yalnız ölçüme girer. Hedef o karedeki birleşik görüntüye aynı vekilin art arda üç kez uygulanmasıdır. Ham 8 bit birim ile FP16 → RGB8 ayrı tutulacak. Önceki sınavların eşikleri korunacak.

İlk dört kare ile dıştaki beş piksel hariç 798.984 gözlem var. RGB ortalama mutlak hata ve RMS, işaretli hatanın baskın hareketle taşınmış önceki hatadan farkı, R−G ve B−G hataları ve parlaklık ölçülecek. Tek pikselin en yüksek mutlak kanal hatası, kare RMS, 5 × 5 penceredeki işaretli kanal ortalamalarının RMS değeri ve en yüksek renk farkı hatası taranacak. Yöntemin kendi tepesi ile aynı konumda V3’e göre en büyük artış ayrı kaydedilecek.

İki katmanın aynı anda görüldüğü 24.912 nokta, ilk tamamen açık 18.912 nokta, iki frenleme anı ve son sabit 177.552 nokta ayrıca incelenecek. Son sabit bölümde film ile açık duvar ayrılacak. Tamamen açık alanlarda eşli iz, V3 en çok iki kod verirken iki kodu aşan yeni alanlar ve iki karede de açık noktalarda V3’ün renk adımı sıfırken bir kodu aşan yeni renk adımları sayılacak. Son sabit görüntüde çıkışın renk değişimi ayrıca denetlenecek.

Bu sentetik test yalnız doğruluk tanısı içindir. Gerçek donanım performansı, NVIDIA görüntüsü veya oyun kalitesi hakkında tek başına karar verdirmez.
