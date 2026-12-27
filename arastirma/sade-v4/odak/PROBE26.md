# Echo gösterim ara değerleri · 26

Bu tanı, açılmış [iki örtücü sınavında](SCOREBLIND26.md) 3,00 gücün alt ağındaki cool_near/clear koşulunu kullanır. Amaç yüksek yerel hatanın hangi hesapta oluştuğunu görmek. Ölçüm başka adaylara puan vermez. Aşırı örnekler sonuçlar görüldükten sonra seçildi.

## İlk kırmızı taşması nerede oluştu?

**(193,112) noktasında beşinci karede ölçülen küçük pozitif kırmızı artım, iki geçişte art arda büyütülüyor.** İlk yaşta geçmiş geçersiz ve boşluk sıfır. Düz yüzey yolu açık. Yuva 1’de merkezin 0,434814 güveni 0,999’un altında. Aynı renkte bir komşu bulundu ama tahminin en büyük kanal hatası 0,0245626, izin verilen 0,5/255’in üstünde. Komşu kabul edilmedi. Karşı yuvanın katkısı merkez ölçümünden tahmin edildi.

|Gösterim ara değeri|İlk yaş, kare 5|İkinci yaş, kare 6|
|---|---:|---:|
|goT / pc.slot / trustT|1 / 1 / 0|1 / 0 / 0|
|Komşu bulundu / kabul|1 / 0|1 / 0|
|xT.r|0,07446289|0,07446289|
|inputT.r|0,00100899|0,07446289|
|Ağ cevabı, kırmızı|0,00751114|0,03750610|
|obsT.r|0,00650215|−0,03695679|
|floorT|0,00001538|0,00001538|
|normT.r|0,00102335|0,06893355|
|gainL.r|6,35380268|−0,53612196|
|dT.r|0,43799013|−0,03695679|
|first.r|0,51245302|0,03750610|
|nextT.r|1,58756304|−0,01936192|
|İkinci geçişin çıkışı|1|0,01814418|
|Gösterim çıkışı|1|0,01343003|
|RGB8 olay|255, 3, 7|3, 18, 21|
|RGB8 temiz eş|4, 18, 21|4, 18, 21|

İlk karede v(z) = z(1−z) + 1/255². Payda v(inputT.r) çok küçük. Katsayı obsT.r / v(inputT.r) = 6,3538. İlk tahmin obsT.r × v(xT.r) / v(inputT.r) = 0,43799. Merkeze eklendiğinde first.r yaklaşık 0,51245 oluyor. Bu kez v(first.r) neredeyse en büyük değerinde. Aynı katsayıyla nextT.r = 1,58756 elde ediliyor. İkinci geçiş daha son gösterim işlemi çağrılmadan 1’e dayanıyor. Temiz eşte iki karede de bu dal kapalı. Eş farkının RGB8 adımı (−252, 15, 14), kareler toplamı 63.925. İkinci yaşta yuva 0 ilk artımı doğrudan gözlüyor.

## Diğer merkezler

İlk sekiz merkezin hepsinde ilk yaşta yuva 1, goT açık, trustT kapalı, komşu reddedilmiş ve gainL.r > 1. Beşinde girdi kırmızısı tam sıfır. Altısında ikinci geçiş 1’e dayanıyor. (209,49) için doyma ilk geçişte başlıyor. Tablo ilk iki yaş arasındaki kare toplamlarını ve ilk yaştaki kırmızı değerleri gösteriyor.

|x,y|İlk kare|Echo|V3|Girdi|Katsayı|dT|first|nextT|İkinci çıkış|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|193,112|5|63925|41|0,001009|6,353803|0,437990|0,512453|1,587563|1|
|189,111|5|63898|17|0,000589|13,173850|0,908120|0,982583|0,225653|1|
|253,112|5|61513|0|0|4,499795|0,233550|0,288451|0,923639|1|
|255,116|5|61509|5|0|4,379645|0,227314|0,282215|0,887251|1|
|241,53|1|60601|3|0|5,108294|0,265133|0,320034|1,111705|1|
|209,49|1|60570|19|0|106,661797|5,536000|1|0,001640|1|
|225,86|3|20481|5|0|2,728558|0,141619|0,196520|0,430881|0,627400|
|144,120|5|4765|25|0,004810|1,111230|0,076601|0,151064|0,142525|0,293589|
|244,81|1|77|57|–|–|–|0,150717|–|0,050062|

Son satır, en kötü 5×5 alanın yalnız merkezidir. İki yaşta da goT kapalı. Bu merkezdeki kaybın başka bir açıklaması gerekiyor. İzleme, ağ girdisinin neden sıfıra yaklaştığını veya farklı bir formülün tüm sahneyi iyileştirip iyileştirmeyeceğini sınamıyor.

## Kayıt yolu

- Sabit çekimden V3’e göre beş geçişteki en yüksek dalgalanma karesi artışına sahip sekiz merkez seçildi. Dokuzuncu merkez en kötü 5×5 alanın ortası (244,81). Her birinde ilk iki açık yaş, olay ve olaysız eş kaydedildi.
- Özgün Echo ve izleme kopyası aynı 384×216 kamera, ağırlık, hareket, ışık ve 12 kareyle çalışır. Gösterimden önceki hesaplar korunur. Kopya, yalnız gruplu dalda son Answer yazımında 8–16. satırların ilk 84 pikseline tanı değerlerini yerleştirir. Seçili 8.486 merkez 28. satırdan başlar. Gruplu giriş Raw üzerinden okunur. Her tanı satırının tek yazarı vardır.
- Bir üçlüdeki üç float32, floatBitsToUint ile ayrıştırılıp düşük bayttan başlayarak dört RGB8 pikselinde saklanır. Her sözcük için dört bayt birlikte okunur. 123,25 işaret sözcüğü, yuva ve kabul bayrakları, sonluluk ve denklem kontrolleri yapılır. Çalışmayan dalın değerleri JSON içinde null olur. İlk host denemesinde dört baytlı piksel adımı işaret denetimini geçmedi. Son kayıtta Played.rgb’nin üç baytlı piksel adımıyla tam sahne baştan çalıştırıldı.
- Özgün kayıt ve izleme çıkışı, seçili tüm merkezlerde iki görüntü × altı yaş × üç kanal olan 305.496 baytın tamamında önceki [sabit kayıtla](evidence/blind26_capture.json) eşleştirilir. Tanı şeridi puanlanmaz. Aynı sonuç tam ekranın veya başka aygıttaki ara değerlerin bit eşliği anlamına gelmez.

## Tekrar

Depodaki odak dizininde llvmpipe LLVM 20.1.2 kullanılır. Varsayılan ortamın LLVM 19.1.7 denemesi eş RGB8 değerlerini verdi ancak aygıt denetimini geçmedi. Buradaki kanıt LLVM 20.1.2 ile alındı. Varsayılan kaynak /workspace/scratch/fix26/echo, çekim /workspace/scratch/blind26a. İlk Python komutu yeni bir geçici dizinde C++ ve GLSL’yi derler, iki SPIR-V dosyasını denetler, önceki kaydı değiştirmeden sonucu [kanıtla](evidence/probe26.json) karşılaştırır.

~~~sh
source /workspace/scratch/env.sh
export L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1
taskset -c 3 python3 -B probe26.py
taskset -c 3 python3 -B -m unittest -v test_probe26
~~~

Önceden oluşturulan aynı iz için --reuse ve dizin yolu kullanılabilir. --out yalnız var olmayan bir dosya kabul eder.
